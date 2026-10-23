// Main-thread API for the WASM Python sandbox (B-086, B-087).
//
// Isolation model: generated code runs in a Web Worker hosting a real WASM
// VM (Pyodide) — no host filesystem, no sockets, no secrets, and nothing in
// the app bridges data in or out. The wall clock is enforced here: when the
// budget expires the worker is terminated outright, so no unbounded loop can
// outlive the run. Output volume is capped inside the worker as well.

export interface SandboxCellResult {
  index: number;
  stdout: string;
  result: string | null;
  error: string | null;
}

export interface SandboxRunResult {
  status: "completed" | "failed" | "timeout";
  cells: SandboxCellResult[];
  durationMs: number;
}

export interface SandboxProbe {
  available: boolean;
  reason: string | null;
}

const DEFAULT_TIMEOUT_MS = 120_000;
const MAX_OUTPUT_CHARS = 40_000;

let probePromise: Promise<SandboxProbe> | null = null;

export function probeSandbox(): Promise<SandboxProbe> {
  probePromise ??= (async () => {
    try {
      const response = await fetch("/pyodide/pyodide.asm.wasm", {
        method: "HEAD",
      });
      if (response.ok) {
        return { available: true, reason: null };
      }
      return {
        available: false,
        reason: "The sandbox runtime files are not installed on this machine.",
      };
    } catch {
      return {
        available: false,
        reason: "The sandbox runtime files are not installed on this machine.",
      };
    }
  })();
  return probePromise;
}

export async function runNotebookInSandbox(
  sources: string[],
  options?: { timeoutMs?: number },
): Promise<SandboxRunResult> {
  const probe = await probeSandbox();
  if (!probe.available) {
    throw new Error(probe.reason ?? "Code execution is unavailable.");
  }

  const timeoutMs = Math.max(
    1_000,
    Math.min(options?.timeoutMs ?? DEFAULT_TIMEOUT_MS, 3_600_000),
  );
  const started = performance.now();

  return await new Promise<SandboxRunResult>((resolve) => {
    const worker = new Worker(
      new URL("./worker.ts", import.meta.url),
      { type: "module" },
    );
    const cells: SandboxCellResult[] = [];
    const timer = setTimeout(() => {
      worker.terminate();
      resolve({
        status: "timeout",
        cells: [
          ...cells,
          {
            index: cells.length,
            stdout: "",
            result: null,
            error: `The sandbox reached its ${Math.round(timeoutMs / 1_000)}s time limit and was stopped.`,
          },
        ],
        durationMs: Math.round(performance.now() - started),
      });
    }, timeoutMs);

    worker.onmessage = (event: MessageEvent) => {
      const message = event.data;
      if (message && message.type === "cell") {
        cells.push({
          index: message.index,
          stdout: message.stdout,
          result: message.result,
          error: message.error,
        });
      } else if (message && message.type === "done") {
        clearTimeout(timer);
        worker.terminate();
        resolve({
          status: message.status,
          cells: message.cells,
          durationMs: Math.round(performance.now() - started),
        });
      }
    };
    worker.onerror = () => {
      clearTimeout(timer);
      worker.terminate();
      resolve({
        status: "failed",
        cells: [
          ...cells,
          {
            index: cells.length,
            stdout: "",
            result: null,
            error: "The sandbox worker crashed.",
          },
        ],
        durationMs: Math.round(performance.now() - started),
      });
    };

    worker.postMessage({
      type: "run",
      sources,
      maxOutputChars: MAX_OUTPUT_CHARS,
    });
  });
}
