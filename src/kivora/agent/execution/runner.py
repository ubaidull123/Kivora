"""Execution runners enforcing process isolation, timeouts, and limits (Spec §8, §12 Gate 4)."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import tempfile
import time
from abc import ABC, abstractmethod
from pathlib import Path

from kivora.agent.execution.models import ExecutionRequest, ExecutionResult
from kivora.agent.execution.security import sanitize_env


class BaseRunner(ABC):
    """Abstract execution runner interface."""

    @abstractmethod
    def execute(self, request: ExecutionRequest, execution_id: str) -> ExecutionResult:
        raise NotImplementedError

    @abstractmethod
    def cancel(self, execution_id: str) -> bool:
        raise NotImplementedError


class UnavailableRunner(BaseRunner):
    """Explicitly reports unsupported execution state without fallback to insecure host shell."""

    def __init__(self, reason: str) -> None:
        self.reason = reason

    def execute(self, request: ExecutionRequest, execution_id: str) -> ExecutionResult:
        return ExecutionResult(
            execution_id=execution_id,
            status="unavailable",
            exit_code=None,
            stdout="",
            stderr="",
            duration_ms=0,
            output_truncated=False,
            backend="unavailable",
            error_message=self.reason,
            evidence={"reason": self.reason, "supported": False},
        )

    def cancel(self, execution_id: str) -> bool:
        return False


class IsolatedRunner(BaseRunner):
    """Process-isolated execution runner with hard limits, timeouts, and cancellation."""

    def __init__(self, scratch_dir: Path | None = None) -> None:
        self.scratch_dir = scratch_dir or Path(tempfile.gettempdir())
        self._running_procs: dict[str, subprocess.Popen] = {}

    def cancel(self, execution_id: str) -> bool:
        proc = self._running_procs.get(execution_id)
        if proc is None:
            return False
        try:
            if hasattr(os, "killpg"):
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            else:
                proc.kill()
            return True
        except (ProcessLookupError, OSError):
            return False

    def execute(self, request: ExecutionRequest, execution_id: str) -> ExecutionResult:
        started_at = time.perf_counter()

        # Create isolated execution directory inside scratch
        exec_root = self.scratch_dir / f"exec_{execution_id}"
        exec_root.mkdir(parents=True, exist_ok=True)

        script_file = exec_root / "entrypoint.py"
        script_file.write_text(request.code, encoding="utf-8")

        env = sanitize_env(request.env, scratch_dir=str(exec_root))

        # Command to run (using current python binary in isolated subshell)
        cmd = [sys.executable, "-I", str(script_file)]

        proc: subprocess.Popen | None = None
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(exec_root),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                start_new_session=True,  # new process group for clean cancellation
            )
            self._running_procs[execution_id] = proc

            try:
                raw_stdout, raw_stderr = proc.communicate(timeout=request.timeout_seconds)
                exit_code = proc.returncode
                status = "completed" if exit_code == 0 else "failed"
                error_msg = None if exit_code == 0 else f"Process exited with code {exit_code}"
            except subprocess.TimeoutExpired:
                # Enforce hard timeout limit
                if hasattr(os, "killpg"):
                    with contextlib.suppress(ProcessLookupError, OSError):
                        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                else:
                    proc.kill()
                raw_stdout, raw_stderr = proc.communicate()
                exit_code = -1
                status = "timeout"
                error_msg = f"Execution exceeded hard limit of {request.timeout_seconds} seconds."

        except Exception as exc:  # noqa: BLE001
            duration_ms = int((time.perf_counter() - started_at) * 1000)
            return ExecutionResult(
                execution_id=execution_id,
                status="failed",
                exit_code=-1,
                stdout="",
                stderr="",
                duration_ms=duration_ms,
                output_truncated=False,
                backend="isolated",
                error_message=str(exc),
            )
        finally:
            self._running_procs.pop(execution_id, None)

        duration_ms = int((time.perf_counter() - started_at) * 1000)

        # Output limit enforcement
        output_truncated = False
        limit = request.max_output_chars

        if len(raw_stdout) > limit:
            raw_stdout = raw_stdout[:limit] + f"\n... [Output truncated at {limit} characters]"
            output_truncated = True

        if len(raw_stderr) > limit:
            raw_stderr = raw_stderr[:limit] + f"\n... [Error output truncated at {limit} characters]"
            output_truncated = True

        return ExecutionResult(
            execution_id=execution_id,
            status=status,
            exit_code=exit_code,
            stdout=raw_stdout,
            stderr=raw_stderr,
            duration_ms=duration_ms,
            output_truncated=output_truncated,
            backend="isolated",
            error_message=error_msg,
            evidence={
                "duration_ms": duration_ms,
                "exit_code": exit_code,
                "stdout_chars": len(raw_stdout),
                "stderr_chars": len(raw_stderr),
            },
        )
