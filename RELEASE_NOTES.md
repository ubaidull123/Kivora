# Kivora 2.0.2 — Installation and upgrades

- Include HTTPX SOCKS support for provider and update requests on proxy-configured systems.
- Install the CLI from the public GitHub release or supply a local versioned wheel with `KIVORA_WHEEL_URL`.
- Keep existing custom workspace pointers during Windows upgrades. Back up the workspace before upgrading.
- Read update metadata directly from GitHub. The landing service can also handle missing or expired credentials once deployed.
- Require a built interface for packaged distributions and add platform smoke checks and wheel checksums.

# Kivora 2.0.1 — Release Notes

## In-app updates now finish

- **The update waits for every Kivora process**, not just the one that started
  it. A second instance holding the program files is the most common reason an
  update closed the app and left the old version in place.
- **The installer is retried once** if it exits with an error, and **the app is
  always restarted**, even when the install failed — you are never left with a
  closed window and no application.
- **Every step is logged** to `%TEMP%\\kivora-update-*\\apply-update.log`, so a
  failed update can be explained instead of guessed at.
- **A silent update no longer resets your workspace folder.** The installer was
  deleting the saved workspace pointer because the wizard page it reads is never
  filled during an in-app update.

> Updating from 0.1.6 or 2.0.0 still needs one manual install: those builds
> carry the previous helper. Download `Kivora-Setup-2.0.1.exe`, run it once,
> and every later update is in-app.

# Kivora 2.0.0 — Release Notes

## Chat workspace

- **Three clear regions**: global navigation, conversation history, and the
  conversation itself. The history pane and navigation collapse independently.
- **A calmer header**: the title, a quiet Ask/Work indicator, and one Details
  button. Rename, archive, audit receipts and delete live in a single menu.
  Nothing was removed, only grouped.
- **A focused composer**: attachments, a compact Tools menu (Quiz, Flashcards),
  a clear Ask/Work switch, and a secondary row for model and workspace context.
- **Contextual inspector**, closed by default: conversation details, attached
  context, mode and model, and only the tool capabilities that apply.

## Agent

- **A task-scoped tool menu.** Work runs are given the tools the request needs
  (34 down to 14–17), which is roughly 40% less prompt cost per run on a
  cheaper model.
- **Plan steps complete honestly.** A step is only marked done when the file it
  declared actually passed validation; failures are reported, not hidden.
- **One-click assignment packages** produce their notebook, execution evidence
  and report again (a plan-scoped run always keeps the file tools).
- **Clarifying questions** before the agent builds something ambiguous.
- **Your own API key is never throttled.** The per-minute and daily caps now
  apply only to the hosted trial; above 1.5M tokens a day a notice tells you
  how much has gone out, and nothing is blocked.
- **Editing one AI setting no longer resets the others**, and a failed save
  names the field instead of saying "out of range".

## Files and presentations

- **Presentations are layout-aware**: a validated slide specification, measured
  text fitting, 14 native layouts including architecture, process, timeline and
  charts, and deterministic inspection with bounded repair. Slide counts are
  honoured or refused, not silently exceeded.
- **Documents** gained the same spec-driven renderer with styles, inspection and
  repair.
- **A scanned PDF now says so.** A PDF whose pages are images reports that it
  has no text layer and asks for a text-based copy, instead of appearing empty.

## Sign-in and support

- **Sign-up completes**: the email code screen is no longer torn down by Clerk's
  own routing, and the chosen mode survives a reload.
- **Signing in opens the dashboard** for a returning user instead of restarting
  the setup wizard.
- **Support reports** are filed without leaving the app and reviewed in a
  private queue; identical reports are folded together.

# Kivora 0.1.6 — Release Notes
