#!/usr/bin/env bash
# Install Kivora from a local checkout and expose the `kivora` command.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required: https://docs.astral.sh/uv/getting-started/installation/" >&2
  exit 1
fi

if ! command -v pnpm >/dev/null 2>&1; then
  echo "pnpm is required: https://pnpm.io/installation" >&2
  exit 1
fi

echo "Building the Kivora web UI..."
pnpm install --dir web
pnpm --dir web build

echo "Installing the kivora command..."
uv tool install . --force

echo
echo "Kivora is installed."
echo "Run: kivora"
echo "It will ask whether to open the desktop window or your browser."
echo
echo "If 'kivora' is not on your PATH, run: uv tool update-shell"
