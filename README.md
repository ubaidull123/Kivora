# Kivora

Turn course materials into a study plan. Keep a textbook, lecture slides, notes and assignments together, then track what still needs work. Courses and checklists work without an account or AI provider.

[Download the latest release](https://github.com/ubaidull123/Kivora/releases/latest) · [Report a problem](https://github.com/ubaidull123/Kivora/issues) · [Update guide](docs/UPDATER.md)

![River Ecology in Kivora with a sample field survey attached](docs/river-ecology.png)

## Install

### Windows x64

1. Open [Releases](https://github.com/ubaidull123/Kivora/releases/latest) and download the versioned **Kivora-Setup** executable and **SHA256SUMS.txt** from the same release.
2. In PowerShell, run `Get-FileHash .\Kivora-Setup-*.exe -Algorithm SHA256` in the download folder. Match the hash for your filename before opening it.
3. Run Setup as your usual user. Keep your existing workspace when upgrading. Launch Kivora from Start. The installer bundles Python and the web interface.

The native window uses Microsoft Edge WebView2. If the window fails to open, try `kivora --web` in a newly opened terminal. Never bypass a security warning for a file you cannot verify.

### macOS and Linux

Use Bash, curl and [uv](https://docs.astral.sh/uv/). The script offers a per-user installation via uv and automatically installs uv if missing. Internet access is needed to obtain Python 3.12 and package dependencies.

```bash
curl -fsSL https://raw.githubusercontent.com/ubaidull123/Kivora/master/scripts/install.sh -o kivora-install.sh
less kivora-install.sh
bash kivora-install.sh
kivora --web
```

If GitHub's metadata service is unavailable, download the **versioned** wheel from Releases. From a folder containing just that wheel, run the following command. Avoid the legacy alias `kivora-cli.whl`, which lacks a valid wheel version.

```bash
uv tool install --reinstall --python 3.12 ./kivora-*-py3-none-any.whl
```

Reopen your terminal if the command is missing. Check `uv tool dir --bin` and run `uv tool update-shell` if necessary. Browser mode needs a modern browser. Native mode (`--desktop`) additionally needs a working pywebview backend, such as GTK with WebKitGTK on Linux. There is no standalone phone installer.

## Try it in five minutes

1. Launch `kivora setup --web`. Choose **Continue without sign-in**, enter a profile name, confirm the workspace folder and select **Skip AI Setup**.
2. Open **Courses → New course**. Enter *River Ecology* and the code *ECO 201*.
3. Use **Add book** for a PDF or **Add slides** for PDF or PowerPoint slides. Open the attachment to check the source.
4. Select **Add assignment**. Give it a title such as *Compare oxygen levels at two river sites*. Put each task on its own checklist line. Save, check off a task and reload to see the saved progress.
5. Link a note with page references and your observations. Return to **Home** or **Upcoming** to plan your next session.

### Optional models

In Settings, pick a provider and model. For Ollama, start the local server and install the selected model first. For hosted services, configure the provider key and check its usage limits and charges. Agent workflows require compatible tool calling. Review references, calculations and generated documents before using them.

## Data and privacy

The Python service listens on loopback by default. Keep it there. Anyone who can access the local API may be able to read or change your work. Hosted AI requests can include prompt text and course material. Sign-in, support and update checks also use the network. Keys use the OS credential store when available and may fall back to a restricted local file. Protect your account and backups.

| System | Default workspace |
| --- | --- |
| Windows | `%LOCALAPPDATA%\Kivora` |
| macOS | `~/Library/Application Support/Kivora` |
| Linux | `~/.local/share/Kivora` or your XDG data location |

Close Kivora before copying the **entire** workspace, including SQLite, attachments and artifacts. Keep backups separate. A custom folder takes precedence over the defaults.

## Troubleshooting

| Symptom | What to try |
| --- | --- |
| Download reports 401 or 403 | Use the public Releases link above and the versioned file. |
| Old work seems missing | Close the app. Locate the original folder containing `kivora.db` and launch `kivora --web --data-dir "/path/to/folder"`. Back it up before changing settings. |
| Browser cannot connect | Run `kivora --headless --port 4317` and use the actual loopback URL printed in the terminal. A busy port can change it. Check `/api/health`. |
| API works but the interface is missing | Reinstall the versioned wheel or rebuild the UI in a source checkout. |
| Provider fails | Verify the endpoint, key, model ID and tool support. Local coursework remains available with AI disabled. |

## Develop

Use Python **3.12**, uv, Node.js 24 and pnpm 10. From the repository root run the following.

```bash
uv sync --all-extras --frozen
pnpm --dir web install --frozen-lockfile
pnpm --dir web build
uv run kivora --web --data-dir .dev-workspace
```

React and Vite live in `web/`. FastAPI serves the built files and the API from `src/kivora/api/`. Services use SQLite with migrations in `alembic/`. The CLI and desktop window share `src/kivora/__main__.py`. Hatch bundles the UI and migrations into the wheel. PyInstaller and Inno Setup build the Windows distribution. The separate `landing/` site handles download redirects for older clients.

```bash
uv run ruff check src tests scripts hatch_build.py
uv run pyright
uv run pytest --ignore=tests/e2e
pnpm --dir web lint
pnpm --dir web typecheck
node --test landing/test/download.test.js
uv build --wheel
```

For browser tests, install Chromium with `uv run playwright install chromium`. Start a separate `uv run kivora --headless --data-dir .e2e-data --port 4317` and run `KIVORA_E2E_URL=http://127.0.0.1:4317 uv run pytest tests/e2e` in a second Bash terminal. Use disposable data only. See [CI](.github/workflows/ci.yml) for the full environment and platform checks.
