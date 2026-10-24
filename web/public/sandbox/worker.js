/* Kivora code sandbox worker (B-086, B-087, D-24).
 *
 * Generated Python runs in a real WASM VM (Pyodide) inside this worker. The
 * hard boundary is NOT this file: it is the Content-Security-Policy the
 * server attaches to this script's own response (sandbox_worker_csp in
 * src/kivora/api/app.py). That policy has `connect-src 'none'`, so fetch,
 * XMLHttpRequest, WebSocket and EventSource cannot reach /api or any other
 * host, even through Python's `js` module. The runtime files are handed in by
 * the main thread, so the worker never needs the network to start.
 *
 * The in-worker lockdown below is defence in depth only.
 */

"use strict";

const send = self.postMessage.bind(self);

function installRuntimeFetch(files) {
  // Pyodide fetches its own runtime while booting. Serve exactly those files
  // from memory and refuse everything else.
  self.fetch = async function sandboxFetch(input) {
    const raw = typeof input === "string" ? input : input && (input.href || input.url);
    const url = new URL(String(raw), self.location.href);
    const name = url.pathname.split("/").pop();
    if (
      url.origin === self.location.origin &&
      url.pathname.startsWith("/pyodide/") &&
      Object.prototype.hasOwnProperty.call(files, name)
    ) {
      return new Response(files[name].bytes.slice(0), {
        status: 200,
        headers: { "content-type": files[name].type },
      });
    }
    throw new TypeError("Network access is disabled in the sandbox (" + url.pathname + ").");
  };
}

function lockDown() {
  const denied = () => {
    throw new Error("Network access is disabled in the sandbox.");
  };
  self.fetch = () => Promise.reject(new TypeError("Network access is disabled in the sandbox."));
  for (const name of [
    "XMLHttpRequest",
    "WebSocket",
    "EventSource",
    "importScripts",
    "Worker",
    "SharedWorker",
    "BroadcastChannel",
    "postMessage",
    "indexedDB",
    "caches",
  ]) {
    try {
      Object.defineProperty(self, name, {
        value: name === "XMLHttpRequest" || name === "WebSocket" || name === "EventSource"
          ? undefined
          : denied,
        configurable: false,
        writable: false,
      });
    } catch (_error) {
      /* the CSP is the real wall */
    }
  }
}

async function boot(files) {
  installRuntimeFetch(files);
  const runtime = await import("/pyodide/pyodide.mjs");
  const pyodide = await runtime.loadPyodide({ indexURL: "/pyodide/" });
  lockDown();
  return pyodide;
}

async function run(request) {
  let pyodide;
  try {
    pyodide = await boot(request.files || {});
  } catch (error) {
    send({
      type: "done",
      status: "failed",
      cells: [
        {
          index: 0,
          stdout: "",
          result: null,
          error: "The sandbox runtime could not start: " + String(error).slice(0, 300),
        },
      ],
    });
    return;
  }

  send({ type: "ready" });

  const cells = [];
  let collected = 0;
  let status = "completed";
  const namespace = pyodide.globals;

  for (let index = 0; index < request.sources.length; index += 1) {
    let stdout = "";
    const budget = request.maxOutputChars - collected;
    pyodide.setStdout({
      batched: (text) => {
        if (collected >= request.maxOutputChars) return;
        stdout += text + "\n";
        collected += text.length + 1;
        if (collected >= request.maxOutputChars) {
          stdout += "…output cap reached";
        }
      },
    });
    let result = null;
    let error = null;
    if (budget <= 0) {
      error = "The run stopped before this cell: the output cap was reached.";
    } else {
      try {
        const value = await pyodide.runPythonAsync(request.sources[index], {
          globals: namespace,
        });
        result = value === undefined || value === null ? null : String(value);
      } catch (runtimeError) {
        error = String(runtimeError).split("\n").slice(-12).join("\n").slice(0, 3000);
        status = "failed";
      }
    }
    const cell = { index, stdout: stdout.slice(0, 10000), result, error };
    cells.push(cell);
    send(Object.assign({ type: "cell" }, cell));
  }

  send({ type: "done", status, cells });
}

self.onmessage = (event) => {
  if (event.data && event.data.type === "run") {
    void run(event.data);
  }
};
