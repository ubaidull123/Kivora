import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { copyFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const configDir = dirname(fileURLToPath(import.meta.url));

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

export default defineConfig({
  plugins: [react(), tailwindcss(), copyPyodide()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:4317",
        changeOrigin: false,
      },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: true,
  },
});
