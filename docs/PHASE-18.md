# Phase 18 — A calmer workspace: visible controls, a retractable shell, and an always-on Agent

Phase 18 is a usability pass over the daily surfaces: the navigation rail, the
segmented controls, the Files library, and the Agent connection. It also makes
OpenRouter work out of the box and removes the last switch that could make the
Agent disappear.

## What ships

### The Agent is always on

- The **Enable AI** switch is gone. The Agent is available whenever a provider
  is configured; there is no separate on/off state to discover.
- Stored configurations that saved `enabled: false` are switched on when they
  load, so an old setting cannot leave the workspace without an Agent.
- The field stays in the config payload for data compatibility; no routing or
  database change is needed.

### OpenRouter works

- The preset model `minimax/minimax-m3.1-flash:free` had been retired by
  OpenRouter, so every fresh preset sent requests to a model that no longer
  existed. The preset now points at a live model (`openai/gpt-4.1-mini`).
- Configurations that already saved the retired id are upgraded once when they
  load, so an existing OpenRouter setup recovers without re-picking a model.
- **Load models** asks the provider for its current catalogue and offers the
  ids as you type, so a retired default can never silently break the Agent
  again. It uses the typed key for a new host and the saved key for the saved
  host, with the same host-safety rule as the connection test.
- OpenRouter accepts the `max_completion_tokens` field the app already sends,
  so the request shape needed no change.

### Generous limits

| Limit | Before | Now |
| --- | --- | --- |
| Chat messages / minute | 10 | 60 |
| Summaries / minute | 5 | 30 |
| Breakdowns / minute | 3 | 20 |
| Plans / minute | 5 | 20 |
| Creates / minute | 2 | 30 |
| Creates / day | 20 | 500 |
| Daily token cap | 100,000 | 2,000,000 |

Every value stays adjustable in Settings, and the validation ranges were
widened to match (up to 300/minute, 5,000/day, 50M tokens).

Existing installations are upgraded once on load: values still at the old
defaults move to the new ones, deliberate custom values are preserved, and a
`limits_version` marks the migration so it never runs twice.

### Visible controls

- `SegmentedControl` (Ask/Work, theme, Settings tabs) gained a bordered track,
  a raised and ringed active segment, darker inactive labels, and larger
  targets — legible in both themes.
- The theme switch is now a visible button with a label in the expanded
  sidebar, not a faint icon.

### Retractable sidebar

- **Collapse sidebar** shrinks the rail from 232px to 68px and keeps every
  destination available as an icon with native tooltips and accessible names.
- The preference is stored in `localStorage` and survives reloads.
- The toggle exposes `aria-expanded` and `aria-controls`; the mobile drawer is
  unchanged and always expanded.

### Files library

- **Categories:** All files, Documents, Data, Code & notebooks, Images &
  diagrams, Packages — each with a live count.
- **Search:** instant, by name or format, with a clear action.
- **Sorting:** newest, oldest, name A–Z, largest first, format A–Z.
- **Copy link** per file, plus a loading skeleton and a filtered-empty state
  with a way back.

### Small essentials

- **⌘K / Ctrl+K** opens search from anywhere; the header search shows the hint.
- Tooltips on icon-only controls (needed once the sidebar collapses).
- The package toast now offers a **Download** action.
- Restored native keyboard focus rings on the rail and footer controls.

## Tests

- `tests/test_provider_models.py` — model discovery, key rules per host,
  provider errors reported (not raised).
- `tests/test_config.py` — always-on cutover, generous defaults, accepted and
  rejected ranges.
- `tests/e2e/test_phase18.py` — sidebar collapse/expand/persistence, ⌘K,
  Files categories/search/sort/copy.
- `tests/e2e/test_ui_smoke.py` — the live OpenRouter preset, model loading,
  connection test, and the absence of the enable switch.
- `tests/e2e/test_a11y.py` — axe AA for the Files controls and the collapsed
  rail in both themes.
- CI: Playwright browsers are cached, and the browser job has a 20-minute cap
  after a stalled download once spent 20 minutes in setup.

## Limits and decisions

- Model discovery is an explicit button; it never calls the provider on page
  load.
- One API key is stored per workspace (in the OS credential store). Switching
  to a different host requires typing the key again; this is deliberate.
- The limits are defaults, not hard ceilings; the Settings screen and
  `settings.json` remain the source of truth.
- `kivora-export` and `kivora-backup` remain data-format identifiers in exports
  (B-101 follow-up); they are not generated-file branding.
