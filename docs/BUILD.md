# Building and running Kivora

## Prerequisites

- Windows 10/11 x64 for the packaged app.
- Node.js 22+ (24 LTS recommended) and pnpm 10+ for the frontend.
- `uv` and Python 3.12 for the backend.

The repo pins Python with `.python-version`. `uv sync` installs Python 3.12 if it
is missing.

## Install as a local CLI

For a normal local install, use the installer for your shell:

```bash
./scripts/install.sh        # macOS / Linux
.\scripts\install.ps1       # Windows PowerShell
kivora
```

The script:

1. builds the React UI;
2. installs the Python package with `uv tool install . --force`;
3. exposes the `kivora` command.

`kivora` asks whether to open the desktop window or the browser. Use
`kivora --desktop`, `kivora --web`, or `kivora --headless` to skip the prompt.
If `kivora` is not on your PATH, run `uv tool update-shell`.

Print a shell completion script with:

```bash
kivora --completions bash
kivora --completions zsh
kivora --completions fish
kivora --completions powershell
```

The wheel contains both `kivora/web` and `kivora/alembic`, so the installed
command can serve the UI and apply migrations outside the checkout. The install
script builds the UI first; `uv tool install .` on its own requires
`web/dist/index.html` to exist.

## First development setup

```bash
pnpm bootstrap
```

This runs:

- `pnpm install`
- `uv sync --all-extras`
- `uv run playwright install chromium`

## Development

```bash
pnpm dev           # API + Vite + pywebview window
pnpm dev:web       # API + Vite + default browser
pnpm dev:headless  # API + Vite, no window/browser
```

Development data lives in `.kivora-data/` and is git-ignored. The packaged app
uses the OS data folder.

Ports:

- API: `127.0.0.1:4317`
- Vite: `127.0.0.1:5173`

Vite proxies `/api` to the backend, so the browser UI and desktop window use the
same code.

## Checks

```bash
uv run pytest -q
KIVORA_E2E_URL=http://127.0.0.1:4317 uv run pytest tests/e2e -q
uv run ruff check src tests scripts hatch_build.py
uv run pyright
uv run python scripts/secret_scan.py
pnpm --dir web lint
pnpm --dir web typecheck
pnpm --dir web build
uv run python scripts/check_bundle_size.py
```

The browser suite includes an axe-core WCAG A/AA scan of the primary screens.
It needs `axe-core` from `web/node_modules`; `pnpm bootstrap` installs it.

## Test AI locally without a provider key

Start the bundled mock server:

```bash
uv run python scripts/mock_openai_server.py --port 4330
```

In Settings choose **Custom**, open **Advanced** values and use:

- Base URL: `http://127.0.0.1:4330/v1`
- Model: `mock-model`

Click **Test connection**. This exercises the same FastAPI → LangChain →
OpenAI-compatible HTTP path as a real provider, without network access or a key.

The Phase 4 agent tests use fake structured outputs, and the browser E2E suite
mocks `/api/config` and the agent endpoints. CI therefore needs no provider key.
For a manual real-provider check, connect a provider in Settings, open a note and
click **Summarize**, open an assignment and click **Break it down**, or use
**Use AI planning** on the Create card. Keep prompts small and use a free model
while testing.

## Build the desktop bundle

```bash
pnpm build
```

On macOS this produces `dist/Kivora.app` and `dist/Kivora/`. On Windows it
produces `dist/Kivora/Kivora.exe`, which the Inno Setup script packages.

## Windows installer

The installer is built in GitHub Actions on `windows-latest`:

```text
uv sync --all-extras --frozen
pnpm install --dir web --frozen-lockfile
pnpm --dir web build
uv run pyinstaller kivora.spec --noconfirm
scripts\sign_windows.ps1 -Path dist\Kivora\Kivora.exe   # optional, needs a cert
choco install innosetup -y
ISCC.exe installer\kivora.iss
scripts\sign_windows.ps1 -Path dist\installer\Kivora-Setup-0.1.0.exe
```

The job then silently installs, launches, and uninstalls the installer while
checking the API, writes `dist/installer/SHA256SUMS.txt`, and uploads both the
installer and checksum file as `kivora-windows-installer`.

The result is `dist/installer/Kivora-Setup-0.1.0.exe`.

The installer:

- installs per-user to `%LOCALAPPDATA%\Programs\Kivora`;
- needs no admin rights;
- keeps user data in `%LOCALAPPDATA%\Kivora`;
- creates Start Menu and optional desktop shortcuts.

## Release

The release gate, manual Windows matrix, signing setup, checksums, tagging,
upgrade test, and rollback are in [`RELEASE.md`](RELEASE.md). Generate the macOS
signature with:

```bash
CODESIGN_IDENTITY="Developer ID Application: ..." ./scripts/sign_macos.sh
```

Without a certificate, the script falls back to an ad-hoc signature.

## Troubleshooting

**pnpm not found**

```bash
npm install -g pnpm@10
```

**Port 4317 or 5173 in use**

Stop the old dev process. The dev script deliberately uses fixed ports so the
Vite proxy stays predictable. The packaged app picks a free port if 4317 is
busy.

**Keychain/Credential Manager error**

The settings page shows "Credential store unavailable". Kivora will not store the
key in plaintext. On Linux, install a Secret Service provider (GNOME Keyring or
KWallet). Windows and macOS use the built-in stores.

**PyInstaller misses a module**

Add the module to `hiddenimports` in `kivora.spec`, rebuild, and test the
packaged binary. The build log lists missing imports.

**Windows SmartScreen warning**

The installer is unsigned in v1. Choose "More info" → "Run anyway", or add a
code-signing certificate later.

**PDF has missing glyphs**

Kivora bundles Noto Sans regular/bold/italic. It covers Latin, Greek, and
Cyrillic. CJK, Arabic, and other large scripts still need additional fonts
(B-054). If the assets are missing, the renderer falls back to Helvetica.
