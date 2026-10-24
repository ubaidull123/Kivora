// Main-thread API for the WASM Python sandbox (B-086, B-087).
//
// Isolation model: generated code runs in a Web Worker hosting a real WASM VM
// (Pyodide). The worker is a standalone script (public/sandbox/worker.js)
// whose own response carries a Content-Security-Policy with
// `connect-src 'none'`, enforced by the browser: the code cannot reach /api,
// the network, or any secret, not even through Python's `js` module. The
// runtime files are fetched here and handed in, so the worker needs no
// network to boot. The wall clock is enforced here: when the budget expires
// the worker is terminated outright. Output volume is capped in the worker.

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
const WORKER_URL = "/sandbox/worker.js";
const RUNTIME_FILES: ReadonlyArray<{ name: string; type: string }> = [
  { name: "pyodide.asm.wasm", type: "application/wasm" },
  { name: "python_stdlib.zip", type: "application/zip" },
  { name: "pyodide-lock.json", type: "application/json" },
  { name: "pyodide.mjs", type: "text/javascript" },
  { name: "pyodide.asm.mjs", type: "text/javascript" },
];

type RuntimeFiles = Record<string, { bytes: ArrayBuffer; type: string }>;

async function loadRuntimeFiles(): Promise<RuntimeFiles> {
  const files: RuntimeFiles = {};
  await Promise.all(
    RUNTIME_FILES.map(async ({ name, type }) => {
      const response = await fetch(`/pyodide/${name}`, { cache: "force-cache" });
      if (!response.ok) {
        throw new Error(`The sandbox runtime file ${name} is missing.`);
      }
      files[name] = { bytes: await response.arrayBuffer(), type };
    }),
  );
  return files;
}
const MAX_OUTPUT_CHARS = 40_000;

let probePromise: Promise<SandboxProbe> | null = null;

export function probeSandbox(): Promise<SandboxProbe> {
  probePromise ??= (async () => {
    try {
      // A small GET is the reliable existence check: the static file server
      // answers HEAD with 405, and the WASM payload itself is megabytes.
      const response = await fetch("/pyodide/pyodide-lock.json", {
        cache: "no-store",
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
  const files = await loadRuntimeFiles();

  return await new Promise<SandboxRunResult>((resolve) => {
    // Classic worker: its CSP comes from the response headers of this URL.
    const worker = new Worker(WORKER_URL);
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
      files,
    });
  });
}
