# Phase 7 — Premium UI/UX redesign

Status: **complete** (2026-10-21, commit `018af78`).

## Goals

Kivora now uses one restrained visual language across every screen: warm neutral
surfaces, a muted green accent, compact typography, flat borders, and a stable
application shell. The redesign preserves all backend behavior and real data.

## Design system

- Semantic tokens for background, surface, secondary surface, text, muted text,
  border, accent, success, warning, danger, and overlay.
- Light palette: `#F8F7F4`, `#FFFFFF`, `#F0EFEA`, `#5A7062`, `#242824`,
  `#666C64`. The accent was deepened from the suggested `#788F80` so small text
  passes WCAG 2.2 AA on the accent-soft surface.
- Dark palette: `#191C1B`, `#232725`, `#2C312E`, `#A8C0AD`, `#ECEDE8`,
  `#A0A9A1`.
- One system UI font, a smaller and more consistent heading scale, 8/12 px
  radii, 36/32 px controls, and a restrained shadow on selected controls only.
- System theme detection, manual System/Light/Dark selection, a quick toggle,
  `localStorage` persistence, and a non-secret `theme` value saved in
  `config.json`.

## Navigation and shell

- Compact fixed sidebar with Home, Courses, Assignments, Notes, Upcoming,
  Calendar, Files, Assistant, and Activity, plus Settings and theme controls.
- Search stays in the top bar. Assistant is available in the top bar and in the
  sidebar; no per-page navigation duplicates.
- Mobile uses a focusable drawer with a backdrop instead of a second horizontal
  nav. Escape/backdrop/link activation closes it.
- A skip-to-content link is the first keyboard stop.

## Pagination

| Screen | Page size |
| --- | --- |
| Courses | 15 |
| Assignments | 15 |
| Notes | 15 |
| Files | 15 |
| Search results | 15 |
| Agent runs | 20 |
| Activity files | 10 |

Previous/Next controls show the current page, range, and total. Filters, search
terms, and sort order remain in component state while paging. Loading states are
consistent list spinners, and the sidebar never scrolls with the content.

## Type and density

- Page titles are 26 px; section titles 15 px; body 13–14 px.
- Cards are flat bordered surfaces rather than elevated tiles.
- Lists and compact rows replace repeated dashboard cards.
- Home is now an overview plus one compact Create panel, not an infinitely
  growing dashboard.
- The Create form exposes a native **File type** dropdown with all 16 formats.
- Reading views use a comfortable max width; editors use natural page scroll.

## Assistant

- New `/assistant` workspace with three task modes: plan a file, summarize a
  note, break down an assignment.
- Requests go through an explicit **Review task → Run task** approval step.
- Running state shows progress, the selected provider/model, and a client-side
  cancel control.
- Results show a clean completion card with artifact preview/download, notes, or
  checklist steps.
- Execution details are collapsed by default and contain the run id, provider,
  and model; raw provider traces are never shown.
- Failed tasks can be retried; cancelled and failed tasks remain in the local
  history. History is stored in `localStorage`, capped at 30 turns, and uses CSS
  `content-visibility` so off-screen results are not rendered eagerly.
- AI off shows a calm setup state; AI configuration stays in Settings.

## Screen-by-screen checklist

Tested at **1440×900 desktop**, **834×1112 tablet**, and **390×844 mobile** unless
noted. Light and dark themes, axe-core, overflow, keyboard, and loading states
were exercised as described.

| Screen | Desktop | Tablet | Mobile | Light | Dark | Axe | Overflow |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Home | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Courses | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Course detail | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Assignments | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Assignment detail | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Notes | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Note editor | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Upcoming | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Calendar | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Files | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Assistant | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Activity | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Settings | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Search | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

Screenshots are in [`screenshots/`](screenshots/):
home, courses, assignments, assistant, settings, activity, and mobile/tablet
examples. The darker variants are captured for Home, Courses, Assistant,
Settings, Activity, and Assignment detail.

## Verification

```text
ruff / pyright                         passed
pytest                                128 passed, 24 E2E skipped
Browser E2E                           24 passed
Axe WCAG 2.0/2.1 A + AA               0 violations, light and dark
Horizontal-overflow checks            0 at 1440, 834, and 390 px
Theme persistence                     tested across reload
Pagination                            tested with 16 real courses
Mobile drawer + skip link              tested with keyboard/click
Assistant approval/run/history        tested with a mocked provider response
```

GitHub Actions run
[`39642805290`](https://github.com/ubaidull123/Kivora/actions/runs/39642805290)
is green across Python, Web, Browser, and Windows installer jobs. The Windows job
built, installed, launched, and uninstalled the redesigned app.

The Windows packaged installer path still gates on the Phase 6 release
checklist.

## Limits

> Tracked in [`BACKLOG.md`](BACKLOG.md).

- The assistant is task-oriented, not a general chatbot. Its cancel control
  stops waiting in the interface; the synchronous backend request may still
  finish (B-058).
- History is capped at 30 local turns and uses browser-native
  `content-visibility` rather than a full virtual-list dependency.
- Pagination is client-side because the local dataset is small. Server-side
  cursor pagination remains a future optimization if a workspace grows huge.
- The redesign was visually checked at three widths and in both themes; it was
  not tested on physical mobile hardware.
- The Phase 6 manual Windows GUI and certificate-signing blockers remain open.
