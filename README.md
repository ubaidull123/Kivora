<div align="center">
  <img src="src/kivora/assets/icon.png" width="76" alt="">
  <h1>Kivora</h1>
  <p><strong>A study workspace that keeps your deadlines, notes and course materials together.</strong></p>
  <p>
    <a href="https://github.com/ubaidull123/Kivora/releases/tag/v2.0.2"><img alt="Release 2.0.2" src="https://img.shields.io/badge/release-v2.0.2-5948ef"></a>
    <a href="https://github.com/ubaidull123/Kivora/actions/workflows/ci.yml"><img alt="Build and test status" src="https://github.com/ubaidull123/Kivora/actions/workflows/ci.yml/badge.svg?branch=master"></a>
    <a href="#build-and-contribute"><img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB"></a>
  </p>
  <p>
    <strong><a href="https://kivora.ubaidullahsaeed.me/download/Kivora-Setup.exe">Download for Windows</a></strong>
    &nbsp; · &nbsp; <strong><a href="#macos-and-linux">Install on macOS or Linux</a></strong>
    &nbsp; · &nbsp; <strong><a href="https://kivora.ubaidullahsaeed.me/#demo">Watch the demo · 1:21</a></strong>
  </p>
</div>

Open Kivora before class to see what’s due. After class, attach the lecture slides, link a note to the assignment and check off the first task. When you come back tomorrow, the source material and your progress are still together on your computer.

**No account or AI key is required** for courses, notes, files or planning.

[![Kivora Home showing the next assignment, upcoming deadlines and recent notes](landing/public/shots/home-1600.webp)](landing/public/shots/home-1600.webp)

[Product tour](#product-tour) · [Install](#install-kivora) · [First session](#first-session) · [Privacy](#privacy-and-backups) · [Troubleshooting](#troubleshooting) · [Contribute](#build-and-contribute)

## Product tour

[**Watch the 81-second walkthrough**](https://kivora.ubaidullahsaeed.me/#demo) · [Download the MP4](https://kivora.ubaidullahsaeed.me/Kivora-demo.mp4)

Follow a sample River Ecology course from first launch to a saved checklist. The silent recording includes on-screen captions and shows the workspace reopening after a restart.

| Plan your week | Find your evidence |
| --- | --- |
| [![Assignments grouped by deadline and marked with priority and course](landing/public/shots/assignments-800.webp)](landing/public/shots/assignments-1600.webp) | [![Lecture and reading notes organized by course](landing/public/shots/notes-800.webp)](landing/public/shots/notes-1600.webp) |
| **Assignments** brings deadlines across courses into one list. Filter by course or status, open a brief and turn it into a checklist. | **Notes** keeps lecture ideas and reading responses with their courses. Search by topic and link a note to the assignment it supports. |

### From field notes to a lab report

Imagine you need to compare oxygen levels at two river sites. Create **River Ecology**, attach the survey PDF under **Course materials**, then create an assignment with a due date. Give yourself three steps.

- [x] Read the field notes and record the page numbers.
- [ ] Calculate the difference between the two sites.
- [ ] Write down another explanation for the result.

Link a note containing your calculations. The checklist records where you stopped, and the PDF stays with the course for the next draft.

<details>
<summary><strong>See the River Ecology workspace and its attached survey</strong></summary>

![River Ecology with River survey.pdf attached as a course book](docs/river-ecology.png)

</details>

**Optional AI assistance.** Connect a compatible model in Settings to ask questions about course materials or draft a work plan. Try asking which observations support your comparison and which details are missing. Check the answer against the original pages before using it. Tool support varies by model.

## Install Kivora

| Platform | Distribution | Verified for [2.0.2](https://github.com/ubaidull123/Kivora/actions/runs/52872435589) |
| --- | --- | --- |
| Windows x64 | [Setup executable](https://github.com/ubaidull123/Kivora/releases/download/v2.0.2/Kivora-Setup-2.0.2.exe) | Fresh install, launch, uninstall and upgrade from 2.0.1 with saved coursework |
| macOS · Apple Silicon and Intel | [CLI wheel](https://github.com/ubaidull123/Kivora/releases/download/v2.0.2/kivora-2.0.2-py3-none-any.whl) | Installation, local server and setup page on both architectures |
| Linux · x64 and ARM64 | Same CLI wheel | Installation, local server and setup page on Ubuntu 24.04 |

Kivora runs on your computer. Browser mode opens a local page. There is no standalone iOS or Android app.

### Windows

1. Download [Kivora-Setup-2.0.2.exe](https://github.com/ubaidull123/Kivora/releases/download/v2.0.2/Kivora-Setup-2.0.2.exe) and [SHA256SUMS.txt](https://github.com/ubaidull123/Kivora/releases/download/v2.0.2/SHA256SUMS.txt).
2. The Windows installer is **unsigned**. In PowerShell, run the command below from the download folder. Compare the result with the installer entry in the checksum file. Stop if they differ.
3. Run Setup as your usual user and open **Kivora** from Start. Setup includes Python. The native window uses Microsoft Edge WebView2.

```powershell
Get-FileHash .\Kivora-Setup-2.0.2.exe -Algorithm SHA256
```

### macOS and Linux

With Bash and curl, download and review the [installer](https://kivora.ubaidullahsaeed.me/install.sh), then run it. It installs [uv](https://docs.astral.sh/uv/) if needed and uses Python 3.12 in an isolated tool environment. The first install needs internet access.

```bash
curl -fsSL https://kivora.ubaidullahsaeed.me/install.sh -o kivora-install.sh
less kivora-install.sh
bash kivora-install.sh
kivora --web
```

<details>
<summary><strong>Install exactly 2.0.2 with uv, or update an existing installation</strong></summary>

```bash
uv tool install --reinstall --python 3.12 https://github.com/ubaidull123/Kivora/releases/download/v2.0.2/kivora-2.0.2-py3-none-any.whl
```

To update to the latest release, close Kivora, back up the workspace and rerun the installer. Windows users can follow the [updater and recovery guide](docs/UPDATER.md).

</details>

## First session

1. Choose **Continue without sign-in**, enter a name and confirm the workspace folder. Choose **Skip AI Setup** to start locally.
2. Open **Courses → New course**. Enter a course name and code. Use **Add book** for a PDF or **Add slides** for a PDF or PowerPoint deck.
3. Select **Add assignment**, choose a deadline and put each checklist item on a separate line. Save, complete one item and reopen the assignment to see your progress.

## Privacy and backups

- **Storage.** Kivora stores SQLite data, attachments and generated files in your workspace. Close the app and copy the **whole folder** before upgrading or moving computers.
- **Network.** Keep the local server on loopback. Anyone who can reach the API may be able to read or modify coursework. Sign-in, update checks and hosted models use the network.
- **Models.** Hosted requests can include prompts and source material. Check provider costs and retention policies. To try a local model, start Ollama and select a model you have installed. Credentials use the OS keyring when available and can fall back to a restricted local file.

<details>
<summary><strong>Default workspace locations</strong></summary>

| System | Folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\Kivora` |
| macOS | `~/Library/Application Support/Kivora` |
| Linux | `~/.local/share/Kivora` or your XDG data location |

A custom workspace can be elsewhere. Look for the folder containing `kivora.db`.

</details>

## Troubleshooting

| Symptom | What to try |
| --- | --- |
| Command missing | Reopen the terminal. For uv installs, run `uv tool update-shell` and check `uv tool dir --bin`. |
| Window fails to open | Try `kivora --web`. Native mode needs a working pywebview backend. On Linux this can be GTK with WebKitGTK. |
| Browser cannot connect | Run `kivora --headless` and open the loopback URL printed in the terminal. A busy port can change it. Check `/api/health` at that address. |
| Work appears missing | Close the app and back up the original folder. Run `kivora --web --data-dir "/path/to/folder"` with the directory containing your database. |
| Download fails | Use the versioned files on [GitHub Releases](https://github.com/ubaidull123/Kivora/releases/tag/v2.0.2). Choose the wheel whose name includes the version. |

[Report a bug](https://github.com/ubaidull123/Kivora/issues) with your OS, Kivora version and steps to reproduce it. GitHub issues are public. Remove names, email addresses, coursework and credentials.

## Build and contribute

The React interface talks to a local FastAPI server. The desktop window and browser share that server, the SQLite database and the same migrations.

| Area | Start here |
| --- | --- |
| UI and navigation | [React routes](web/src/routes) and [components](web/src/components) |
| Launch and API | [CLI entry point](src/kivora/__main__.py) and [FastAPI app](src/kivora/api/app.py) |
| Storage and upgrades | [Workspace paths](src/kivora/core/paths.py) and [Alembic migrations](alembic/versions) |
| Distribution | [Wheel assets](hatch_build.py), [PyInstaller](kivora.spec), [Windows Setup](installer/kivora.iss) and [CI](.github/workflows/ci.yml) |

Use Python **3.12**, uv, Node.js 24 and pnpm 10. From a fresh checkout, build the frontend before launching the app.

```bash
git clone https://github.com/ubaidull123/Kivora.git
cd Kivora
uv sync --all-extras --frozen
pnpm --dir web install --frozen-lockfile
pnpm --dir web build
uv run kivora --web --data-dir .dev-workspace
```

<details>
<summary><strong>Run checks and build a wheel</strong></summary>

```bash
uv run ruff check src tests scripts hatch_build.py
uv run pyright
uv run pytest --ignore=tests/e2e
pnpm --dir web lint
pnpm --dir web typecheck
node --test landing/test/download.test.js
uv build --wheel
```

For browser tests, install Chromium with `uv run playwright install chromium`. Start `uv run kivora --headless --data-dir .e2e-data --port 4317` and run `KIVORA_E2E_URL=http://127.0.0.1:4317 uv run pytest tests/e2e` in a second Bash terminal. Use disposable data. See [the workflow](.github/workflows/ci.yml) for the full test environment.

</details>
