import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { copyFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const configDir = dirname(fileURLToPath(import.meta.url));
const webPort = Number(process.env.KIVORA_WEB_PORT ?? 5173);
const apiPort = Number(process.env.KIVORA_API_PORT ?? 4317);

/**
 * Copy the Pyodide runtime files (the WASM Python sandbox) into
 * `public/pyodide/`, served by the dev server and copied into every build.
 * The folder is git-ignored; it is restored by `pnpm install`. If the
 * package is missing (fresh clone without install), the sandbox probe
 * honestly reports execution unavailable.
 */
function copyPyodide(): Plugin {
  return {
    name: "copy-pyodide",
    buildStart() {
      const source = resolve(configDir, "node_modules/pyodide");
      const target = resolve(configDir, "public/pyodide");
      if (!existsSync(source)) return;
      mkdirSync(target, { recursive: true });
      for (const file of [
        "pyodide.mjs",
        "pyodide.asm.mjs",
        "pyodide.asm.wasm",
        "python_stdlib.zip",
        "pyodide-lock.json",
      ]) {
        try {
          copyFileSync(resolve(source, file), resolve(target, file));
        } catch {
          // Missing optional file: the probe reports what is available.
        }
      }
    },
  };
}

/**
 * The production server attaches a locked-down Content-Security-Policy to the
 * sandbox worker (see sandbox_worker_csp in src/kivora/api/app.py). Mirror it
 * in the dev server so the boundary is exercised during development too.
 */
function sandboxWorkerCsp(): Plugin {
  return {
    name: "sandbox-worker-csp",
    configureServer(server) {
      server.middlewares.use("/sandbox/worker.js", (request, response, next) => {
        const host = request.headers.host ?? "127.0.0.1:5173";
        const origin = `http://${host}`;
        response.setHeader(
          "Content-Security-Policy",
          `default-src 'none'; script-src ${origin}/pyodide/ ${origin}/sandbox/ 'wasm-unsafe-eval'; ` +
            "connect-src 'none'; img-src 'none'; form-action 'none'; base-uri 'none'",
        );
        next();
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), copyPyodide(), sandboxWorkerCsp()],
  server: {
    host: "127.0.0.1",
    port: webPort,
    strictPort: true,
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${apiPort}`,
        changeOrigin: false,
      },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: true,
    chunkSizeWarningLimit: 1600,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("@clerk")) {
            return "clerk";
          }
        },
      },
    },
  },
});
