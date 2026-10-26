"""ExecutionGateway abstraction (Spec §8, §12 Gate 4).

Coordinates capability detection, security probe inspection, path mount
validation, isolated execution, timeout/output limits, and execution receipts.
"""

from __future__ import annotations

import contextlib
import logging

from kivora.agent.execution.capabilities import SandboxCapabilities, detect_capabilities
from kivora.agent.execution.models import ExecutionRequest, ExecutionResult
from kivora.agent.execution.runner import BaseRunner, IsolatedRunner, UnavailableRunner
from kivora.agent.execution.security import SecurityProbeDetector, SecurityViolationError
from kivora.agent.policy import PermissionPolicy, PolicyViolation
from kivora.agent.receipts import ReceiptStore
from kivora.core.context import AppContext
from kivora.core.ids import new_id

logger = logging.getLogger(__name__)


class ExecutionGateway:
    """Secure gateway managing sandboxed code execution."""

    def __init__(
        self,
        context: AppContext,
        *,
        policy: PermissionPolicy | None = None,
        receipts: ReceiptStore | None = None,
        capabilities: SandboxCapabilities | None = None,
    ) -> None:
        self.context = context
        self.policy = policy or PermissionPolicy(context)
        self.receipts = receipts
        self._capabilities = capabilities
        self._runners: dict[str, BaseRunner] = {}

    @property
    def capabilities(self) -> SandboxCapabilities:
        if self._capabilities is None:
            self._capabilities = detect_capabilities()
        return self._capabilities

    def _get_runner(self) -> BaseRunner:
        caps = self.capabilities
        if not caps.supported:
            return UnavailableRunner(caps.unavailable_reason or "Sandbox unavailable")
        # For supported or test environments, use IsolatedRunner inside scratch
        scratch_dir = getattr(self.context.paths, "scratch", self.context.paths.root / "scratch")
        return IsolatedRunner(scratch_dir=scratch_dir)

    def execute(
        self,
        request: ExecutionRequest,
        *,
        run_id: str | None = None,
    ) -> ExecutionResult:
        execution_id = new_id()
        caps = self.capabilities

        # 1. Capability check: refuse unisolated execution when sandbox is unavailable
        if not caps.supported:
            reason = caps.unavailable_reason or "Sandbox execution is unavailable."
            if self.receipts and run_id:
                with contextlib.suppress(Exception):
                    self.receipts.record_denial(
                        tool="execute_code",
                        args={"language": request.language, "code": request.code[:200]},
                        reason=reason,
                    )
            return ExecutionResult(
                execution_id=execution_id,
                status="unavailable",
                exit_code=None,
                stdout="",
                stderr="",
                duration_ms=0,
                output_truncated=False,
                backend=caps.backend,
                error_message=reason,
                evidence={"supported": False, "reason": reason},
            )

        # 2. Security probe inspection
        try:
            SecurityProbeDetector.inspect(
                request.code,
                network_enabled=request.network_enabled,
                mounts=request.mounts,
            )
        except SecurityViolationError as exc:
            logger.warning("Security probe denied: %s", exc)
            if self.receipts and run_id:
                with contextlib.suppress(Exception):
                    self.receipts.record_denial(
                        tool="execute_code",
                        args={"language": request.language, "code": request.code[:200]},
                        reason=str(exc),
                    )
            return ExecutionResult(
                execution_id=execution_id,
                status="denied",
                exit_code=None,
                stdout="",
                stderr="",
                duration_ms=0,
                output_truncated=False,
                backend=caps.backend,
                error_message=str(exc),
                evidence={"denied": True, "reason": str(exc)},
            )

        # 3. Mount validation against policy
        if request.mounts:
            for _guest_path, host_path in request.mounts.items():
                try:
                    # Validate host path is accessible under permission policy
                    self.policy.validate_and_resolve(host_path)
                except PolicyViolation as p_exc:
                    return ExecutionResult(
                        execution_id=execution_id,
                        status="denied",
                        exit_code=None,
                        stdout="",
                        stderr="",
                        duration_ms=0,
                        output_truncated=False,
                        backend=caps.backend,
                        error_message=f"Mount path '{host_path}' denied: {p_exc}",
                    )

        # 4. Execute via runner
        runner = self._get_runner()
        self._runners[execution_id] = runner

        receipt_id: str | None = None
        if self.receipts and run_id:
            with contextlib.suppress(Exception):
                receipt_id = self.receipts.begin(
                    tool="execute_code",
                    args={"language": request.language, "code": request.code[:300]},
                )

        try:
            result = runner.execute(request, execution_id)
        finally:
            self._runners.pop(execution_id, None)

        # 5. Commit execution receipt
        if self.receipts and receipt_id:
            with contextlib.suppress(Exception):
                self.receipts.finish(
                    receipt_id,
                    result={
                        "status": result.status,
                        "exit_code": result.exit_code,
                        "duration_ms": result.duration_ms,
                        "output_truncated": result.output_truncated,
                    },
                    status="completed" if result.ok else result.status,
                    error=result.error_message,
                )

        return result

    def cancel(self, execution_id: str) -> bool:
        runner = self._runners.get(execution_id)
        if runner:
            return runner.cancel(execution_id)
        return False
