# Phase 16 — Premium UX and visual redesign

Phase 16 redesigns the interface into a deliberate, calm workspace while
keeping every behavior, route, and data contract. Screenshots:
`docs/screenshots/phase16-*.png`.

## Phase 1 — audit

Reviewed the shell, all 15 routes, the primitives, and the light/dark themes
against the Activity and Settings baselines. The highest-impact problems:

1. **Container noise.** Nearly every block was a bordered card; Settings had
   cards inside cards (Agent limits, Export/Import, backups, reset) and the
   Assistant had a panel inside a panel. Borders, not hierarchy, did the
   grouping.
2. **Flat hierarchy.** Section titles, page titles, and metadata differed only
   slightly in size; the eye had no clear entry point.
3. **Generic identity.** The black "K" tile, stock select boxes, and uniform
   pills gave no product character.
4. **Activity rows** were one undifferentiated list inside a single card; the
   "Details" affordance was a browser default disclosure triangle.
5. **Settings** was a long scroll of equal-weight boxes with weak grouping.

Journeys mapped before changing components: create/read courses and
assignments, write and autosave notes, browse files, run the Agent (Ask/Work),
review activity, and manage settings/data.

## Phase 2 — the visual system

- **Typography:** a system serif display face (`Iowan Old Style` / Palatino /
  Georgia) for page titles and the wordmark; the system sans stays for UI
  text. Micro-labels use a tracked uppercase style with a short leading rule.
- **Color:** one coherent warm-paper + evergreen system. `ink-3` was darkened
  (light) and lightened (dark) to keep AA contrast on both `paper` and
  `surface-2`; the accent scale is shared by both themes.
- **Structure over borders:** `Card` is now a borderless, softly shadowed
  panel; `SectionHeader` groups page sections with a heading, an explanation,
  and one hairline. Nested boxes were flattened into rule-separated blocks.
- **Motion:** 150 ms color/transform transitions only, with reduced-motion
  honored globally.
- **Brand details:** a serif "K" monogram with an accent notch beside a
  serif wordmark and a "study workspace" micro-label.

## Phase 3 — representative workflows

- **Activity:** a ledger. Page meta shows run/file counts; compact filters;
  rows have a status spine (dot + ring), agent title, source title, status
  badge with a dot, structured meta (time · provider/model · tokens · ms),
  and an accessible `aria-expanded` Details disclosure with a definition grid.
  Files use format chips and quiet download actions. Empty states are quiet
  medallions, not dashed boxes.
- **Settings:** grouped sections with `SectionHeader`, a two-column field
  rhythm, no nested cards. The AI switch sits with its status badges; model
  limits stay behind the "Advanced model limits" disclosure; the plan quota
  is now exposed (`plan_minute`); Export/Import/Backups are rule-separated
  blocks; Reset keeps a single danger-tinted panel.
- **Assistant:** one soft conversation canvas instead of card-in-card.
  Assistant replies are plain text (no bubble), user turns are soft evergreen
  bubbles; the run activity is a hairline disclosure; approvals keep the warm
  tint; the composer is a single raised panel with the shared segmented
  Ask/Work control, quiet model and context pickers, and a clear Send/Stop.
  The conversation history is a quiet column with a calmer active state.

Shared components were changed first (`AppShell`, `PageHeader`, `Card`,
`SectionHeader`, `Button`, `Badge`/`StatusDot`, `EmptyState`,
`SegmentedControl`), so all screens inherit the system — Home, Courses,
Assignments, Notes, Files, Upcoming, Calendar, and Search were verified for
regressions without page-specific hacks.

## Phase 4 — verification

```text
Backend tests                  240 passed, 38 E2E skipped
Browser E2E                    38 passed (incl. axe on all primary screens,
                               light and dark)
Keyboard                       skip link first, visible focus rings, Details
                               disclosures with aria-expanded
Main bundle                    214.6 kB gzipped / 250 kB budget
```

Screenshots (light, dark, and narrow):

- [`phase16-activity-desktop.png`](screenshots/phase16-activity-desktop.png),
  [`phase16-activity-dark.png`](screenshots/phase16-activity-dark.png),
  [`phase16-activity-mobile.png`](screenshots/phase16-activity-mobile.png)
- [`phase16-settings-desktop.png`](screenshots/phase16-settings-desktop.png),
  [`phase16-settings-dark.png`](screenshots/phase16-settings-dark.png),
  [`phase16-settings-mobile.png`](screenshots/phase16-settings-mobile.png)
- [`phase16-assistant-desktop.png`](screenshots/phase16-assistant-desktop.png),
  [`phase16-assistant-dark.png`](screenshots/phase16-assistant-dark.png)

## Limits

- The redesign is a system change, not a new information architecture; routes
  and page structures are preserved.
- No webfonts are downloaded (offline-first); the display face is the OS
  serif stack.
- Dense data screens (calendar month grid) keep their existing layout with
  only token-level polish.
