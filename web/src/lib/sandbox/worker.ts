/// <reference lib="webworker" />
// The Pyodide sandbox worker (B-087): generated Python runs inside a real
// WASM VM — no host filesystem, no sockets, no secrets, nothing to bridge.
// The main thread enforces the wall clock by terminating this worker.

interface SandboxRunRequest {
  type: "run";
  sources: string[];
  maxOutputChars: number;
}

interface SandboxCellMessage {
  type: "cell";
  index: number;
  stdout: string;
  result: string | null;
  error: string | null;
}

interface WorkerCellResult {
  index: number;
  stdout: string;
  result: string | null;
  error: string | null;
}

type SandboxWorkerOutgoing =
  | { type: "ready" }
  | SandboxCellMessage
  | {
      type: "done";
      status: "completed" | "failed";
      cells: WorkerCellResult[];
    };

interface PyodideLike {
  runPythonAsync: (
    source: string,
    options?: { globals?: unknown },
  ) => Promise<unknown>;
  setStdout: (options: { batched: (text: string) => void }) => void;
  globals: unknown;
}

type LoadPyodide = (options: { indexURL: string }) => Promise<PyodideLike>;

const pyodideUrl = "/pyodide/pyodide.mjs";

async function boot(): Promise<PyodideLike> {
  const module = (await import(/* @vite-ignore */ pyodideUrl)) as {
    loadPyodide: LoadPyodide;
  };
  return module.loadPyodide({ indexURL: "/pyodide/" });
}

function post(message: SandboxWorkerOutgoing): void {
  self.postMessage(message);
}

async function run(request: SandboxRunRequest): Promise<void> {
  const cells: WorkerCellResult[] = [];
  let pyodide: Awaited<ReturnType<typeof boot>>;
  try {
    pyodide = await boot();
  } catch (error) {
    post({
      type: "done",
      status: "failed",
      cells: [
        {
          index: 0,
          stdout: "",
          result: null,
          error: `The sandbox runtime could not start: ${String(error).slice(0, 300)}`,
        },
      ],
    });
    return;
  }

  post({ type: "ready" });

  let collected = 0;
  let status: "completed" | "failed" = "completed";
  const namespace = pyodide.globals;

  for (let index = 0; index < request.sources.length; index += 1) {
    let stdout = "";
    const budget = request.maxOutputChars - collected;
    pyodide.setStdout({
      batched: (text: string) => {
        if (collected >= request.maxOutputChars) return;
        stdout += `${text}\n`;
        collected += text.length + 1;
        if (collected >= request.maxOutputChars) {
          stdout += "…output cap reached";
        }
      },
    });
    let result: string | null = null;
    let error: string | null = null;
    if (budget <= 0) {
      error = "The run stopped before this cell: the output cap was reached.";
    } else {
      try {
        const value = await pyodide.runPythonAsync(request.sources[index], {
          globals: namespace,
        });
        result = value === undefined || value === null ? null : String(value);
      } catch (runtime_error) {
        error = String(runtime_error)
          .split("\n")
          .slice(-12)
          .join("\n")
          .slice(0, 3_000);
        status = "failed";
      }
    }
    const cell = { index, stdout: stdout.slice(0, 10_000), result, error };
    cells.push(cell);
    post({ type: "cell", ...cell });
  }

  post({ type: "done", status, cells });
}

self.onmessage = (event: MessageEvent<SandboxRunRequest>) => {
  if (event.data && event.data.type === "run") {
    void run(event.data);
  }
};
