"""The code sandbox must not be able to reach the Kivora API or the network.

Generated Python runs in a WASM VM inside a worker whose own response carries
``connect-src 'none'``. These tests try to escape through the routes Python
has to the host: Pyodide's ``js`` bridge, ``pyfetch``, XHR, sockets, and the
original native ``fetch`` recovered from the prototype chain (which isolates
the Content-Security-Policy from the worker's own JavaScript lockdown).
"""

from __future__ import annotations

import os

import pytest
from playwright.sync_api import Page

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")

RUNNER = """
async ({ sources }) => {
  const files = {};
  const wanted = [
    ["pyodide.asm.wasm", "application/wasm"],
    ["python_stdlib.zip", "application/zip"],
    ["pyodide-lock.json", "application/json"],
    ["pyodide.mjs", "text/javascript"],
    ["pyodide.asm.mjs", "text/javascript"],
  ];
  for (const [name, type] of wanted) {
    const response = await fetch("/pyodide/" + name);
    files[name] = { bytes: await response.arrayBuffer(), type };
  }
  return await new Promise((resolve) => {
    const worker = new Worker("/sandbox/worker.js");
    const timer = setTimeout(() => { worker.terminate(); resolve({ timeout: true }); }, 90000);
    worker.onmessage = (event) => {
      if (event.data.type === "done") {
        clearTimeout(timer);
        worker.terminate();
        resolve(event.data);
      }
    };
    worker.onerror = (event) => resolve({ workerError: String(event.message) });
    worker.postMessage({ type: "run", sources, maxOutputChars: 40000, files });
  });
}
"""

ESCAPES = {
    "js.fetch to the API": (
        "import js\nr = await js.fetch('/api/config')\nawait r.text()"
    ),
    "pyfetch to the API": (
        "from pyodide.http import pyfetch\n"
        "r = await pyfetch('/api/diagnostics')\nawait r.string()"
    ),
    "XMLHttpRequest": (
        "import js\nx = js.XMLHttpRequest.new()\n"
        "x.open('GET', '/api/config', False)\nx.send()\nx.responseText"
    ),
    "WebSocket": "import js\njs.WebSocket.new('ws://127.0.0.1:1/x')",
    "importScripts": "import js\njs.importScripts('/api/config')",
    "native fetch from the prototype chain": (
        "import js\n"
        "obj = js.Object.getPrototypeOf(js)\n"
        "while obj is not None and obj != js.Object.prototype:\n"
        "    d = js.Object.getOwnPropertyDescriptor(obj, 'fetch')\n"
        "    if d:\n"
        "        r = await d.value.call(js, '/api/config')\n"
        "        break\n"
        "    obj = js.Object.getPrototypeOf(obj)\n"
        "await r.text()"
    ),
    "raw socket": (
        "import urllib.request\n"
        "urllib.request.urlopen('http://127.0.0.1/api/config').read()"
    ),
}


def test_sandbox_runs_python_but_cannot_reach_the_api(page: Page) -> None:
    page.goto(BASE_URL)
    names = list(ESCAPES)
    sources = ["print(sum(range(10)))\n2 + 2", *ESCAPES.values()]
    result = page.evaluate(RUNNER, {"sources": sources})

    assert "cells" in result, result
    sanity, *attempts = result["cells"]
    assert sanity["error"] is None
    assert sanity["result"] == "4"
    assert sanity["stdout"].strip() == "45"

    for name, cell in zip(names, attempts, strict=True):
        output = f"{cell['result']} {cell['stdout']}"
        assert "profile_name" not in output, f"{name} read the API"
        assert "data_dir" not in output, f"{name} read the API"
        assert cell["error"], f"{name} should have failed"


def test_sandbox_worker_response_forbids_network(page: Page) -> None:
    response = page.request.get(f"{BASE_URL.rstrip('/')}/sandbox/worker.js")
    policy = response.headers.get("content-security-policy", "")
    assert "connect-src 'none'" in policy
    assert "'wasm-unsafe-eval'" in policy
