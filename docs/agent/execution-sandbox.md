# Agent execution sandbox — platform assessment (B-086, D-24)

**Status:** Decision record for Phase 15 Task 3. This document is the
"assess before selecting" deliverable required by the phase plan. It replaces
nothing; it amends D-15 via D-24.

## The requirement

Generated Python and notebook code from the Assignment workflow must execute
so that reports cite real, captured results. The execution boundary must
enforce, deny-by-default:

1. **Filesystem** — no access outside a per-run scratch directory; host and
   app-data paths invisible.
2. **Network** — no sockets, no name resolution. AI access is not needed from
   inside the sandbox.
3. **Credentials/secrets** — environment is scrubbed; the OS keyring is not
   reachable.
4. **CPU / memory / wall clock** — hard caps; the host stays responsive.
5. **Process lifecycle** — cancel terminates all work; crash leaves no stray
   processes and no scratch state (SAFE-010).

An ordinary subprocess, a virtual environment, or a separate working directory
does **not** satisfy this contract (D-24). If a target cannot deliver the
boundary, execution is **disabled with a visible explanation** on that target
— there is no fallback to unrestricted execution.

## Options assessed

| Option | Boundary quality | Windows 10/11 (primary target) | macOS/Linux | Package availability | Notes |
| --- | --- | --- | --- | --- | --- |
| **In-process exec** | None | — | — | — | Forbidden by D-24; not assessed further. |
| Ordinary subprocess + cwd + venv | Weak | Easy | Easy | Full | Explicitly insufficient: full host access from the child. |
| Subprocess + OS hardening (Job Objects/restricted token on Windows; rlimits/seccomp on Linux; `sandbox-exec` deprecated on macOS) | Medium | Significant native work, fragile from Python | Linux good; macOS weak | Full | Better than plain subprocess but still below the D-24 bar; excluded as the *primary* boundary. |
| Docker/containers | Strong | Needs Docker Desktop or WSL2 — not guaranteed on student machines; admin rights often required | Good if installed | Full | Honest per-machine: enable only when a verified container runtime exists. |
| **WASM Python sandbox (Pyodide-class)** | **Strong** | ✅ same code path | ✅ same code path | numpy, pandas, matplotlib, scikit-learn, and the scientific stack are available | Memory-safe VM: no syscalls to the host, no network bridge, deterministic; runs as a *child process* so wall-clock/memory caps and kill-on-cancel still apply at the OS level. |

## Decision

- **Primary runner: WASM Python (Pyodide-class) executed inside a
  carefully-capped child process.** The sandbox boundary comes from the WASM
  VM (no host syscalls, no network); the child process provides the wall-clock
  cap, memory ceiling, and kill-on-cancel. Both layers are required: the VM is
  not trusted alone for resource limits, and the process is not trusted alone
  for isolation.
- **Container runner (optional, later):** if a verified container runtime is
  present, execution may prefer it for packages WASM lacks. This is an
  explicit capability probe, never a silent substitution.
- **Disabled elsewhere:** when no compliant runner exists, Kivora reports
  "execution unavailable on this machine" with the reason; plans still
  generate, review, and validate statically.
- **Honest labeling:** notebooks executed in the runner are marked as executed
  in the WASM sandbox (not a live ipykernel); DOC-003's "clean kernel
  top-to-bottom" requirement is satisfied by sequential cell execution with
  outputs materialized via `nbformat`, and the record states the runner used.

## Consequences to record in the phase

- The WASM runtime is a different Python build; imports beyond the supported
  package list fail loudly with an actionable message (not a silent degrade).
- Bundle size grows by tens of MB for the desktop app; the web bundle budget
  is unaffected.
- Plot capture uses the Agg backend writing PNG bytes; no GUI toolkits.
- Seeded, deterministic execution is recommended for assignments so reports
  and executed results stay reproducible.

## Verification hooks

- Unit: boundary probes (socket/urllib blocked, filesystem escapes fail,
  secrets invisible), resource caps enforced, kill-on-cancel, crash cleanup.
- The capability probe itself is tested for both outcomes (available and
  unavailable) with truthful reporting.
- The Task 4 slice runs the same runner; its e2e doubles as the sandbox
  integration test.
