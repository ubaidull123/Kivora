# 02 — User Journeys, Information Architecture, Screens, Wireframes

> **Audience:** the OpenCode implementation agent, the front-end
> engineer, and any reviewer who needs to know what a user sees and
> does in Cogstone. This is the UX source of truth. The PRD
> (`01_PRD.md`) defines *what* and *why*; this doc defines *how it
> feels*. The API contract is in `04_DATA_MODEL_AND_API.md`; the
> Create modal mechanics are in `13_ARTIFACT_GENERATION.md` and
> `14_PLUGIN_AND_CAPABILITY_SYSTEM.md`.
>
> **Read first:** `_CONTEXT.md §4` (architecture), `01_PRD.md §3`
> (personas), `01_PRD.md §5` (functional requirements), and
> `09_DECISIONS_AND_ASSUMPTIONS.md §A` (locked decisions).

---

## 0. Tone and shape

The UI is calm, second-person, and never exclamatory. The copy reads
like a quiet adult explaining things once. Examples of the voice:

- Button label, not celebration: "Save", "Create", "Delete account".
- Empty state: "Nothing due this week. You can breathe, or add an
  assignment." Not "Let's go!" or "Add your first assignment!"
- Error state: "We could not save your note. Your last saved version
  is still here." Not "Whoops! Something went wrong."

No emoji in core copy. No exclamation marks outside of the explicit
copy lines marked in `01_PRD.md`. All times render in the user's
captured IANA timezone. All numbers render in en-US format until the
user changes locale in Settings.

---

## 1. Information architecture

Cogstone's route tree uses Next.js 14 App Router. Every route maps to
a primary entity and a primary permission scope. Server Components
own the data fetch; Client Components own interactivity. The
`(app)` group is the authenticated workspace; `(auth)` is
unauthenticated; route groups do not affect URLs.

### 1.1 Route tree (with primary entity)

```
/
├── (auth)/                          ← unauthenticated layout
│   ├── /                            → marketing landing (public) [Visit]
│   ├── /signup                      → new account           [User]
│   ├── /login                       → existing account      [User]
│   ├── /reset                       → request reset         [User]
│   └── /reset/[token]               → set new password      [User]
│
├── (app)/                           ← authenticated layout
│   ├── /                            → home dashboard        [User: HomeSummary]
│   ├── /courses                     → list of courses       [User: Course[]]
│   ├── /courses/new                 → create course         [User: Course]
│   ├── /courses/[id]                → course detail         [User: Course]
│   ├── /courses/[id]/edit           → edit course           [User: Course]
│   │
│   ├── /assignments                 → all assignments       [User: Assignment[]]
│   ├── /assignments/new             → create assignment     [User: Assignment]
│   ├── /assignments/[id]            → assignment detail     [User: Assignment]
│   ├── /assignments/[id]/edit       → edit assignment       [User: Assignment]
│   │
│   ├── /notes                       → list of notes         [User: Note[]]
│   ├── /notes/new                   → create note           [User: Note]
│   ├── /notes/[id]                  → note editor           [User: Note]
│   ├── /notes/[id]/attach           → attach file           [User: Attachment]
│   │
│   ├── /upcoming                    → today + next 7 days   [User: Assignment[]]
│   ├── /calendar                    → month grid            [User: Assignment[]]
│   │
│   ├── /search                      → results               [User: mixed]
│   │
│   ├── /create                      → Create modal (page)   [User: Artifact]
│   ├── /artifacts                   → artifact list         [User: Artifact[]]
│   ├── /artifacts/[id]              → artifact detail       [User: Artifact]
│   │
│   ├── /settings                    → settings root         [User: User]
│   ├── /settings/profile            → profile + timezone    [User: User]
│   ├── /settings/password           → change password       [User: User]
│   ├── /settings/ai                 → AI opt-in + provider  [User: User]
│   ├── /settings/import             → import (JSON, CSV)    [User: ImportJob]
│   ├── /settings/export             → export account        [User: ExportJob]
│   ├── /settings/delete            → delete account        [User: User]
│   │
│   └── /api/...                     ← route handlers (not in IA but listed in §1.2)
│
└── /offline                         → service-worker fallback page (no entity)
```

### 1.2 API surface (UX-visible)

These are the route handlers the UI talks to. They are listed here
because the screens in §4 reference them by name. Full contracts are
in `04_DATA_MODEL_AND_API.md`.

```
POST   /api/auth/signup
POST   /api/auth/login
POST   /api/auth/logout
POST   /api/auth/reset
POST   /api/auth/reset/[token]

GET    /api/courses
POST   /api/courses
GET    /api/courses/[id]
PATCH  /api/courses/[id]
DELETE /api/courses/[id]

GET    /api/assignments?from=&to=&courseId=&status=
POST   /api/assignments
GET    /api/assignments/[id]
PATCH  /api/assignments/[id]
DELETE /api/assignments/[id]
PATCH  /api/assignments/[id]/checklist

GET    /api/notes
POST   /api/notes
GET    /api/notes/[id]
PATCH  /api/notes/[id]            (autosave target)
DELETE /api/notes/[id]
POST   /api/notes/[id]/attachment
DELETE /api/notes/[id]/attachment

GET    /api/upcoming
GET    /api/calendar?month=
GET    /api/search?q=
GET    /api/home                   (HomeSummary: today + 7d + recent)

POST   /api/artifacts              (Create request)
GET    /api/artifacts
GET    /api/artifacts/[id]
GET    /api/artifacts/[id]/download

POST   /api/import                 (multipart upload)
GET    /api/import/[id]
POST   /api/export                 (start export job)
GET    /api/export/[id]
POST   /api/account/delete         (typed confirmation)

GET    /api/health
```

### 1.3 Mermaid IA graph

```mermaid
graph TD
  Home[ / ]
  Courses[ /courses ]
  CourseNew[ /courses/new ]
  CourseDetail[ /courses/:id ]
  CourseEdit[ /courses/:id/edit ]
  Assignments[ /assignments ]
  AsgNew[ /assignments/new ]
  AsgDetail[ /assignments/:id ]
  AsgEdit[ /assignments/:id/edit ]
  Notes[ /notes ]
  NoteNew[ /notes/new ]
  NoteEdit[ /notes/:id ]
  Upcoming[ /upcoming ]
  Calendar[ /calendar ]
  Search[ /search ]
  Create[ /create ]
  Artifacts[ /artifacts ]
  ArtDetail[ /artifacts/:id ]
  Settings[ /settings ]

  Home --> Courses
  Home --> Assignments
  Home --> Notes
  Home --> Upcoming
  Home --> Calendar
  Home --> Create
  Home --> Search
  Home --> Artifacts
  Home --> Settings

  Courses --> CourseNew
  Courses --> CourseDetail
  CourseDetail --> CourseEdit
  CourseDetail --> AsgNew
  CourseDetail --> NoteNew
  CourseDetail --> AsgDetail
  CourseDetail --> NoteEdit

  Assignments --> AsgNew
  Assignments --> AsgDetail
  AsgDetail --> AsgEdit

  Notes --> NoteNew
  Notes --> NoteEdit
  NoteEdit --> Create

  Upcoming --> AsgDetail
  Calendar --> AsgDetail

  Search --> AsgDetail
  Search --> NoteEdit
  Search --> CourseDetail

  Create --> ArtDetail
  Artifacts --> ArtDetail

  Settings --> Settings
```

---

## 2. Navigation hierarchy

Cogstone uses a persistent **left sidebar** on desktop, a **top bar**
that is constant on all viewports, and a **bottom tab bar** that
appears only on small screens (≤ 640 px). The sidebar collapses to
icons under 1024 px and hides entirely under 768 px (where the bottom
tabs take over).

### 2.1 Desktop (≥ 1024 px): expanded sidebar

```
+--------------------------------------------------------------------+
|  Cogstone    [search box ⌕ ...........]       user ▾  ⌘K          |
+-------+------------------------------------------------------------+
|       |                                                            |
|  H    |                                                            |
|  C    |                primary content                             |
|  A    |                (route-driven)                              |
|  N    |                                                            |
|  *    |                                                            |
|  U    |                                                            |
|  K    |                                                            |
|       |                                                            |
|  S    |                                                            |
|  ≡    |                                                            |
+-------+------------------------------------------------------------+
```

Legend: H = Home, C = Courses, A = Assignments, N = Notes, * = Create,
U = Upcoming, K = Calendar, S = Settings, ≡ = collapse toggle.

### 2.2 Desktop (768–1023 px): collapsed sidebar (icon-only, 56 px)

```
+--------------------------------------------------------------------+
|  Cogstone    [search box ⌕ ...........]       user ▾  ⌘K          |
+---+----------------------------------------------------------------+
| H |                                                                |
| C |                                                                |
| A |              primary content                                   |
| N |                                                                |
| * |                                                                |
| U |                                                                |
| K |                                                                |
| S |                                                                |
| > |                                                                |
+---+----------------------------------------------------------------+
```

Hovering an icon shows a label tooltip after 400 ms (no flicker).
The collapse toggle (`>` / `<`) is always last.

### 2.3 Mobile (≤ 640 px): top bar + bottom tab bar

```
+------------------------------+
|  Cogstone      ⌕     user ▾  |
+------------------------------+
|                              |
|        primary content       |
|                              |
+------------------------------+
|  Home  Courses  +  Notes  …  |
+------------------------------+
```

Bottom tabs: Home, Courses, Create (centered, raised, accent), Notes,
More (drawer). More opens a sheet with Assignments, Upcoming,
Calendar, Search, Settings.

### 2.4 Top bar (always visible, all viewports)

```
+--------------------------------------------------------------------+
| Cogstone    [search…]  user ▾   ⌘K                                |
+--------------------------------------------------------------------+
```

- Left: product wordmark. Clicking it goes to `/`.
- Center (desktop): search input. Slash key focuses it. Placeholder:
  "Search notes, assignments, courses".
- Right: command-palette button (`⌘K` / `Ctrl K`) and user menu
  (profile, settings, log out).

### 2.5 Sidebar ordering rationale

Order is the order a student will reach for things while under load
(just opened the app, just remembered a deadline, just sat down to
study):

1. **Home** — the one-tap answer to "what is next".
2. **Courses** — the entry point to *the thing* a course has.
3. **Assignments** — flatter view, useful for triage.
4. **Notes** — second-most-edited entity after assignments.
5. **Create** — the headliner; placed at the visual center of the
   sidebar by being accent-colored and slightly larger.
6. **Upcoming** — list view, complements the calendar.
7. **Calendar** — month view.
8. **Settings** — last; reaches its destination rarely.

---

## 3. First-run experience, empty states, loading, errors

### 3.1 First-run experience

The first time a new user lands on `/` after signup, they see the
home dashboard in its "fresh" empty state. The flow:

1. Sign-up completes at `/signup`. User is redirected to `/`.
2. Home shows a single, centered **Onboarding Card** that covers the
   main column. Card content:
   - Heading: "Set up your first course".
   - Body: "Courses hold your assignments and notes. You can have
     as many as you need, and you can rename or delete any of
     them."
   - Primary action: "Create your first course" (opens `/courses/new`).
   - Secondary action: "Skip for now" (dismisses the card; it
     reappears next session if there are still zero courses).
3. After the first course is saved, the card swaps to a smaller
   "Add an assignment" hint, then a "Write a note" hint, then
   disappears permanently.
4. The sidebar's "Create" button has a 1-px accent border for the
   first three sessions to hint at it.

### 3.2 Empty states

Every list page has a documented empty state. Tone: never guilt, never
excitement, always "here is what this view is for, here is how to
use it".

| Surface | Heading | Body | Action |
| --- | --- | --- | --- |
| Home (no courses) | "Set up your first course" | "Courses are where your assignments and notes live." | "Create a course" |
| Home (no work today) | "Nothing due today" | "Your week is clear. You can plan ahead or take a break." | "View next 7 days" |
| Courses | "No courses yet" | "Add the first one to get started. You can edit the details later." | "Create a course" |
| Assignments | "No assignments here" | "When you add one, it shows up here and on your calendar." | "Add an assignment" |
| Notes | "No notes yet" | "Notes save as you type. Attach one file to a note if you need to." | "Write a note" |
| Upcoming | "Nothing due this week" | "The next 7 days are clear." | "Add an assignment" |
| Calendar (no badges) | "Your calendar is clear" | "Days with deadlines show a small dot. Nothing is overdue." | "Add an assignment" |
| Artifacts | "No artifacts yet" | "Use Create to make a file from a note or from a request." | "Open Create" |
| Search (no query) | "Search across your work" | "Type a word from a note, an assignment title, or a course name." | (none) |
| Search (no results) | "No matches for '<q>'" | "Try a shorter word, or check spelling." | "Clear search" |

### 3.3 Loading states

Loading is always **skeletons, never spinners**, except inside a
button that triggered an action (then a 16 px spinner replaces the
icon). Skeletons match the final layout exactly; they use a 1.5 s
pulse with the ink-2 background tint.

| Surface | Skeleton count | Notes |
| --- | --- | --- |
| Home | 1 upcoming card + 3 list rows + 2 note cards | Mirrors the populated layout. |
| Course list | 6 card skeletons | 3-column grid on desktop. |
| Assignment list | 8 row skeletons | Includes a checkbox + date column. |
| Note editor | title field + 12 line blocks | The editor area loads even if the body is still streaming. |
| Upcoming | 5 day groups | Each group has 1–3 row skeletons. |
| Calendar | the full grid | Static; no per-cell skeleton. |
| Search results | 6 row skeletons | Pre-rendered before the query lands. |
| Artifacts | 4 card skeletons | Date + format chip + title. |

Action-triggered loads (form submit, save, generate) use a button
spinner and disable the button. The page does not skeleton.

### 3.4 Error states

Every error has a recovery action visible on screen. No
"oops"-style copy. Errors are announced via a live region (see §9).

| Failure | Headline | Body | Recovery action |
| --- | --- | --- | --- |
| Network down | "You are offline" | "Changes are saved locally and will sync when you reconnect." | "Retry" (disabled until online) |
| Save failed (autosave) | "Could not save your changes" | "Your last saved version is still here. We will keep trying." | "Retry now" |
| 404 on a route | "This page was moved or deleted" | "Try the home page, or search for what you need." | "Go to home" |
| 403 (cross-tenant attempt) | "This is not your item" | "You can only open your own courses, notes, and assignments." | "Go to home" |
| 500 (server error) | "Something went wrong on our side" | "We logged the error. You can retry, or come back in a minute." | "Retry" |
| AI disabled / provider down | "AI is unavailable" | "You can still use everything else. Try again later or change provider in Settings." | "Open settings" |
| File too large | "That file is over 10 MB" | "Compress it or pick a smaller file. We accept PDF, PNG, JPEG, TXT, and Markdown." | "Choose another" |
| Quota exceeded (AI) | "You have used today's AI allowance" | "Limits reset at midnight in your timezone. You can change the cap in Settings." | "Open settings" |
| Import failed | "We could not import that file" | "The file is not a Cogstone JSON export or the CSV columns do not match. See the schema." | "See schema" |

---

## 4. Primary screen specs

Each spec follows the same shape: purpose, primary actions, content
blocks, keyboard shortcuts, and explicit empty/loading/error states.
The wireframes in §8 mirror these specs visually.

### 4.1 Home (`/`)

- **Purpose.** The one-screen answer to "what should I think about
  right now?". One screen, no scroll on a 13" laptop.
- **Primary actions.**
  - "Create…" → opens `/create` modal.
  - "Add assignment" → opens `/assignments/new` with the course
    picker pre-filled if the user clicked a course's "Add here" link.
  - "View all upcoming" → `/upcoming`.
  - "View calendar" → `/calendar`.
- **Content blocks (top to bottom).**
  1. Greeting block: "Good morning, {first name}." + today's date in
     user's timezone + a one-line "You have N tasks due this week".
  2. Today list: assignments due today, grouped by course, sorted
     by time. Max 6 items; "+N more" link to `/upcoming`.
  3. Next 7 days: collapsed by default, expandable inline. Same data
     shape as Today, but grouped by day.
  4. Recent notes: 3 most-recently-edited notes as cards. Click
     opens the note editor.
  5. Create card: a single accent-tinted card with a one-line input
     and a "Create" submit. Submit opens `/create` with the
     one-line pre-filled.
- **Keyboard shortcuts.**
  - `C` → focus Create input.
  - `J` / `K` → next / previous item in Today list.
  - `Enter` on a selected item → open it.
  - `/` → focus search.
  - `G H` → go to Home.
- **Empty state.** First-run onboarding card (§3.1).
- **Loading state.** 1 upcoming card skeleton + 3 row skeletons + 2
  note card skeletons.
- **Error state.** "We could not load your home" with "Retry".

### 4.2 Course detail (`/courses/[id]`)

- **Purpose.** One place to see everything tied to a course: its
  assignments, notes, and the course's own metadata.
- **Primary actions.**
  - "Add assignment" → `/assignments/new?courseId={id}`.
  - "Add note" → `/notes/new?courseId={id}`.
  - "Edit course" → `/courses/[id]/edit`.
  - "Delete course" → confirmation dialog (typed name match
    required if the course has children).
- **Content blocks.**
  1. Course header: color dot, name, code, term, instructor (if
     set), and a "Last opened" line.
  2. Tabs: **Assignments** (default) / **Notes** / **About**.
  3. Assignments tab: list of assignments for this course, sorted
     by due date ascending. Each row: checkbox, title, due date,
     priority chip, status chip.
  4. Notes tab: card grid of notes attached to this course.
  5. About tab: course description, color, custom fields.
- **Keyboard shortcuts.**
  - `C` → "Add assignment" then "Add note" (press twice).
  - `N` → new note.
  - `A` → new assignment.
  - `E` → edit course.
  - `J` / `K` → move within the active tab.
- **Empty state.** Tabs each have their own empty state from §3.2.
- **Loading state.** Course header text + 6 list-row skeletons.
- **Error state.** "We could not load this course" with "Retry".

### 4.3 Assignment detail (`/assignments/[id]`)

- **Purpose.** The student's workspace for a single deadline: write
  the deliverable, check off subtasks, and generate the file to
  hand in.
- **Primary actions.**
  - "Edit" → `/assignments/[id]/edit`.
  - "Mark done" / "Reopen" (toggle).
  - "Add subtask" → inline input below the checklist.
  - "Summarize" → AI summarization (only if AI enabled).
  - "Break it down" → AI subtask generation (only if AI enabled).
  - "Create file from this assignment" → opens `/create` with the
    assignment pre-linked.
  - "Delete" → confirmation dialog.
- **Content blocks.**
  1. Header: title, course badge, due date (relative: "Friday at
     11:59 PM in your timezone"), priority chip, status chip.
  2. Description: rendered Markdown.
  3. Checklist: items with checkboxes; each item is editable
     inline. Drag handle on hover.
  4. Linked notes: a list of notes attached to this assignment;
     each opens in the note editor.
  5. Generated artifacts: a list of artifacts produced for this
     assignment; each opens in `/artifacts/[id]`.
- **Keyboard shortcuts.**
  - `E` → edit.
  - `D` → toggle done.
  - `N` → new linked note.
  - `J` / `K` → move through checklist.
  - `Enter` on a checklist item → edit it.
  - `Backspace` on an empty checklist item → delete it.
- **Empty state.** The checklist block hides entirely if empty;
  "Add subtask" placeholder remains.
- **Loading state.** Header + 3 paragraph blocks + 3 checklist
  rows.
- **Error state.** "We could not load this assignment" with
  "Retry".

### 4.4 Note editor (`/notes/[id]`)

- **Purpose.** Write Markdown notes that autosave on every idle
  pause, with one optional file attached.
- **Primary actions.**
  - "Save" (force-save; also triggered by `⌘/Ctrl+S`).
  - "Attach file" → file picker.
  - "Open in Create" → opens `/create` with the note pre-linked.
  - "Summarize" → AI (if enabled).
  - "Delete" → confirmation dialog.
- **Content blocks.**
  1. Title field (single line, large).
  2. Course selector (chip-style, optional).
  3. Linked assignment selector (chip-style, optional).
  4. Markdown body editor: split-pane optional; default is
     single-pane with rendered preview on toggle.
  5. Attachment bar: shows attached file name + size + "Remove" +
     "Download".
  6. Autosave indicator (see §6.3).
  7. Footer metadata: created, last edited, character count.
- **Keyboard shortcuts.**
  - `⌘/Ctrl+S` → force save.
  - `⌘/Ctrl+B` → bold selection.
  - `⌘/Ctrl+I` → italic.
  - `⌘/Ctrl+K` → insert link.
  - `⌘/Ctrl+Enter` → toggle preview.
  - `Esc` → close preview overlay (full-screen preview mode).
  - `/` → focus search (not the editor).
  - `Tab` in a checklist line → indent; `Shift+Tab` → outdent.
- **Empty state.** The body shows a hint: "Start writing. Press
  `⌘+Enter` to preview, `⌘+S` to save." The title shows
  "Untitled note" until first edit.
- **Loading state.** Title + 12 line-block skeletons in the editor.
- **Error state.** If the most recent save failed, the editor stays
  editable, the indicator flips to "Save failed — retry", and a
  small toast appears in the live region.

### 4.5 Upcoming (`/upcoming`)

- **Purpose.** Today and the next 7 days, grouped by day, sorted by
  time. The complement to the calendar.
- **Primary actions.**
  - "Add assignment" → `/assignments/new`.
  - "Jump to date" → date picker (jump target stays within range).
  - "View calendar" → `/calendar`.
- **Content blocks.**
  1. Header: range ("Today + next 7 days · {from} → {to}"), in the
     user's timezone.
  2. Day groups: each group has a sticky day header (e.g., "Friday
     Oct 23"), a list of assignments due that day, and an empty
     line if no work is due.
  3. Footer link: "View past assignments" → `/assignments?from=-30d`.
- **Keyboard shortcuts.**
  - `J` / `K` → next / previous assignment.
  - `Enter` → open selected assignment.
  - `N` → new assignment.
  - `G U` → go to Upcoming.
- **Empty state.** All-day groups show a thin "Nothing due" line.
  If the whole week is empty: "Nothing due this week" with
  "Add an assignment" action.
- **Loading state.** 5 day-group skeletons.
- **Error state.** "We could not load your upcoming list" with
  "Retry".

### 4.6 Calendar (`/calendar`)

- **Purpose.** Month grid with a small dot per day that has
  deadlines. Click a day to see the list.
- **Primary actions.**
  - "Today" → jump to current month.
  - "‹" / "›" → previous / next month.
  - "Add assignment on this day" (after day click) → opens
    `/assignments/new?due=YYYY-MM-DD`.
- **Content blocks.**
  1. Header: month name + year + "Today" button.
  2. Grid: 7 columns, 5–6 rows. Each cell shows the day number and
     a dot count (1, 2, 3+) if any work is due. The today cell is
     outlined. The selected cell is filled with the accent tint.
  3. Side panel (desktop) / bottom sheet (mobile): list of
     assignments for the selected day.
- **Keyboard shortcuts.**
  - `←` / `→` → previous / next day.
  - `↑` / `↓` → previous / next week.
  - `Page Up` / `Page Down` → previous / next month.
  - `T` → today.
  - `Enter` → open the focused day's first assignment.
  - `N` → new assignment on the focused day.
- **Empty state.** No dots in the grid is itself the empty state;
  body copy above the grid: "Your calendar is clear".
- **Loading state.** Full grid skeleton.
- **Error state.** "We could not load your calendar" with "Retry".

### 4.7 Create modal (`/create`)

This is a **page, not a modal**, even though it is colloquially
called the Create modal. It is rendered as a full-screen overlay
when opened from a button, and as a full page when navigated to
directly. The Create agent and the artifact generators are
specified in `13_ARTIFACT_GENERATION.md` and
`14_PLUGIN_AND_CAPABILITY_SYSTEM.md`.

- **Purpose.** Turn a plain-language request into a real
  downloadable file.
- **Primary actions.**
  - "Create" → submits the request; switches the page to a
    progress state.
  - "Cancel" → closes the overlay; returns to the previous page.
  - "Download" (after success) → triggers the artifact download.
  - "Open artifact" → goes to `/artifacts/[id]`.
- **Content blocks (input phase).**
  1. Source picker: "Use a note", "Use an assignment", "Start from
     a request". Selecting one reveals its panel.
  2. Request input: a large textarea, placeholder: "Describe the
     file you want. For example: 'Make a DOCX report outline from
     the linked note, three sections, 200 words each.'"
  3. Format picker: chip group of P0 formats. Default: the most
     recently used format.
  4. Options: a small "Advanced" disclosure for format-specific
     options (e.g., page size for PDF, slide count for PPTX).
  5. Footer: "Create" button + quota indicator ("2 of 20 Create
     requests used today").
- **Content blocks (progress phase).**
  1. Status line: "Planning your file…" → "Building your file…"
     → "Validating your file…".
  2. Cancel button.
- **Content blocks (result phase).**
  1. Preview metadata: format, size, page count if applicable.
  2. For previewable formats (PDF, MD, HTML, JSON, CSV, Mermaid
     SVG): inline preview iframe (sandboxed).
  3. "Download", "Open artifact", "Create another" buttons.
- **Keyboard shortcuts.**
  - `⌘/Ctrl+Enter` → submit.
  - `Esc` → cancel (or close on result phase).
  - `Tab` cycles between Source → Request → Format.
  - `D` → download (result phase only).
- **Empty state.** The request input is never empty on submit; the
  form blocks submit and shows "Type a request to create a file".
- **Loading state.** Skeletons during the page transition; the
  progress phase replaces the form.
- **Error state.** Three flavors:
  - "We could not plan this request" → "Try rephrasing, or pick a
    format manually".
  - "The generator failed validation" → "We will not save a broken
    file. Try again or change the format".
  - "AI is unavailable" → "You can still build the file from a
    template; pick a format and re-submit".

### 4.8 Artifact detail (`/artifacts/[id]`)

- **Purpose.** The canonical view of a generated file: preview,
  metadata, source, re-generate, download.
- **Primary actions.**
  - "Download" → `/api/artifacts/[id]/download`.
  - "Regenerate" → opens `/create` pre-filled with the same
    request and source.
  - "Copy request" → clipboard.
  - "Delete" → confirmation dialog.
- **Content blocks.**
  1. Header: format chip, file size, created date, source link (to
     note or assignment).
  2. Preview: same as Create result phase.
  3. Metadata: model used (if AI), generation duration, byte
     count, checksum.
- **Keyboard shortcuts.**
  - `D` → download.
  - `R` → regenerate.
  - `Delete` (with confirm) → delete.
  - `Esc` → back.
- **Empty state.** None; an artifact always exists when this page
  loads.
- **Loading state.** Header + preview skeleton.
- **Error state.** "This artifact could not be loaded" with
  "Retry"; "The file is missing from storage" with a "Regenerate"
  call to action.

### 4.9 Settings (`/settings`)

- **Purpose.** Profile, password, AI, import, export, delete. Each
  topic is a sub-route.
- **Primary actions (root).**
  - Sidebar of sub-pages: Profile, Password, AI, Import, Export,
    Delete account.
- **Profile (`/settings/profile`).**
  - Fields: name, email (read-only), timezone (IANA picker),
    locale.
  - Actions: "Save" (sticky at bottom on scroll).
  - Errors: "We could not save your profile".
- **Password (`/settings/password`).**
  - Fields: current password, new password, confirm.
  - Action: "Change password" → success toast.
  - Error: "Your current password is wrong".
- **AI (`/settings/ai`).**
  - Toggle: "Allow AI in this workspace" (off by default).
  - Provider picker: Noop, Local echo, OpenAI-compatible (with API
    key field).
  - Per-agent toggles: Summarizer, Breakdown, Creator.
  - Quota read-out: "Today: 0/2 Create, 0/5 Summarize, 0/3 Break
    down".
- **Import (`/settings/import`).**
  - File picker; accepts Cogstone JSON or assignments CSV.
  - Validation preflight shows row counts and detected schema.
  - "Import" action runs the job; UI polls until done.
- **Export (`/settings/export`).** See §4.10.
- **Delete (`/settings/delete`).** See §4.11.

### 4.10 Export (`/settings/export`)

- **Purpose.** Generate a downloadable archive of all the user's
  data.
- **Primary actions.**
  - "Start export" → begins a job; UI polls `/api/export/[id]`.
  - "Download" → triggers the file download when ready.
- **Content blocks.**
  1. Scope selector: "Everything" (default) or "Assignments only
     (CSV)".
  2. Preview list: counts per entity (e.g., "4 courses, 27
     assignments, 38 notes, 6 attachments, 2 artifacts").
  3. "Start export" button.
  4. Result block: file name, size, "Download" button, expires-on
     note (7 days).
- **Keyboard shortcuts.**
  - `S` → start export.
  - `D` → download.
- **Empty state.** The preview list always shows zeros gracefully.
- **Loading state.** Skeleton counts while the preview loads; a
  status line ("Building your archive…") while the job runs.
- **Error state.** "We could not build the archive" with "Retry".

### 4.11 Delete account (`/settings/delete`)

- **Purpose.** Permanent deletion of the user and all their data.
  This is a destructive action that requires a typed
  confirmation.
- **Primary actions.**
  - "Delete my account" (disabled until the user types "delete" in
     a confirmation field).
  - "Cancel" → back to Settings.
- **Content blocks.**
  1. Plain-language summary: "This permanently deletes your
     account, your courses, your assignments, your notes, and any
     attached files. This cannot be undone."
  2. What we delete (bulleted list of entity types).
  3. Recommendation: "Export your data first" with a "Go to
     export" link.
  4. Confirmation input: "Type `delete` to confirm".
  5. Final "Delete my account" button.
- **Keyboard shortcuts.**
  - `Esc` → cancel.
  - `Enter` while the confirmation is filled → submit.
- **Empty state.** None.
- **Loading state.** Full-page spinner with the text "Deleting
  your account…".
- **Error state.** "We could not delete your account" with
  "Retry". On success: redirect to a goodbye page that says
  "Your account is deleted. You can close this tab."

---

## 5. Step-by-step flows (text wireframes)

Each flow is a sequence of numbered steps. The shape is: where the
user is, what they see, what they do, what changes. ASCII boxes
sketch the dominant view at the most consequential step.

### 5.1 Sign-up

1. User lands on `/`.
2. CTA: "Create your account" → `/signup`.
3. Form: email, password (with strength meter), confirm password.
   Inline validation as the user types. Submit is disabled until
   the form is valid.
4. Submit posts to `/api/auth/signup`. On success, server sets an
   HttpOnly session cookie and redirects to `/`.
5. Home shows the first-run onboarding card.

```
+----------------------------------+
|  Sign up                         |
|----------------------------------|
|  Email       [.................] |
|  Password    [.................] |
|              strength: good      |
|  Confirm     [.................] |
|                                  |
|           [ Create account ]     |
|                                  |
|  Already have one?  Log in       |
+----------------------------------+
```

### 5.2 Log-in

1. User on `/login`. Form: email, password. "Show password"
   toggle, "Forgot password" link.
2. Submit posts to `/api/auth/login`. On success, redirect to `?next`
   if safe; otherwise `/`.
3. On failure, the form re-renders with "Email or password is
   wrong" above the fields (not next to the field; we do not leak
   which one was wrong).

### 5.3 Password reset

1. User on `/reset`. Form: email. Submit posts to
   `/api/auth/reset`.
2. UI shows: "If that email is on file, we have sent a reset link.
   The link is good for 1 hour." Same message whether or not the
   email exists (no enumeration).
3. User clicks the email link, lands at `/reset/[token]`. Form:
   new password, confirm. Submit posts to `/api/auth/reset/[token]`.
4. On success, redirect to `/login` with a "Password updated" note.

### 5.4 Create a course

1. Sidebar → "Courses" → "Create a course" (button on `/courses`).
2. Form: name (required), code (optional), term (optional), color
   (default = first unused palette color), notes (optional).
3. Save → redirect to `/courses/[id]`.
4. Empty state for a fresh course shows a hint card: "Add your
   first assignment or write a note for this course."

### 5.5 Add an assignment

1. From the course page: "Add assignment". Or from sidebar →
   "Assignments" → "Add assignment".
2. Form: title (required), course (required, pre-filled from
   context if any), due date + time (required, with the user's
   timezone shown), priority (default `med`), status (default
   `todo`), description (Markdown), checklist (each line is a
   subtask).
3. Save → redirect to `/assignments/[id]`. The new assignment
   appears in the Upcoming view and on the Calendar.

### 5.6 Create or edit a note

1. From a course page: "Add note". Or from sidebar → "Notes" →
   "New note".
2. Editor at `/notes/[id]`. Title field focused on load. Typing
   starts the autosave timer.
3. After 800 ms of idle, a `PATCH /api/notes/[id]` runs. The
   indicator flips to "Saving…", then "Saved {time}".
4. Linking: click the course chip → picker; click the assignment
   chip → picker. Either is optional. The link persists across
   saves.
5. To attach a file: see §5.7.

### 5.7 Attach a file to a note

1. In the note editor, click "Attach file".
2. File picker opens. Accept: PDF, PNG, JPEG, TXT, MD. Max 10 MB.
3. On pick, client computes SHA-256 and preflights size and type.
4. If valid, client requests a presigned URL from
   `POST /api/notes/[id]/attachment` and uploads directly.
5. On success, the attachment bar shows the file name and size.
   Clicking the file name opens a preview (PDF/image) or forces
   download (TXT, MD).
6. "Remove" detaches the file from the note (does not delete the
   blob until the user deletes the note).

```
+----------------------------------------------+
|  Untitled note              [Saved 2s ago]   |
|  [ Course ▾ ]  [ Assignment ▾ ]              |
|----------------------------------------------|
|  # Heading                                   |
|                                              |
|  Body text body text body text...            |
|                                              |
|----------------------------------------------|
|  [ Attach file ]   paper.pdf · 412 KB   ✕   |
+----------------------------------------------+
```

### 5.8 Find an upcoming deadline

1. Home or Upcoming: the user sees the next 7 days grouped by day.
2. Press `J` / `K` to move through items, or click any item.
3. Press `Enter` to open the focused assignment in
   `/assignments/[id]`.
4. From Calendar: arrow keys to move day, `Enter` to open the
   first assignment on that day.

### 5.9 Run a Create request

1. From the home "Create" card or sidebar "Create" button, the
   user opens `/create`.
2. They pick a source: a note (search + select), an assignment
   (search + select), or "Start from a request" (default).
3. They type a request, pick a format, and press `⌘+Enter` (or
   click "Create").
4. The page switches to the progress phase. The server routes the
   request: it asks the Creator agent to plan (if AI is enabled)
   and dispatches to a generator. The status line updates.
5. On success, the result phase renders. The user previews, then
   "Download" or "Open artifact".
6. On failure, the error state shows. The user can rephrase,
   change the format, or disable AI for this run.

```
+----------------------------------------------+
|  Create a file                          ✕   |
|----------------------------------------------|
|  Source: ● Note  ○ Assignment  ○ Request     |
|  Note:    [ CS 101 — week 3 notes        ▾]  |
|                                              |
|  Request:                                    |
|  [ Make a DOCX report outline from this     ] |
|  [ note, three sections, 200 words each.    ] |
|                                              |
|  Format:   [DOCX] [PDF] [PPTX] [MD] ...      |
|                                              |
|           [ Cancel ]   [ Create ⌘↵ ]         |
+----------------------------------------------+
```

### 5.10 Preview an artifact

1. From `/artifacts/[id]`, previewable formats show inline.
2. PDF uses an `<iframe>` with `sandbox="allow-same-origin"`.
3. Markdown, HTML, JSON, CSV render in a scrollable `<pre>`.
4. Mermaid SVG renders as `<img src="data:image/svg+xml;...">`.
5. DOCX, PPTX, XLSX, `.ipynb`, code files: no inline preview;
   the page shows "Preview not available — download to view" with
   a "Download" button.

### 5.11 Download an artifact

1. Click "Download" on the artifact page or the Create result
   page.
2. Browser hits `/api/artifacts/[id]/download`, which returns
   the blob with `Content-Disposition: attachment; filename=...`.
3. Filename pattern: `cogstone-{artifactTitleSlug}-{YYYYMMDD}.{ext}`.
4. The artifact's `downloadCount` increments; the row appears in
   the user's audit log.

### 5.12 Export account

1. `/settings/export`. Pick "Everything" or "Assignments only".
2. "Start export" → server creates an `ExportJob` and runs it in
   the background. UI polls every 2 s.
3. On completion, the result block shows size and "Download".
4. Download triggers a signed URL valid for 7 days.
5. Audit log records the export event.

### 5.13 Delete account

1. `/settings/delete`. Read the summary. Type `delete` in the
   confirmation field.
2. "Delete my account" becomes enabled. Click it.
3. Confirm dialog (modal): "Are you sure? This cannot be undone."
   with "Delete" and "Cancel".
4. On confirm, server deletes the user and all their data. The
   session is invalidated. The user is redirected to
   `/goodbye`.
5. Audit log records the deletion event (with the user id, which
   is now anonymized).

---

## 6. Interaction details

### 6.1 Keyboard map (global)

The product is fully usable from a keyboard. The following shortcuts
are global, unless overridden by an input field's native behavior
(e.g., typing `J` in a textarea does not move the cursor).

| Shortcut | Action | Context |
| --- | --- | --- |
| `⌘/Ctrl+K` | Open command palette | Global |
| `/` | Focus search | Global (not in inputs) |
| `Esc` | Close overlay / cancel | Global |
| `⌘/Ctrl+S` | Force-save the current editor | Note editor |
| `⌘/Ctrl+Enter` | Submit the Create form / toggle preview | Create / editor |
| `C` | Focus Create | Home, sidebar |
| `N` | New note (or new assignment in course context) | Course, Home, Upcoming |
| `A` | New assignment | Course, Home, Upcoming, Calendar |
| `J` / `K` | Next / previous item in a list | List views |
| `Enter` | Open focused item | Lists |
| `E` | Edit current entity | Course, Assignment, Note |
| `D` | Download artifact (result) | Artifact detail, Create result |
| `G H` | Go to Home | Global |
| `G C` | Go to Courses | Global |
| `G A` | Go to Assignments | Global |
| `G N` | Go to Notes | Global |
| `G U` | Go to Upcoming | Global |
| `G K` | Go to Calendar | Global |
| `G S` | Go to Settings | Global |
| `?` | Open shortcut help | Global |
| `Tab` / `Shift+Tab` | Next / previous focusable element | Global |
| Arrow keys | Day navigation in Calendar | Calendar |

### 6.2 Responsive breakpoints

| Breakpoint | Width | Behavior |
| --- | --- | --- |
| `xs` | 0–639 px | Mobile. Bottom tab bar; sidebar hidden. |
| `sm` | 640–767 px | Tablet portrait. Bottom tab bar; sidebar hidden. |
| `md` | 768–1023 px | Tablet landscape / small laptop. Sidebar collapsed to icons. |
| `lg` | 1024–1439 px | Standard laptop. Sidebar expanded. |
| `xl` | 1440 px+ | Wide. Sidebar expanded; extra column on home for "Today + Recent". |

Touch targets are at minimum 44 × 44 px on every breakpoint. The
editor toolbar is always rendered as a tappable row on `xs` and as
a side rail on `md+`.

### 6.3 Autosave indicator

The note editor shows one of the following states in the top-right
of the editor chrome:

| State | Label | Color |
| --- | --- | --- |
| Idle, no edits | "Saved {relative time}" | ink-3 |
| Idle, saved | "Saved {relative time}" | ink-3 |
| Edit in progress | "Unsaved changes" | ink-2 |
| Saving | "Saving…" | accent |
| Save failed | "Save failed — retry" | danger |
| Offline, queued | "Offline — saved locally" | warn |
| Sync restored | "Synced" (2 s, then back to "Saved…") | success |

Relative time format: "just now", "2s ago", "12s ago", "1m ago",
then "at HH:MM". The indicator is announced via an `aria-live`
region (§9) only on state change, not on every tick.

### 6.4 Confirmation dialogs

Destructive actions require a typed confirmation. The typed string
is a short, memorable word that matches the entity.

| Action | Required typed string | Secondary guard |
| --- | --- | --- |
| Delete a course with children | The course's name (case-insensitive) | Yes |
| Delete a note with attachment | `delete note` | Yes |
| Delete an assignment | `delete` | Yes |
| Delete an artifact | `delete artifact` | Yes |
| Reset password | (no typed guard) | Email-only |
| Delete account | `delete` | Yes |
| Sign out everywhere | (no typed guard) | List of devices |

Non-destructive destructive-sounding actions (e.g., "Mark done",
"Reopen") do not require a guard.

### 6.5 Focus rings

Every focusable element shows a 2 px focus ring using the
`--ring-color` token (see §7.4). The ring is offset by 2 px and
has a 4 px corner radius matching the element's corner radius.
The ring is never removed by CSS — only by a `:focus-visible`
reset for mouse users on form fields where the focus state is
redundant with the value.

### 6.6 Motion

- **Duration:** 150 ms (small) / 200 ms (medium) / 250 ms (large).
  Nothing longer for in-page transitions.
- **Easing:** `cubic-bezier(0.16, 1, 0.3, 1)` (ease-out).
- **Reduced motion:** respected via the
  `prefers-reduced-motion: reduce` media query. When the user has
  reduced motion enabled, transitions are 0 ms; the live-region
  announcements (§9) carry the state change.
- **What animates:** sidebar collapse, modal in/out, button press
  (subtle 1 px lift), list-item insertion (fade + 4 px slide).
- **What does not animate:** route changes (instant), text input
  (no caret blink override), focus rings (instant).

---

## 7. Lightweight design system

The system is small on purpose. We are shipping in six days, and
the PRD's voice demands restraint. Tokens live in
`tailwind.config.ts` and a small `tokens.css`.

### 7.1 Type scale

| Token | Size (px) | Line height | Weight | Use |
| --- | --- | --- | --- | --- |
| `text-xs` | 12 | 16 | 400 | Metadata, chips |
| `text-sm` | 14 | 20 | 400 | Body small, table cells |
| `text-base` | 16 | 24 | 400 | Body |
| `text-md` | 18 | 28 | 500 | Lead paragraph |
| `text-lg` | 20 | 28 | 600 | Section header |
| `text-xl` | 24 | 32 | 600 | Card title |
| `text-2xl` | 30 | 36 | 600 | Page title |
| `text-3xl` | 36 | 44 | 700 | Hero (signup, goodbye) |

The body font is the system stack (`-apple-system, "Segoe UI",
Roboto, ...`). The monospace font is `ui-monospace, "SF Mono",
Menlo`. We do not ship a custom font in v1.

### 7.2 Spacing scale

Multiples of 4. Tailwind's `1..12` map directly: `1` = 4, `2` = 8,
`3` = 12, `4` = 16, `6` = 24, `8` = 32, `12` = 48.

| Token | Value (px) | Use |
| --- | --- | --- |
| `space-1` | 4 | Inside chips, between icon and label |
| `space-2` | 8 | Tight padding (chips, buttons) |
| `space-3` | 12 | Default padding (cards, inputs) |
| `space-4` | 16 | Section gap |
| `space-6` | 24 | Page horizontal margin |
| `space-8` | 32 | Major section break |
| `space-12` | 48 | Top of page, hero spacing |

### 7.3 Color tokens

Each color has a light/dark pair. Light is the default; dark
auto-applies via `prefers-color-scheme: dark` and an explicit
toggle in Settings. All pairs meet WCAG 2.1 AA contrast against
their paired `paper` token (4.5:1 for body, 3:1 for large text
and non-text UI).

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `ink-1` | `#0F172A` | `#E2E8F0` | Primary text |
| `ink-2` | `#334155` | `#CBD5E1` | Secondary text |
| `ink-3` | `#64748B` | `#94A3B8` | Tertiary text, metadata |
| `paper` | `#FAFAF7` | `#0B0F19` | App background |
| `surface-1` | `#FFFFFF` | `#111827` | Card background |
| `surface-2` | `#F1F5F9` | `#1F2937` | Hover, secondary surface |
| `border` | `#E2E8F0` | `#1F2937` | Hairlines |
| `accent` | `#4F46E5` | `#A5B4FC` | Primary action, focus |
| `accent-ink` | `#FFFFFF` | `#0B0F19` | Text on accent |
| `warn` | `#B45309` | `#FBBF24` | Offline, quota near cap |
| `warn-ink` | `#FFFFFF` | `#0B0F19` | Text on warn |
| `danger` | `#B91C1C` | `#FCA5A5` | Destructive, error |
| `danger-ink` | `#FFFFFF` | `#0B0F19` | Text on danger |
| `success` | `#15803D` | `#86EFAC` | Saved, synced |
| `success-ink` | `#FFFFFF` | `#0B0F19` | Text on success |
| `ring-color` | `#4F46E5` | `#A5B4FC` | Focus ring (2 px) |

Course color palette (for the course color dot): `#4F46E5` (indigo),
`#0EA5E9` (sky), `#10B981` (emerald), `#F59E0B` (amber),
`#EF4444` (red), `#EC4899` (pink), `#8B5CF6` (violet), `#14B8A6`
(teal). All eight meet 3:1 contrast against `surface-1`.

### 7.4 Focus ring spec

- **Color:** `ring-color`.
- **Width:** 2 px.
- **Offset:** 2 px.
- **Corner radius:** matches the element's corner radius.
- **Visibility:** driven by `:focus-visible`. Mouse-driven focus
  on non-form elements does not show the ring.
- **Persistence:** never removed by `outline: none`; keyboard focus
  is never invisible.

### 7.5 Contrast targets

- **Body text:** ≥ 4.5:1 against its surface.
- **Large text** (≥ 18 px or ≥ 14 px bold): ≥ 3:1.
- **Non-text UI** (icons, borders, focus rings, chips): ≥ 3:1.
- **Course color dots:** ≥ 3:1 against `surface-1`.

axe-core runs in the Playwright suite; failures block the release.

### 7.6 Corner radius and elevation

- **Radius scale:** `r-1` = 4 (chips), `r-2` = 8 (buttons, inputs),
  `r-3` = 12 (cards), `r-4` = 16 (modals).
- **Elevation:** three levels: `e-0` (none), `e-1` (1 px border
  + 1 px y-shadow, used for cards on `paper`), `e-2` (modals,
  popovers, the sidebar).

### 7.7 Iconography

Icons are 16 px and 20 px, single-stroke, 1.5 px line weight.
Icon set: Lucide. Icons never carry meaning on their own;
they always pair with a label or `aria-label`.

---

## 8. Wireframes (ASCII per primary screen)

These wireframes are spec-grade ASCII. They are not Figma; they
are the source of truth the engineer will lay out from.

### 8.1 Home (desktop, populated)

```
+--------------------------------------------------------------------+
|  Cogstone    [search…]                              user ▾  ⌘K    |
+-------+------------------------------------------------------------+
|  H    | Good morning, Maya.                                         |
|  C    | Friday, Oct 23 · 3 tasks this week                          |
|  A    |                                                            |
|  N    | Today                                                      |
|  *    |  CS 101 Problem set 5           due 11:59 PM  [high]       |
|  U    |  HIST 220 Reading response      due 11:59 PM  [med]        |
|  K    |  PHIL 110 Discussion prep        due 5:00 PM   [low]        |
|       |                                                            |
|  S    | Next 7 days                                                |
|       |  Sat Oct 24    —                                             |
|       |  Sun Oct 25    MATH 200 Quiz 1 prep         due 9:00 PM    |
|       |  Mon Oct 26    CS 101 Lab report             due 5:00 PM   |
|       |                                                            |
|       | Recent notes                                               |
|       |  [ CS 101 — week 3 ]   [ HIST 220 — week 4 ]                |
|       |                                                            |
|       | ┌────────────────────────────────────────────────────────┐ |
|       | │ Create a file                                         │ |
|       | │ [ type a request or pick a note…                ⌘↵ ] │ |
|       | └────────────────────────────────────────────────────────┘ |
+-------+------------------------------------------------------------+
```

### 8.2 Course detail

```
+--------------------------------------------------------------------+
|  ← Courses                                                         |
|  ● CS 101   Introduction to Computer Science   Fall 2026           |
|  Last opened 2 hours ago.                                          |
|--------------------------------------------------------------------|
|  [ Assignments ]  [ Notes ]  [ About ]                            |
|                                                                    |
|  ☐ Problem set 5            Fri Oct 24 11:59 PM  [high] [todo]    |
|  ☐ Reading: chapter 3       Mon Oct 27 9:00 AM   [med]  [doing]   |
|  ☐ Lab report               Mon Oct 27 5:00 PM   [high] [todo]     |
|  ☑ Quiz 1                   Fri Oct 17 11:59 AM  [high] [done]     |
|                                                                    |
|  [ + Add assignment ]    [ + Add note ]                            |
+--------------------------------------------------------------------+
```

### 8.3 Assignment detail

```
+--------------------------------------------------------------------+
|  ← CS 101                                                           |
|  Problem set 5            [high] [todo]    [Edit]  [⋮]            |
|  Due Fri Oct 24, 11:59 PM (America/Los_Angeles)                    |
|--------------------------------------------------------------------|
|  Description                                                       |
|  Solve problems 1–7 from chapter 3. Show your work. Submit a      |
|  PDF or DOCX.                                                      |
|                                                                    |
|  Checklist                                                          |
|  ☐ Read chapter 3                                                  |
|  ☐ Work problems 1–3                                              |
|  ☐ Work problems 4–7                                              |
|  ☐ Write up solutions                                              |
|  [ + Add subtask ]                                                 |
|                                                                    |
|  Linked notes                                                      |
|  • CS 101 — week 3 notes         edited 2h ago                     |
|                                                                    |
|  Generated artifacts                                               |
|  • PS5 outline (DOCX)            created yesterday                  |
|                                                                    |
|  [ Create file from this assignment ]   [ Break it down ]         |
+--------------------------------------------------------------------+
```

### 8.4 Note editor

```
+--------------------------------------------------------------------+
|  ← Notes                                                           |
|  [ Untitled note                              ]  [Saved 2s ago]   |
|  [ Course ▾ ]   [ Assignment ▾ ]                                   |
|--------------------------------------------------------------------|
|  # Heading                                                         |
|                                                                    |
|  Body text body text body text body text body text                 |
|  body text body text body text.                                    |
|                                                                    |
|                                                                    |
|                                                                    |
|--------------------------------------------------------------------|
|  [ Attach file ]   (no file)                                       |
|  0 words · 0 characters · last edited —                            |
+--------------------------------------------------------------------+
```

### 8.5 Upcoming

```
+--------------------------------------------------------------------+
|  Today + next 7 days · Fri Oct 23 → Fri Oct 30                     |
|--------------------------------------------------------------------|
|  Friday, Oct 23                  3 items                            |
|   ☐ HIST 220 Reading response    11:59 PM  [med]                   |
|   ☐ CS 101 Problem set 5         11:59 PM  [high]                  |
|   ☐ PHIL 110 Discussion prep      5:00 PM  [low]                   |
|                                                                    |
|  Saturday, Oct 24               0 items                            |
|   Nothing due.                                                     |
|                                                                    |
|  Sunday, Oct 25                 1 item                              |
|   ☐ MATH 200 Quiz 1 prep         9:00 PM  [high]                   |
|                                                                    |
|  Monday, Oct 26                 2 items                             |
|   ☐ CS 101 Lab report            5:00 PM  [high]                   |
|   ☐ HIST 220 Discussion post     9:00 PM  [med]                    |
|                                                                    |
|  [ View past assignments ]                                         |
+--------------------------------------------------------------------+
```

### 8.6 Calendar

```
+--------------------------------------------------------------------+
|  October 2026                              [ Today ]    [<] [>]   |
|--------------------------------------------+-----------------------|
|  Sun  Mon  Tue  Wed  Thu  Fri  Sat          |  Friday, Oct 23      |
|--------------------------------------------+-----------------------|
|                                            |  ☐ HIST 220 Reading   |
|             1   2   3   4                  |  ☐ CS 101 PS 5        |
|  5   6   7   8   9  10  11                 |  ☐ PHIL 110 prep      |
| 12  13  14  15  16  17  18                 |                       |
| 19  20  21  22  23• 24  25                 |  [ Add assignment ]   |
| 26• 27• 28  29  30  31                     |                       |
|                                            |                       |
+--------------------------------------------+-----------------------+
```

### 8.7 Create modal — result phase

```
+----------------------------------------------+
|  Create a file                          ✕   |
|----------------------------------------------|
|  Status: Built and validated.                |
|                                              |
|  Format:  DOCX     Size: 14 KB               |
|  Source:  CS 101 — week 3 notes              |
|  Duration: 4.2 s                              |
|----------------------------------------------|
|  Preview                                     |
|  +--------------------------------------+    |
|  | Problem set 5 — outline              |    |
|  |                                      |    |
|  | 1. Introduction                      |    |
|  | 2. Approach                          |    |
|  | 3. Results                           |    |
|  |                                      |    |
|  +--------------------------------------+    |
|                                              |
|  [ Open artifact ]    [ Download ]           |
|  [ Create another ]                           |
+----------------------------------------------+
```

### 8.8 Artifact detail

```
+--------------------------------------------------------------------+
|  ← Artifacts                                                       |
|  [DOCX]   14 KB   created Oct 23, 3:42 PM                          |
|  Source: CS 101 — week 3 notes                                    |
|--------------------------------------------------------------------|
|  Preview (rendered in docx-compatible simplified view)             |
|  +------------------------------------------------------------+   |
|  | Problem set 5 — outline                                    |   |
|  | 1. Introduction                                             |   |
|  | 2. Approach                                                 |   |
|  | 3. Results                                                  |   |
|  +------------------------------------------------------------+   |
|                                                                    |
|  Model: gpt-4o-mini · 4.2 s · sha256: 7e3c…                       |
|                                                                    |
|  [ Download ]   [ Regenerate ]   [ Copy request ]   [ Delete ]    |
+--------------------------------------------------------------------+
```

### 8.9 Settings — AI sub-page

```
+--------------------------------------------------------------------+
|  Settings                                                          |
|----------+---------------------------------------------------------+
|  Profile |  AI in this workspace                                   |
|  Password|                                                         |
|  AI      |  [ ] Allow AI in this workspace                        |
|  Import  |  Default: off. Cogstone still works without AI.        |
|  Export  |                                                         |
|  Delete  |  Provider                                              |
|          |  ( ) Noop                                                |
|          |  ( ) Local echo (offline demo)                          |
|          |  (●) OpenAI-compatible                                  |
|          |      API key    [.....................]                |
|          |      Model      gpt-4o-mini                             |
|          |                                                         |
|          |  Per-agent                                              |
|          |  [ ] Summarizer     0/5 today                          |
|          |  [ ] Breakdown      0/3 today                          |
|          |  [ ] Creator        0/2 today                          |
|          |                                                         |
|          |  [ Save ]                                               |
+----------+---------------------------------------------------------+
```

### 8.10 Export

```
+--------------------------------------------------------------------+
|  Settings → Export                                                 |
|--------------------------------------------------------------------|
|  What to export                                                    |
|  (●) Everything (JSON + attachments archive)                      |
|  ( ) Assignments only (CSV)                                       |
|                                                                    |
|  Preview                                                           |
|    4 courses   27 assignments   38 notes   6 attachments          |
|    2 artifacts                                                       |
|                                                                    |
|  [ Start export ]                                                  |
|                                                                    |
|  Last export: cogstone-export-2026-10-19.zip · 4.2 MB ·           |
|  expires Oct 26, 2026                            [ Download ]      |
+--------------------------------------------------------------------+
```

### 8.11 Delete account

```
+--------------------------------------------------------------------+
|  Settings → Delete account                                         |
|--------------------------------------------------------------------|
|  This permanently deletes:                                        |
|    • your account                                                  |
|    • your courses, assignments, and notes                          |
|    • every file you have attached                                 |
|    • every artifact you have generated                            |
|                                                                    |
|  This cannot be undone. We recommend exporting your data first.    |
|  [ Go to export ]                                                  |
|                                                                    |
|  Type delete to confirm:   [                              ]       |
|                                                                    |
|  [ Delete my account ]   (disabled until "delete" is typed)       |
+--------------------------------------------------------------------+
```

### 8.12 Mermaid flow — sign-up to first note

```mermaid
sequenceDiagram
  participant U as User
  participant App as Cogstone Web
  participant API as Cogstone API
  participant DB as Postgres

  U->>App: visit /
  App->>U: signup CTA
  U->>App: POST /api/auth/signup
  App->>DB: INSERT user (Argon2id hash)
  DB-->>App: row
  App->>U: Set-Cookie: session
  App->>U: redirect /
  U->>App: open home (no courses)
  App->>U: onboarding card
  U->>App: click Create your first course
  U->>App: fill /courses/new, save
  App->>API: POST /api/courses
  API->>DB: INSERT course
  DB-->>API: row
  API-->>App: 201 {course}
  App->>U: redirect /courses/[id]
  U->>App: click Add note
  U->>App: type in /notes/[id]
  App->>API: PATCH /api/notes/[id] (autosave)
  API->>DB: UPDATE note
  DB-->>API: ok
  API-->>App: 200
  App->>U: indicator: Saved
```

### 8.13 Mermaid flow — Create request

```mermaid
sequenceDiagram
  participant U as User
  participant App as Cogstone Web
  participant API as Cogstone API
  participant Agent as Creator Agent
  participant Cap as CapabilityRegistry
  participant Gen as Generator
  participant Store as BlobStore

  U->>App: open /create, fill request, format=DOCX
  U->>App: ⌘+Enter
  App->>API: POST /api/artifacts
  API->>Agent: plan(request, source)
  Agent-->>API: plan
  API->>Cap: dispatch(plan)
  Cap->>Gen: renderDOCX(plan)
  Gen-->>Cap: buffer
  Cap->>Cap: validate(docx)
  Cap->>Store: put(blob)
  Store-->>Cap: url
  Cap-->>API: artifact
  API->>DB: INSERT artifact
  API-->>App: 201 {artifact}
  App->>U: result phase
  U->>App: click Download
  App->>API: GET /api/artifacts/[id]/download
  API->>Store: signed url
  API-->>App: 302
  App->>U: file downloads
```

---

## 9. Accessibility summary

Cogstone targets WCAG 2.1 AA on every primary screen. The full
threat model and a11y policy are in
`05_SECURITY_PRIVACY_ACCESSIBILITY.md`; this section lists the
screen-level commitments.

### 9.1 Tab order per primary screen

Tab order follows visual reading order top-to-bottom,
left-to-right, with one exception: destructive actions (Delete)
are **last** in the tab order on every screen, so the keyboard user
does not land on them by accident.

| Screen | Tab order |
| --- | --- |
| Home | skip-link → top bar search → user menu → `⌘K` button → sidebar items (H, C, A, N, *, U, K, S) → Today list items → "View all upcoming" → Next 7 days items → Recent notes cards → Create input → Create submit |
| Course detail | skip-link → top bar → sidebar → course header → "Edit course" → tabs (Assignments, Notes, About) → "Add assignment" → "Add note" → list rows (each row: checkbox, title, due, priority, status) → "Delete course" (last) |
| Assignment detail | skip-link → top bar → sidebar → header → "Edit" → user menu → description → checklist items (each: checkbox, label) → "Add subtask" input → linked notes → artifacts → "Create file" → "Break it down" → "Delete" (last) |
| Note editor | skip-link → top bar → sidebar → title → course chip → assignment chip → editor body → preview toggle → attachment bar → "Attach file" → "Save" → "Open in Create" → "Delete" (last) |
| Upcoming | skip-link → top bar → sidebar → "Add assignment" → "Jump to date" → day groups (each: sticky header, then list rows) → "View past assignments" |
| Calendar | skip-link → top bar → sidebar → month nav (‹, Today, ›) → grid (cell focus follows row-major) → side panel list rows → "Add assignment" |
| Create (input) | skip-link → top bar → source picker → source select → request textarea → format chips → advanced disclosure → "Cancel" → "Create" |
| Create (result) | skip-link → "Open artifact" → "Download" → "Create another" |
| Artifact detail | skip-link → top bar → sidebar → header → preview → "Download" → "Regenerate" → "Copy request" → "Delete" (last) |
| Settings (root) | skip-link → top bar → sidebar → sub-page list |
| Settings (AI) | skip-link → "Allow AI" toggle → provider radio group → API key → model → per-agent checkboxes → "Save" |
| Export | skip-link → scope radio group → "Start export" → result block → "Download" |
| Delete account | skip-link → summary list → "Go to export" → confirmation input → "Delete my account" (last) |

### 9.2 Live regions

Cogstone uses three `aria-live` regions:

1. **Polite status region** — top bar, `aria-live="polite"`. Used
   for: "Saved", "Saving…", "Synced", "3 of 20 Create requests used
   today", "Offline — saved locally".
2. **Assertive alert region** — top bar, `aria-live="assertive"`.
   Used for: "Save failed", "Could not load this page", "AI is
   unavailable", "Your account has been deleted".
3. **Form validation region** — adjacent to each form, used only
   when the user submits with an error.

Empty-state copy is **not** announced automatically; the heading
hierarchy (`h1` → `h2` → `h3`) carries it. Live regions only
announce dynamic changes after the page has loaded.

### 9.3 Screen reader copy for empty states

The empty state is read as: heading + body + the primary action
label. The pattern is consistent across the app.

| Surface | What the screen reader says |
| --- | --- |
| Home (no courses) | "Heading level 1: Set up your first course. Courses are where your assignments and notes live. Button: Create a course. Link: Skip for now." |
| Courses | "Heading level 1: No courses yet. Add the first one to get started. Button: Create a course." |
| Assignments | "Heading level 1: No assignments here. When you add one, it shows up here and on your calendar. Button: Add an assignment." |
| Notes | "Heading level 1: No notes yet. Notes save as you type. Attach one file to a note if you need to. Button: Write a note." |
| Upcoming | "Heading level 1: Nothing due this week. The next 7 days are clear. Button: Add an assignment." |
| Calendar | "Heading level 1: Your calendar is clear. Days with deadlines show a small dot. Nothing is overdue. Button: Add an assignment." |
| Artifacts | "Heading level 1: No artifacts yet. Use Create to make a file from a note or from a request. Button: Open Create." |
| Search (no query) | "Heading level 1: Search across your work. Type a word from a note, an assignment title, or a course name." |
| Search (no results) | "Heading level 1: No matches for '<query>'. Try a shorter word, or check spelling. Button: Clear search." |
| Save failed | "Assertive: Save failed. Your last saved version is still here. Button: Retry now." |
| Offline | "Polite: You are offline. Changes are saved locally and will sync when you reconnect." |
| AI unavailable | "Assertive: AI is unavailable. You can still use everything else. Try again later or change provider in Settings." |
| Delete account (typed confirmation) | "Heading level 1: Delete account. Bullet list: your account, your courses, your assignments, your notes, your files, your artifacts. Static text: This cannot be undone. Link: Go to export. Label: Type delete to confirm. Edit text. Button: Delete my account, dimmed." |

### 9.4 Other a11y commitments

- **Color is never the only signal.** Priority and status chips
  carry text; the course color dot has a 1 px border.
- **Focus never disappears.** No `outline: none` without a
  `:focus-visible` replacement.
- **Form errors are associated with fields** via `aria-describedby`.
- **The Markdown editor** uses `role="textbox"` with
  `aria-multiline="true"` and announces "Saved" via the polite
  live region.
- **Touch targets are at least 44 × 44 px** on every breakpoint.
- **No content relies on hover.** Every action that is hover-only
  is also exposed via long-press on touch and via a keyboard
  shortcut.
- **The page title (`<title>`) is route-specific** and changes
  when the entity changes (e.g., "Problem set 5 · CS 101 ·
  Cogstone").

---

## 10. Cross-references

- **04 — Data Model and API.** This doc describes screens and
  flows. The HTTP shapes the screens call are in
  `04_DATA_MODEL_AND_API.md`. Every screen spec in §4 names the
  endpoints it depends on; the API doc owns the request and
  response bodies.
- **13 — Artifact Generation and 14 — Plugin and Capability
  System.** The Create modal in §4.7 and the flow in §5.9 are
  the UX of the Create request. The agents, the registry, the
  generators, and the validation contract live in 13 and 14.
  When you change a Create flow step, update both 13 (does the
  agent still plan that way?) and 14 (does the capability
  registry still expose that format?).
- **08 — OpenCode Playbook.** The implementation agent will use
  this file as the UX spec. The playbook tells the agent to treat
  §1 (IA), §2 (navigation), §4 (screen specs), and §8
  (wireframes) as the source of truth for layout and component
  shape. Any divergence must be recorded in
  `09_DECISIONS_AND_ASSUMPTIONS.md` before shipping.
- **05 — Security, Privacy, Accessibility.** The a11y commitments
  in §9 are the user-facing layer; the threat model and the
  permission tests are in 05.
- **06 — Testing and Release.** The axe-core gate, the Playwright
  E2E flows (§5), and the load tests on the home and Create
  routes are owned by 06.
- **07 — Six-Day Execution Plan.** Each day has deliverables that
  this doc informs (Day 1 = sign-up → home; Day 2 = notes + autosave;
  Day 3 = Create modal; Day 4 = polish; Day 5 = a11y + perf; Day 6
  = release).

---

## 11. Versioning

This is **v1.0** of the UX spec, locked on 2026-10-20. Any change
to a screen, a flow, or a token must:

1. Be proposed in a PR that touches this file and only this file.
2. Be reviewed by the product owner (for tone) and the front-end
   lead (for feasibility).
3. If the change affects an API contract, be cross-referenced
   from the PR to `04_DATA_MODEL_AND_API.md`.
4. If the change is a deviation from a locked decision, add a
   new entry to `09_DECISIONS_AND_ASSUMPTIONS.md §A` first.

Minor versions (v1.1, v1.2) collect copy edits and small
interaction tweaks. Major versions (v2) are reserved for changes
that break flows the user has memorized.
