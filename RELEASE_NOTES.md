# Kivora 0.1.6 — Release Notes

## Support reports arrive without leaving the app

- **No more GitHub detour.** "Report an issue" and "Send a suggestion" now post
  to the Kivora support service, which files the report in the private review
  queue. The form confirms with the issue number instead of opening a browser.
- **Reports carry who sent them.** A signed-in user's name and account email
  are attached; signed-out users can leave an email if they want a reply.
  Nothing else is sent — no files, chat content, or API keys.
- **Duplicates fold together.** An identical summary adds a note to the open
  report instead of opening a twin issue.
- **Nothing is lost when the service is unreachable.** A failed send is saved
  on the machine instead, and the dialog says so.

# Kivora 0.1.5 — Release Notes

## Sign-up and sign-in

- **Sign-up completes instead of bouncing to sign-in.** The auth page treated
  Clerk's own routing (`#/verify-email-address`) as "switch to the sign-in
  tab", which unmounted the pending sign-up the moment the email code screen
  appeared. Only the explicit Sign In / Create Account tabs switch now, and
  the choice survives a page reload.
- **A first install opens the sign-up form.** The wizard asks the hosted page
  for the Create Account flow, while the page's own tabs still reach an
  existing account.
- **Signing in goes straight to the workspace.** A returning user who signs in
  is no longer sent back to the start of the setup wizard: once their account
  already has a profile and finished onboarding, the app opens the dashboard.
  First installs still continue to the Profile step, which is where the
  workspace folder is chosen.

## Update notification

- **Home now mentions new releases.** When a newer version is published, a
  quiet banner on the Overview page names it and links to **Update Kivora**
  (Windows, self-update) or the download page. Dismissing it hides that
  version only; the next release shows again. The check is cached for an hour
  and stays silent when offline.

# Kivora 0.1.4 — Release Notes

## Sign-in stays inside the app

- **The desktop window no longer leaves for the website.** Clicking
  "Verify Email & Sign In" now opens the system browser (where Google and
  Clerk work normally); the Kivora window stays on the wizard, shows
  "Waiting for your browser…", and moves to the Profile step by itself once
  the trial is activated. If no browser can be launched, the wizard shows the
  link to copy instead of navigating away.
- **No more landing-page dead end.** The sign-in page carries both a callback
  and a `redirect_url`, and the website now forwards a pending Kivora
  sign-in back to `/auth` if Clerk ever falls back to the home page. The
  browser tab finishes on a "Signed in — return to Kivora" page and tries to
  close itself.
- **Google accounts are recognised** through Clerk's verified-email flag, so
  OAuth sign-ins hand off instead of stalling on "Please verify your email".

## In-app updates (Windows)

- **Update now** in Help & support downloads the newest release, verifies it
  against the published SHA-256, and installs it silently in place; Kivora
  reopens on the new version by itself. User data, the workspace folder and
  preferences are untouched. See `docs/UPDATER.md`.
- Builds that cannot install themselves (macOS/Linux, source checkouts) keep
  the **Download update** link.
- Every release publishes `SHA256SUMS.txt`; an installer whose hash does not
  match is never run.

## Support and updates

- **Support reports no longer pretend to be sent.** When remote reporting is
  not configured in the build, the dialog says the report was saved on this
  device and offers a prefilled GitHub issue instead of claiming it was filed.
- **"Check for updates"** no longer reports "you're on the latest version" when
  the check itself failed; it shows the version you are running and says the
  check could not complete.

> Google sign-in additionally requires the Clerk callback
> `https://clerk.ubaidullahsaeed.me/v1/oauth_callback` to be listed in the
> Google Cloud OAuth client. A `redirect_uri_mismatch` error comes from that
> configuration, not from Kivora.

---

# Kivora 0.1.3 — Release Notes

## Setup and sign-in fixes

- **Clean data folder on Windows.** The per-user folder is now
  `%LOCALAPPDATA%\Kivora` (macOS: `~/Library/Application Support/Kivora`,
  Linux: `~/.local/share/Kivora`). Earlier builds put a person's name in the
  path; existing data in that older folder is moved across automatically on
  first launch.
- **A real folder picker.** "Custom folder" in the setup wizard now has a
  Browse… button that opens the operating system's own folder dialog (the
  local server raises it, so it also works in `kivora --web`).
- **Workspace changes actually apply.** Choosing a workspace folder now
  copies the existing database, config, attachments and artifacts to the new
  folder and switches the running session to it, so the next launch no longer
  lands in an empty workspace and asks for setup again.
- **Sign-in comes back to the app.** The hosted sign-in page keeps the
  callback alive across Clerk's redirects and always returns to the local
  app; it no longer falls back to the marketing site. A failed hand-off shows
  a retryable error instead of silently returning to the landing page.
- **Sign-in defaults to Sign In** for returning accounts, with one click to
  create a new account.
- **Installer:** the workspace page uses `%LOCALAPPDATA%\Kivora`, a silent
  install no longer skips the workspace pointer, and uninstalling removes the
  `kivora` entry from the user PATH. Workspace data is never deleted.
- **Timezones work on Windows.** Windows ships no IANA timezone database, so
  saving a timezone (the Profile step of setup) failed with a validation
  error and the dashboard fell back to UTC. Kivora now bundles `tzdata` and,
  if the database is ever missing, keeps a valid zone name instead of
  blocking setup.
- The `kivora` CLI launcher is no longer overwritten with an invalid
  `-m kivora` command in the packaged Windows build.

---

# Kivora 0.1.0 — Release Notes

Kivora is a local-first student workspace. This is the first release candidate
for Windows, with a matching macOS/Linux source install.

## What is included

- Courses, assignments, checklists, notes with autosave, FTS5 search, and one
  attachment per note.
- Dashboard, Upcoming, and Calendar views.
- Sixteen artifact formats: Markdown, HTML, PDF, DOCX, PPTX, XLSX, CSV, JSON,
  Jupyter notebooks, Python, JavaScript, TypeScript, SQL, ZIP, Mermaid SVG, and
  static SVG.
- Optional AI: note summaries, assignment breakdowns, and artifact planning
  through any OpenAI-compatible provider, with editable quotas, deterministic
  fallbacks, and a local audit trail.
- Data ownership: JSON/CSV/ZIP export, validated JSON/CSV import, local
  backups, whole-workspace restore, and a typed full reset.
- Hardening: CSP/security headers, CI secret scan, axe-core WCAG A/AA checks,
  a main-bundle budget, database-level uniqueness, and typed destructive
  confirmations.
- A redesigned interface with semantic light/dark/system themes, a stable
  compact shell, responsive mobile navigation, explicit pagination, a file-type
  dropdown, and a persistent Agent workspace. Ask mode is read-only; Work mode
  shows a plan and uses real built-in tools to search, summarize, break down, or
  create a validated artifact. Conversations stream, retain history, and support
  retry, stop, rename, archive, and delete.
- Agent settings support one to five pinned chat models on the existing provider
  connection, with a clear default and advanced limits collapsed by default.
  External MCP/plugin installation and per-connection credentials remain
  deferred.
- Assignments can hold uploaded files (PDF, DOCX, XLSX, CSV, notebooks, and
  source code). The Agent extracts a structured, editable work plan with
  dependency-aware steps and rubric checks, reads the files as untrusted data,
  produces an analysis notebook, executes it in a built-in WASM Python sandbox
  (no network, no host files, killed at its time limit), and records
  verification evidence against the plan steps. Reports can be built from the
  captured results.
- A single `settings.json` in the data folder adjusts Kivora's own limits
  (chat rate, agent tool/wall/recursion budgets) with safe clamped ranges.
- Automatic safety backups can run once a day at startup; old snapshots are
  pruned and backups can be deleted from Settings.
- Portable JSON export can embed attachments and artifacts, and import restores
  files plus AI summary history.
- Notes support tags and tag filtering; search pages through server results and
  offers an approximate substring fallback.
- AI summaries keep history and show when they are stale; Breakdown no longer
  duplicates existing checklist steps; Agent chat streams typed events and can
  be cancelled server-side.
- Calendar has a Monday–Sunday week view with drag-to-reschedule and keyboard
  move controls. Activity history can be filtered by agent, status, and date.
- Notes can hold up to 12 attachments with per-file preview/download/delete,
  including read-only Markdown and text previews.
- Course detail supports persisted manual assignment ordering with drag handles
  and keyboard-accessible move controls.
- PDF text in Latin, Greek, and Cyrillic using bundled Noto Sans.

## Install

### CLI from source

Requirements: Python 3.12, `uv`, Node.js 22+, and pnpm 10+.

```bash
./scripts/install.sh        # macOS / Linux
.\scripts\install.ps1       # Windows PowerShell
kivora
```

Kivora asks whether to open the desktop window or the browser. Flags:
`--desktop`, `--web`, `--headless`, `--data-dir`, `--port`, `--host`,
`--no-browser`, `--debug`, `--version`.

Shell completion is available without extra packages:

```bash
kivora --completions bash
kivora --completions zsh
kivora --completions fish
kivora --completions powershell
```

### Windows installer

The per-user installer is uploaded by GitHub Actions as
`kivora-windows-installer`. It installs to
`%LOCALAPPDATA%\Programs\Kivora` without admin rights. A `SHA256SUMS.txt` file
is included in the artifact.

The installer is **unsigned in 0.1.0**, so Windows SmartScreen may show a
warning. The signing hook is ready for a future certificate (see
[`docs/RELEASE.md`](docs/RELEASE.md)).

## Upgrade

Install over the previous version. User data stays in the OS data folder:

```
Windows: %LOCALAPPDATA%\Kivora\
macOS:   ~/Library/Application Support/Kivora/
Linux:   ~/.local/share/kivora/
```

Create a backup in **Settings → Data & backups** before upgrading. The database
migrates automatically on launch; keep the previous installer for rollback.

## Known issues and limits

- The real Windows GUI checklist still needs a manual pass on physical Windows
  10/11 hardware (B-040). CI automates installer install/launch/uninstall and
  API smoke tests.
- Windows installer and macOS app signing require certificates that are not in
  the repository (B-041/B-042). The installer is unsigned for 0.1.0.
- Auto-update is not included; upgrade by installing the new build (B-043).
- CJK and Arabic PDF text still needs additional fonts (B-054).
- Scheduled backups run only at startup; there is no continuous in-app backup
  scheduler (B-068).
- Generated code runs only inside the WASM sandbox, where only the Python
  standard library is available; numpy/pandas/matplotlib/scikit-learn are not
  bundled yet.
- Multi-model benchmark comparisons and a runtime numerical cross-check for
  arbitrary reports remain deferred (B-094, B-095).
- JSON import restores text data; artifact/attachment binaries travel in the
  ZIP export and full backup (B-055).
- The Activity viewer pages the latest 500 runs with agent, status, and date
  filters.
- Code and notebooks are generated and validated but never executed.
- No cloud sync, hosted accounts, collaboration, mobile apps, LMS adapters,
  plugin marketplace, or public API.

## Privacy

AI is the only network call. It is off by default, uses the provider and key the
user supplies, and stores keys only in the OS credential store. There is no
telemetry.

## Verification

See [`docs/PHASE-5.md`](docs/PHASE-5.md) and
[`docs/PHASE-6.md`](docs/PHASE-6.md) for the test counts, packaged-app checks,
and release-gate status.
