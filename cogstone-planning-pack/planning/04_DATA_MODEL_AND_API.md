# 04 — Data Model and API: Cogstone

> **Source of truth for:** the relational schema, the REST + Server Action
> contract, the validation rules, and the authorization table. Aligned with
> `_CONTEXT.md` (locked decisions), `01_PRD.md` (requirements), and the
> format/capability contracts defined in `13_ARTIFACT_GENERATION.md` and
> `14_PLUGIN_AND_CAPABILITY_SYSTEM.md` (to be cross-validated once those
> docs land — see §12).
>
> **Not in this doc:** the threat model (see `05_SECURITY_PRIVACY_ACCESSIBILITY.md`),
> the test pyramid (see `06_TESTING_AND_RELEASE.md`), the UI flows (see
> `02_USER_JOURNEYS_AND_UX.md`), the deploy topology (see `03_ARCHITECTURE.md`).
>
> **Conventions recap (from `_CONTEXT.md §5`):**
> - IDs are ULIDs (string), never sequential integers.
> - Database names are snake_case; Prisma columns are camelCase.
> - API routes are kebab-case, plural nouns (`/api/courses`,
>   `/api/assignments`).
> - All timestamps stored as `timestamptz` in UTC; rendered in the user's
>   IANA timezone on the client.
> - Argon2id passwords, 12+ characters, HttpOnly session cookies.
>
> **Doc layout (in the order requested by the task):**
> §1 ER diagram · §2 Prisma schema · §3 Migrations & seeds · §4 API surface ·
> §5 Validation rules · §6 Authorization rules · §7 Tenant isolation ·
> §8 Timezone handling · §9 Concurrent edit handling · §10 Backup & restore ·
> §11 Pagination · §12 Cross-references.

---

## 1. ER diagram

```mermaid
erDiagram
    User ||--o{ Session         : "has"
    User ||--o{ PasswordReset   : "requests"
    User ||--o{ Course          : "owns"
    User ||--o{ Assignment      : "owns"
    User ||--o{ Note            : "owns"
    User ||--o{ Attachment      : "owns"
    User ||--o{ Artifact        : "owns"
    User ||--o{ AgentRun        : "requests"
    User ||--o{ CapabilityRun   : "requests"
    User ||--o{ AuditLog        : "actor (nullable)"

    Course ||--o{ Assignment    : "contains"
    Course ||--o{ Note          : "groups"

    Assignment ||--o{ Note         : "linked from (optional)"
    Assignment ||--o{ ChecklistItem : "has"

    Note ||--o| Attachment      : "has (0..1)"

    Note ||--o{ Artifact        : "source for (optional)"
    Note ||--o{ AgentRun        : "input ref (optional)"
    Note ||--o{ CapabilityRun   : "input ref (optional)"

    Assignment ||--o{ AgentRun      : "input ref (optional)"
    Assignment ||--o{ CapabilityRun : "input ref (optional)"

    Artifact ||--|| CapabilityRun : "produced by"
    CapabilityRun }o--|| CapabilityDef : "executes (registry)"
    AgentRun }o--|| AgentDef : "executes (router)"

    User {
        string  id PK
        string  email UK
        string  passwordHash
        string  name
        string  timezone
        boolean aiOptIn
        string  settingsJson
        datetime createdAt
        datetime updatedAt
        datetime deletedAt
    }
    Session {
        string  id PK
        string  userId FK
        datetime expiresAt
        string  ip
        string  userAgent
        datetime createdAt
    }
    PasswordReset {
        string  id PK
        string  userId FK
        string  tokenHash
        datetime expiresAt
        datetime usedAt
        string  ip
        datetime createdAt
    }
    Course {
        string  id PK
        string  ownerId FK
        string  name
        string  code
        string  term
        string  color
        string  notes
        int     position
        datetime createdAt
        datetime updatedAt
        datetime deletedAt
    }
    Assignment {
        string  id PK
        string  ownerId FK
        string  courseId FK
        string  title
        string  description
        datetime dueAt
        string  timezone
        string  status
        string  priority
        int     position
        datetime createdAt
        datetime updatedAt
        datetime deletedAt
    }
    ChecklistItem {
        string  id PK
        string  ownerId FK
        string  assignmentId FK
        string  text
        boolean done
        int     position
        datetime createdAt
        datetime updatedAt
    }
    Note {
        string  id PK
        string  ownerId FK
        string  courseId FK
        string  assignmentId FK
        string  title
        string  body
        int     bodyBytes
        int     version
        datetime lastSavedAt
        datetime createdAt
        datetime updatedAt
        datetime deletedAt
    }
    Attachment {
        string  id PK
        string  ownerId FK
        string  noteId FK
        string  fileName
        string  mime
        int     sizeBytes
        string  blobKey
        string  sha256
        boolean previewSafe
        datetime createdAt
        datetime deletedAt
    }
    Artifact {
        string  id PK
        string  ownerId FK
        string  noteId FK
        string  capabilityRunId FK
        string  format
        string  title
        string  blobKey
        int     sizeBytes
        string  mime
        string  status
        string  errorCode
        datetime createdAt
        datetime deletedAt
    }
    AgentRun {
        string  id PK
        string  ownerId FK
        string  agentType
        string  inputRefType
        string  inputRefId
        string  promptHash
        string  model
        int     inputTokens
        int     outputTokens
        int     durationMs
        string  status
        string  errorCode
        datetime startedAt
        datetime finishedAt
    }
    CapabilityRun {
        string  id PK
        string  ownerId FK
        string  capabilityId
        string  format
        string  inputRefType
        string  inputRefId
        string  artifactId FK
        int     durationMs
        string  status
        string  errorCode
        datetime startedAt
        datetime finishedAt
    }
    AuditLog {
        string  id PK
        string  ownerId FK
        string  actor
        string  action
        string  targetType
        string  targetId
        string  ip
        string  userAgent
        json    meta
        datetime createdAt
    }
```

**Notes on the diagram:**

- `CapabilityDef` and `AgentDef` are in-process registry entries, not DB rows.
  They are shown for clarity; their catalog is in
  `14_PLUGIN_AND_CAPABILITY_SYSTEM.md`.
- `Attachment.noteId` is logically 0..1 (P0: one file per note); a `UNIQUE`
  constraint on `(noteId)` enforces it at the DB level.
- `Artifact` and `CapabilityRun` have a 1:1 link; the artifact points back to
  the run that produced it. The `CapabilityRun` is the *execution record*;
  the `Artifact` is the *output record*. Both are needed because the
  artifact may outlive the run's debug context but the run may exist even
  when generation failed (status: `error`).
- `AuditLog` is append-only; rows are never updated or deleted.
- All foreign keys are `(ownerId, …)` so tenant isolation is structurally
  easy to express in queries (see §7).

---

## 2. Prisma-flavored schema

> All `id` columns are `String` and store ULIDs generated in app code
> (`lib/id.ts → ulid()`). The Prisma `String @id` is shown without a
> `@default` because ULID generation lives in the application layer
> (matches the locked decision in `_CONTEXT.md §5`).
>
> All timestamps are `DateTime @db.Timestamptz(6)`. `createdAt` defaults to
> `now()`; `updatedAt` is managed by a Prisma middleware that writes
> `now()` on every update. `deletedAt` is `DateTime?` and signals soft delete.

### 2.1 `User`

```prisma
model User {
  id           String    @id // ULID (app-generated)
  email        String    @unique
  passwordHash String
  name         String
  timezone     String    // IANA, e.g. "America/Toronto"; captured at signup
  aiOptIn      Boolean   @default(false)
  settingsJson Json      @default("{}")
  createdAt    DateTime  @default(now()) @db.Timestamptz(6)
  updatedAt    DateTime  @updatedAt        @db.Timestamptz(6)
  deletedAt    DateTime? @db.Timestamptz(6)

  sessions        Session[]
  passwordResets  PasswordReset[]
  courses         Course[]
  assignments     Assignment[]
  checklistItems  ChecklistItem[]
  notes           Note[]
  attachments     Attachment[]
  artifacts       Artifact[]
  agentRuns       AgentRun[]
  capabilityRuns  CapabilityRun[]
  auditLogs       AuditLog[]

  @@index([email])
  @@index([deletedAt])
  @@map("users")
}
```

- **Indexes:** `email` (login lookup), `deletedAt` (purge sweeps).
- **Unique:** `email`.
- **Soft delete:** yes (`deletedAt`).
- **Cascade:** all child rows are removed by the nightly purge after
  `deletedAt + 30 days`; FKs are `onDelete: Restrict` so app code must
  orchestrate the cascade explicitly (see §10 backup considerations).

### 2.2 `Session`

```prisma
model Session {
  id        String   @id // ULID
  userId    String
  expiresAt DateTime @db.Timestamptz(6)
  ip        String?
  userAgent String?
  createdAt DateTime @default(now()) @db.Timestamptz(6)

  user User @relation(fields: [userId], references: [id], onDelete: Cascade)

  @@index([userId])
  @@index([expiresAt])
  @@map("sessions")
}
```

- **Indexes:** `userId` (revoke all on logout), `expiresAt` (sweep).
- **Cascade:** `Cascade` on user delete (Lucia pattern).
- Sessions are HttpOnly cookies keyed by the `id`. The cookie value is the
  raw ULID; the DB row is the source of truth. No JWT.

### 2.3 `PasswordReset`

```prisma
model PasswordReset {
  id        String   @id // ULID
  userId    String
  tokenHash String   // SHA-256 of the email-delivered token; raw never stored
  expiresAt DateTime @db.Timestamptz(6)
  usedAt    DateTime? @db.Timestamptz(6)
  ip        String?
  createdAt DateTime @default(now()) @db.Timestamptz(6)

  user User @relation(fields: [userId], references: [id], onDelete: Cascade)

  @@index([userId])
  @@index([tokenHash])
  @@index([expiresAt])
  @@map("password_resets")
}
```

- **Indexes:** `userId`, `tokenHash` (lookup), `expiresAt` (sweep).
- **Cascade:** `Cascade` on user delete.
- Tokens are 32 bytes, base64url, single-use, expire in 1 hour. We only
  store the hash so a DB read never reveals a valid token.

### 2.4 `Course`

```prisma
model Course {
  id        String    @id // ULID
  ownerId   String
  name      String
  code      String?   // e.g. "CS 101"
  term      String?   // e.g. "Fall 2026"
  color     String    @default("#6B7280") // hex
  notes     String?   // free-text
  position  Int       @default(0)
  createdAt DateTime  @default(now()) @db.Timestamptz(6)
  updatedAt DateTime  @updatedAt        @db.Timestamptz(6)
  deletedAt DateTime? @db.Timestamptz(6)

  owner       User        @relation(fields: [ownerId], references: [id], onDelete: Restrict)
  assignments Assignment[]
  notes       Note[]

  @@unique([ownerId, name])
  @@index([ownerId, deletedAt])
  @@index([ownerId, position])
  @@map("courses")
}
```

- **Unique:** `(ownerId, name)` — same course name twice for the same
  owner is rejected (case-insensitive check at the Zod layer; the DB
  constraint is exact).
- **Indexes:** `(ownerId, deletedAt)` is the canonical tenant filter;
  `(ownerId, position)` powers drag-reorder.
- **Soft delete:** yes.
- **Cascade:** `Restrict` on user delete (orchestrated purge).

### 2.5 `Assignment`

```prisma
model Assignment {
  id          String    @id // ULID
  ownerId     String
  courseId    String
  title       String
  description String?
  dueAt       DateTime  @db.Timestamptz(6)
  timezone    String    // the TZ the user picked when entering the date
  status      String    @default("todo") // todo | doing | done
  priority    String    @default("med")  // low | med | high
  position    Int       @default(0)
  createdAt   DateTime  @default(now()) @db.Timestamptz(6)
  updatedAt   DateTime  @updatedAt        @db.Timestamptz(6)
  deletedAt   DateTime? @db.Timestamptz(6)

  owner         User           @relation(fields: [ownerId], references: [id], onDelete: Restrict)
  course        Course         @relation(fields: [courseId], references: [id], onDelete: Restrict)
  checklist     ChecklistItem[]
  notes         Note[]

  @@index([ownerId, deletedAt])
  @@index([ownerId, dueAt])          // upcoming view
  @@index([courseId, position])
  @@index([ownerId, status])
  @@map("assignments")
}
```

- **Indexes:** `(ownerId, dueAt)` powers the upcoming view; `(courseId, position)`
  powers per-course ordering; `(ownerId, status)` powers the "doing" filter.
- **Soft delete:** yes.
- **Cascade:** `Restrict` (orchestrated).
- **Checklist** is its own table (see 2.6) so we can toggle and reorder
  items without rewriting the assignment row.

### 2.6 `ChecklistItem`

```prisma
model ChecklistItem {
  id           String   @id // ULID
  ownerId      String
  assignmentId String
  text         String
  done         Boolean  @default(false)
  position     Int      @default(0)
  createdAt    DateTime @default(now()) @db.Timestamptz(6)
  updatedAt    DateTime @updatedAt        @db.Timestamptz(6)

  owner      User       @relation(fields: [ownerId], references: [id], onDelete: Restrict)
  assignment Assignment @relation(fields: [assignmentId], references: [id], onDelete: Cascade)

  @@index([assignmentId, position])
  @@index([ownerId])
  @@map("checklist_items")
}
```

- **Cascade:** `Cascade` on assignment delete (children die with parent).
- `ownerId` is denormalized so a tenant filter on the checklist table does
  not need a join (see §7).

### 2.7 `Note`

```prisma
model Note {
  id            String    @id // ULID
  ownerId       String
  courseId      String?
  assignmentId  String?
  title         String
  body          String    @default("")
  bodyBytes     Int       @default(0)
  version       Int       @default(1)
  lastSavedAt   DateTime  @db.Timestamptz(6)
  createdAt     DateTime  @default(now()) @db.Timestamptz(6)
  updatedAt     DateTime  @updatedAt        @db.Timestamptz(6)
  deletedAt     DateTime? @db.Timestamptz(6)

  owner       User        @relation(fields: [ownerId], references: [id], onDelete: Restrict)
  course      Course?     @relation(fields: [courseId], references: [id], onDelete: SetNull)
  assignment  Assignment? @relation(fields: [assignmentId], references: [id], onDelete: SetNull)
  attachment  Attachment?
  artifacts   Artifact[]
  agentRuns   AgentRun[]    @relation("NoteAgentRuns")
  capRuns     CapabilityRun[] @relation("NoteCapRuns")

  @@index([ownerId, deletedAt])
  @@index([ownerId, updatedAt])     // recent notes on home dashboard
  @@index([ownerId, courseId])
  @@index([ownerId, assignmentId])
  @@map("notes")
}
```

- **Full-text search** is implemented via a separate `notes_tsv` column of
  type `tsvector` populated by a trigger (see §2.13 for the SQL fragment).
- **Soft delete:** yes.
- **Cascade:** `Restrict` on user; `SetNull` on course/assignment so a
  note outlives a deleted course/assignment.

### 2.8 `Attachment`

```prisma
model Attachment {
  id          String   @id // ULID
  ownerId     String
  noteId      String   @unique  // P0: one file per note
  fileName    String
  mime        String
  sizeBytes   Int
  blobKey     String   // path inside BlobStore
  sha256      String
  previewSafe Boolean  @default(false) // PDF, PNG, JPEG, TXT, MD
  createdAt   DateTime @default(now()) @db.Timestamptz(6)
  deletedAt   DateTime? @db.Timestamptz(6)

  owner User @relation(fields: [ownerId], references: [id], onDelete: Restrict)
  note  Note @relation(fields: [noteId], references: [id], onDelete: Cascade)

  @@index([ownerId])
  @@index([sha256]) // dedupe probes
  @@map("attachments")
}
```

- **Unique:** `noteId` (one file per note in v1).
- **Cascade:** `Cascade` on note delete.
- `blobKey` is opaque; the storage layer (`lib/blob.ts`) decides whether
  to write to local FS or S3. The DB only stores the key.

### 2.9 `Artifact`

```prisma
model Artifact {
  id              String   @id // ULID
  ownerId         String
  noteId          String?
  capabilityRunId String   @unique // 1:1 with the producing run
  format          String   // "md" | "docx" | "pdf" | ... (P0 set in 13 §3)
  title           String   // 1..120 chars
  blobKey         String
  sizeBytes       Int
  mime            String
  status          String   @default("ready") // ready | error
  errorCode       String?
  createdAt       DateTime @default(now()) @db.Timestamptz(6)
  deletedAt       DateTime? @db.Timestamptz(6)

  owner         User          @relation(fields: [ownerId], references: [id], onDelete: Restrict)
  note          Note?         @relation(fields: [noteId], references: [id], onDelete: SetNull)
  capabilityRun CapabilityRun @relation(fields: [capabilityRunId], references: [id], onDelete: Restrict)

  @@index([ownerId, createdAt])
  @@index([ownerId, format])
  @@index([ownerId, deletedAt])
  @@map("artifacts")
}
```

- **Unique:** `capabilityRunId` — one artifact per run.
- Aligned with `13_ARTIFACT_GENERATION.md §3` (format matrix) and
  `13 §10` (validate, never execute). Status `error` means the run failed
  and no blob exists; `ready` means the blob is durable.

### 2.10 `AgentRun`

```prisma
model AgentRun {
  id            String   @id // ULID
  ownerId       String
  agentType     String   // "summarize" | "breakdown" | "create"
  inputRefType  String?  // "note" | "assignment" | null (create with no source)
  inputRefId    String?
  promptHash    String   // SHA-256 of the redacted prompt
  model         String   // provider/model identifier
  inputTokens   Int      @default(0)
  outputTokens  Int      @default(0)
  durationMs    Int      @default(0)
  status        String   // "ok" | "error" | "rate_limited" | "aborted"
  errorCode     String?
  startedAt     DateTime @db.Timestamptz(6)
  finishedAt    DateTime? @db.Timestamptz(6)

  owner         User    @relation(fields: [ownerId], references: [id], onDelete: Restrict)
  note          Note?   @relation("NoteAgentRuns", fields: [inputRefId], references: [id], map: "AgentRun_note_fk", onDelete: SetNull)
  assignment    Assignment? @relation("AssignmentAgentRuns", fields: [inputRefId], references: [id], map: "AgentRun_assignment_fk", onDelete: SetNull)

  @@index([ownerId, startedAt])
  @@index([ownerId, agentType])
  @@index([status])
  @@map("agent_runs")
}
```

- Records every agent invocation, redacted. Aligns with the three agents
  in `00_EXECUTIVE_PLAN.md §5` (Summarizer, Breakdown, Creator).
- Per-user quotas (5/min, 3/min, 2/min) are enforced in the router
  before the row is written; a `rate_limited` run is still logged.

> Note: Prisma does not natively support polymorphic FKs to two tables.
> In practice we use a nullable `inputRefType` discriminator plus a
> separate nullable `noteId` and `assignmentId` column; only one is
> non-null per row. The Prisma syntax above is illustrative; the actual
> migration adds the two nullable columns plus a CHECK constraint
> `(inputRefType IS NULL) OR ((noteId IS NULL) <> (assignmentId IS NULL))`.

### 2.11 `CapabilityRun`

```prisma
model CapabilityRun {
  id           String   @id // ULID
  ownerId      String
  capabilityId String   // e.g. "docx", "pdf", "mermaid"
  format       String
  inputRefType String?  // "note" | "assignment" | null
  inputRefId   String?
  artifactId   String?  @unique // populated when status=ready
  durationMs   Int      @default(0)
  status       String   // "queued" | "running" | "ready" | "error"
  errorCode    String?
  startedAt    DateTime @db.Timestamptz(6)
  finishedAt   DateTime? @db.Timestamptz(6)

  owner    User     @relation(fields: [ownerId], references: [id], onDelete: Restrict)
  note     Note?    @relation("NoteCapRuns", fields: [inputRefId], references: [id], map: "CapRun_note_fk", onDelete: SetNull)
  artifact Artifact? @relation(fields: [artifactId], references: [id], onDelete: SetNull)

  @@index([ownerId, startedAt])
  @@index([ownerId, capabilityId])
  @@index([status])
  @@map("capability_runs")
}
```

- Aligns with `14_PLUGIN_AND_CAPABILITY_SYSTEM.md §4` (in-process
  `CapabilityRegistry`). Even though capability modules are in-process
  in v1, we still write a row first so cancellation, retries, and audit
  have a stable identifier.
- `capabilityId` matches the `id` in the registry exactly (e.g. `docx`,
  `pdf`, `mermaid`, `notebook`, `zip`).

### 2.12 `AuditLog`

```prisma
model AuditLog {
  id         String   @id // ULID
  ownerId    String?  // null for system/anonymous events
  actor      String   // "user" | "system" | "anonymous"
  action     String   // dotted verb, e.g. "user.login", "note.delete"
  targetType String?  // "course" | "assignment" | "note" | ...
  targetId   String?
  ip         String?
  userAgent  String?
  meta       Json     @default("{}")
  createdAt  DateTime @default(now()) @db.Timestamptz(6)

  owner User? @relation(fields: [ownerId], references: [id], onDelete: SetNull)

  @@index([ownerId, createdAt])
  @@index([action, createdAt])
  @@map("audit_logs")
}
```

- **Append-only.** No updates, no deletes. Retention 90 days hot, 1 year
  cold (NFR-11).
- Users can list their own log via `GET /api/audit-log` (see §4.17).
- System events (e.g. nightly purge, restore drill) use `actor = "system"`.

### 2.13 Supporting SQL (the bits Prisma can't express)

These go in a follow-up migration as raw SQL, applied by the same
migration runner:

```sql
-- Full-text search column on Note.
ALTER TABLE notes
  ADD COLUMN notes_tsv tsvector
  GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(body,  '')), 'B')
  ) STORED;

CREATE INDEX notes_tsv_idx ON notes USING GIN (notes_tsv);

-- Same for Assignment (title + description).
ALTER TABLE assignments
  ADD COLUMN assignments_tsv tsvector
  GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(title, '')),       'A') ||
    setweight(to_tsvector('english', coalesce(description, '')), 'B')
  ) STORED;

CREATE INDEX assignments_tsv_idx ON assignments USING GIN (assignments_tsv);

-- Same for Course (name + code + term).
ALTER TABLE courses
  ADD COLUMN courses_tsv tsvector
  GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(name, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(code, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(term, '')), 'C')
  ) STORED;

CREATE INDEX courses_tsv_idx ON courses USING GIN (courses_tsv);

-- AgentRun polymorphic FK check.
ALTER TABLE agent_runs
  ADD CONSTRAINT agent_runs_input_ref_chk
  CHECK (
    (input_ref_type IS NULL AND input_ref_id IS NULL)
    OR
    (input_ref_type = 'note'       AND input_ref_id IS NOT NULL)
    OR
    (input_ref_type = 'assignment' AND input_ref_id IS NOT NULL)
  );

-- CapabilityRun: cannot be both queued/running AND have an artifact.
ALTER TABLE capability_runs
  ADD CONSTRAINT cap_runs_artifact_status_chk
  CHECK (
    (status IN ('queued','running') AND artifact_id IS NULL)
    OR
    (status IN ('ready','error')    AND artifact_id IS NOT NULL)
  );
```

The polymorphic FKs on `agent_runs` and `capability_runs` are checked at
the application layer (Zod, see §5) and re-checked by a CHECK constraint
so a buggy code path cannot leave a row pointing at two inputs.

---

## 3. Migrations and seeds

### 3.1 Initial migration list

Each bullet is one Prisma migration (`prisma migrate dev`):

1. `0001_init_users` — create `users`.
2. `0002_init_sessions` — create `sessions`.
3. `0003_init_password_resets` — create `password_resets`.
4. `0004_init_courses` — create `courses`.
5. `0005_init_assignments` — create `assignments`.
6. `0006_init_checklist_items` — create `checklist_items`.
7. `0007_init_notes` — create `notes`.
8. `0008_init_attachments` — create `attachments`.
9. `0009_init_artifacts` — create `artifacts`.
10. `0010_init_agent_runs` — create `agent_runs`.
11. `0011_init_capability_runs` — create `capability_runs`.
12. `0012_init_audit_logs` — create `audit_logs`.
13. `0013_tsearch_columns` — raw SQL: add `*_tsv` columns and GIN indexes
    (see §2.13).
14. `0014_check_constraints` — raw SQL: polymorphic FK and capability
    status checks (see §2.13).
15. `0015_partial_uniques` — partial unique indexes that ignore soft-deleted
    rows, so a course name can be reused after a delete:
    `CREATE UNIQUE INDEX courses_owner_name_live ON courses (owner_id, lower(name)) WHERE deleted_at IS NULL;`
    Same for assignments (within a course) and notes (within a course).
16. `0016_softdelete_sweeper_function` — the `purge_soft_deleted()` SQL
    function used by the nightly job (see §10).

The list intentionally avoids combining tables into one migration so a
failed migration can be re-run without rebuilding the world, and so
schema diffs in code review stay readable.

### 3.2 Seed strategy: `prisma/seed.ts`

Runs in dev and CI. Idempotent (`upsert` keyed on `email`).

**Demo user:**
- `email = "demo@cogstone.app"`, `password = "CogstoneDemo!2026"`
  (Argon2id-hashed at boot), `name = "Maya Demo"`,
  `timezone = "America/Toronto"`, `aiOptIn = false`.

**Two courses:**
- `id` auto-generated, `name = "CS 101 — Intro to Computing"`,
  `code = "CS 101"`, `term = "Fall 2026"`, `color = "#2563EB"`.
- `name = "PHIL 210 — Ethics"`, `code = "PHIL 210"`,
  `term = "Fall 2026"`, `color = "#DC2626"`.

**Four assignments:**
- "Problem set 1" — `courseId` = CS 101, `dueAt` = +3 days 23:59,
  `status = "todo"`, `priority = "med"`.
- "Problem set 2" — `courseId` = CS 101, `dueAt` = +10 days 23:59,
  `status = "todo"`, `priority = "high"`.
- "Midterm study guide" — `courseId` = CS 101, `dueAt` = +17 days,
  `status = "doing"`, `priority = "high"`.
- "Reflection essay draft" — `courseId` = PHIL 210, `dueAt` = +7 days,
  `status = "todo"`, `priority = "low"`.

**One note:**
- `title = "Lecture 1 — what is computation"`, linked to CS 101, with
  ~400 bytes of Markdown body so the upcoming + search demos have
  something to find.

**One artifact:**
- A real, validated `.md` file (~2 KB) generated by the `markdown`
  capability module, linked to the note above. The blob lives at
  `blobs/demo/<noteId>/welcome.md` and is uploaded to the local
  `BlobStore` in dev or S3 in prod.

**Checks:** seed aborts if the demo user already exists with a different
password hash (prevents accidental re-hashing). `prisma db seed` is
wired into `package.json`.

### 3.3 Test-fixtures seeder: `prisma/seed.fixtures.ts`

Used by Vitest; not run in prod. Creates:
- 3 users (`owner-A`, `owner-B`, `owner-C`), distinct timezones
  (`America/Toronto`, `Europe/London`, `Asia/Tokyo`).
- For each: 2 courses, 5 assignments, 3 notes, 1 attachment, 1 artifact.
- A second `owner-B` set is used for cross-tenant permission tests
  (see `06_TESTING_AND_RELEASE.md §5`).

The seeder runs inside a transaction so a failure leaves no debris; it
uses ULIDs that are deterministic per user (so the snapshot serializer
in tests is stable).

---

## 4. API surface

Conventions for this section:

- **Method/Path** uses HTTP method and kebab-case plural nouns
  (per `_CONTEXT.md §5`).
- **Auth** column: `user` (session cookie required), `system`
  (worker-only, header `X-Cogstone-System: <shared secret>`), `none`
  (public).
- **Ownership check:** every user route enforces `ownerId == session.userId`
  at the repository layer (see §7). The column is the name of the
  resource-level ownership filter.
- **Rate limit class:** `auth` (10/min/IP), `write` (60/min/user),
  `read` (300/min/user), `ai` (per-agent per-user, see `00 §5`),
  `upload` (10/min/user).
- **Errors:** each handler declares the 4xx codes it can return. 5xx are
  unhandled exceptions; the global handler emits a calm
  `application/problem+json` body.

Problem JSON shape (RFC 7807):

```json
{
  "type": "https://cogstone.app/errors/validation",
  "title": "Validation failed",
  "status": 422,
  "code": "E_VALIDATION",
  "detail": "title must be 1..120 chars",
  "traceId": "01JB…"
}
```

### 4.1 Auth

#### 4.1.1 `POST /api/auth/signup` — sign up

- **Auth:** none.
- **Rate limit:** `auth`.
- **Request:**
  ```ts
  { email: string; password: string; name: string; timezone: string }
  ```
- **Response 201:** `{ user: { id, email, name, timezone }, sessionId }` plus `Set-Cookie`.
- **Errors:** `409 EMAIL_TAKEN`, `422 E_VALIDATION`, `429 E_RATE_LIMITED`.

#### 4.1.2 `POST /api/auth/login` — log in

- **Auth:** none.
- **Rate limit:** `auth`.
- **Request:** `{ email: string; password: string }`.
- **Response 200:** `{ user, sessionId }` plus `Set-Cookie`.
- **Errors:** `401 E_BAD_CREDENTIALS`, `429 E_RATE_LIMITED`, `423 E_ACCOUNT_LOCKED`
  (after 10 failed attempts in 15 min, 15-min cooldown).

#### 4.1.3 `POST /api/auth/logout` — log out

- **Auth:** user.
- **Rate limit:** `write`.
- **Request:** none.
- **Response 204.**
- **Errors:** `401 E_UNAUTHENTICATED`.

#### 4.1.4 `POST /api/auth/reset/request` — request password reset

- **Auth:** none.
- **Rate limit:** `auth` (5/hour/email).
- **Request:** `{ email: string }`.
- **Response 202:** always — never reveal whether the email exists.
- **Errors:** `422 E_VALIDATION`, `429 E_RATE_LIMITED`.

#### 4.1.5 `POST /api/auth/reset/confirm` — confirm password reset

- **Auth:** none (token in body).
- **Rate limit:** `auth`.
- **Request:** `{ token: string; newPassword: string }`.
- **Response 200:** `{ user, sessionId }` (auto-login) plus `Set-Cookie`.
- **Errors:** `400 E_TOKEN_INVALID`, `400 E_TOKEN_EXPIRED`, `400 E_TOKEN_USED`,
  `422 E_VALIDATION`, `429 E_RATE_LIMITED`.

#### 4.1.6 `DELETE /api/auth/account` — delete account

- **Auth:** user.
- **Rate limit:** `write`.
- **Request:** `{ password: string; confirm: "DELETE" }`.
- **Response 202:** `{ purgeAt: ISODate }` (now + 30 days; user can
  re-login during the grace window to cancel).
- **Errors:** `401 E_BAD_CREDENTIALS`, `422 E_VALIDATION`.
- **Side effects:** soft-delete all owned rows, write `audit_logs` row
  with `action = "user.delete.requested"`.

#### 4.1.7 `POST /api/auth/account/cancel-deletion` — cancel pending delete

- **Auth:** user.
- **Response 200:** `{ user }`.
- **Errors:** `409 E_NOT_PENDING`.

### 4.2 Courses

All routes require session, enforce `ownerId == session.userId` on the
`courses` table.

| Method | Path | Rate | Description |
| --- | --- | --- | --- |
| `GET`    | `/api/courses`              | read   | List courses (cursor paginated). |
| `POST`   | `/api/courses`              | write  | Create. |
| `GET`    | `/api/courses/{id}`         | read   | Get one. |
| `PATCH`  | `/api/courses/{id}`         | write  | Update (name, code, term, color, notes, position). |
| `DELETE` | `/api/courses/{id}`         | write  | Soft delete. |

Request/response schemas (all 422 on Zod failure):

```ts
// POST /api/courses
type CreateCourseReq = {
  name: string;            // 1..120
  code?: string;           // 0..24
  term?: string;           // 0..32
  color?: string;          // hex #RRGGBB
  notes?: string;          // 0..2000
  position?: number;       // int >= 0
};
type CreateCourseRes = { course: Course };

// PATCH /api/courses/{id}
type UpdateCourseReq = Partial<CreateCourseReq>;
type UpdateCourseRes = { course: Course };
```

**Errors (across the resource):** `401`, `404 E_NOT_FOUND`, `409 E_DUPLICATE_NAME`,
`422 E_VALIDATION`, `429`. Reorder uses `PATCH /api/courses/reorder` with
`{ orderedIds: string[] }` and the server rewrites `position` for each.

### 4.3 Assignments

| Method | Path | Rate | Description |
| --- | --- | --- | --- |
| `GET`    | `/api/assignments`                | read   | List (filter: `courseId`, `status`, `from`, `to`, `q`). |
| `POST`   | `/api/assignments`                | write  | Create. |
| `GET`    | `/api/assignments/{id}`           | read   | Get one (includes checklist). |
| `PATCH`  | `/api/assignments/{id}`           | write  | Update. |
| `DELETE` | `/api/assignments/{id}`           | write  | Soft delete. |
| `PATCH`  | `/api/assignments/reorder`        | write  | Bulk reorder within a course. |
| `PATCH`  | `/api/assignments/{id}/status`    | write  | Toggle `status`. |

```ts
type CreateAssignmentReq = {
  courseId: string;
  title: string;            // 1..160
  description?: string;     // 0..20000
  dueAt: string;            // ISO-8601 with offset
  timezone: string;         // IANA, must match user's on creation
  status?: "todo" | "doing" | "done";
  priority?: "low" | "med" | "high";
  position?: number;
};
type Assignment = {
  id: string;
  courseId: string;
  title: string;
  description: string | null;
  dueAt: string;
  timezone: string;
  status: "todo" | "doing" | "done";
  priority: "low" | "med" | "high";
  position: number;
  checklist: ChecklistItem[];
  createdAt: string;
  updatedAt: string;
};
```

**Errors:** `401`, `403 E_CROSS_TENANT` (course belongs to another user),
`404 E_NOT_FOUND`, `409 E_DUPLICATE_TITLE`, `422 E_VALIDATION`, `429`.

#### 4.3.1 Checklist

| Method | Path | Description |
| --- | --- | --- |
| `GET`    | `/api/assignments/{id}/checklist`        | List. |
| `POST`   | `/api/assignments/{id}/checklist`        | Create. |
| `PATCH`  | `/api/assignments/{id}/checklist/{itemId}` | Toggle `done` or edit text. |
| `DELETE` | `/api/assignments/{id}/checklist/{itemId}` | Delete. |
| `PATCH`  | `/api/assignments/{id}/checklist/reorder`  | Bulk reorder. |

```ts
type CreateChecklistReq = { text: string; position?: number };
type UpdateChecklistReq = { text?: string; done?: boolean; position?: number };
```

### 4.4 Notes

| Method | Path | Rate | Description |
| --- | --- | --- | --- |
| `GET`    | `/api/notes`                  | read   | List (filter: `courseId`, `assignmentId`, `q`). |
| `POST`   | `/api/notes`                  | write  | Create. |
| `GET`    | `/api/notes/{id}`             | read   | Get one. |
| `PATCH`  | `/api/notes/{id}`             | write  | Update (autosave endpoint, see §4.4.1). |
| `DELETE` | `/api/notes/{id}`             | write  | Soft delete. |
| `POST`   | `/api/notes/{id}/restore`     | write  | Restore a soft-deleted note (within 30 days). |

```ts
type CreateNoteReq = {
  title?: string;          // default: "Untitled"
  body?: string;           // default: ""
  courseId?: string;
  assignmentId?: string;
};
type UpdateNoteReq = {
  title?: string;
  body?: string;           // ≤ 1 MB
  courseId?: string | null;
  assignmentId?: string | null;
  version: number;         // optimistic concurrency (see §9)
};
type NoteRes = {
  note: {
    id: string;
    title: string;
    body: string;
    bodyBytes: number;
    version: number;
    lastSavedAt: string;
    courseId: string | null;
    assignmentId: string | null;
    attachment: Attachment | null;
    createdAt: string;
    updatedAt: string;
  };
  stale?: { serverVersion: number; serverBody: string }; // only on 409
};
```

#### 4.4.1 Autosave endpoint

`PATCH /api/notes/{id}` is the autosave endpoint. The client calls it
at most every 800 ms after the last keystroke, debounced. Server-side
guardrails:

- Body size cap: 1 MB (Zod check, then `bodyBytes = body.utf8.byteLength`).
- Per-note write rate cap: 1 req/250 ms (a 429 with `Retry-After: 0.25`).
- Optimistic concurrency: client sends `version`; server returns `409
  E_STALE` with the server's current version + body (see §9).

### 4.5 Attachments

| Method | Path | Rate | Description |
| --- | --- | --- | --- |
| `POST`   | `/api/notes/{id}/attachment`  | upload | Multipart upload (single file). |
| `GET`    | `/api/notes/{id}/attachment`  | read   | Get metadata. |
| `GET`    | `/api/attachments/{id}/blob` | read   | Stream the blob (with `Content-Disposition`). |
| `DELETE` | `/api/notes/{id}/attachment`  | write  | Delete (blob + row). |

```ts
type Attachment = {
  id: string;
  noteId: string;
  fileName: string;
  mime: string;
  sizeBytes: number;
  sha256: string;
  previewSafe: boolean;
  createdAt: string;
};
```

- **Upload limits:** 10 MB; allowed mimes: `application/pdf`, `image/png`,
  `image/jpeg`, `text/plain`, `text/markdown`. Anything else is rejected
  with `415 E_UNSUPPORTED_MEDIA_TYPE`.
- The server streams the upload to the `BlobStore`, computes `sha256`
  during the stream, then commits the row. The note is the parent; the
  attachment row is created in the same transaction as the blob write
  acknowledgment (the row references the now-durable key).
- **Errors:** `401`, `403 E_CROSS_TENANT`, `404 E_NOT_FOUND`,
  `409 E_ATTACHMENT_EXISTS` (one per note in v1), `413 E_TOO_LARGE`,
  `415 E_UNSUPPORTED_MEDIA_TYPE`, `422 E_VALIDATION`, `429`.

### 4.6 Search

| Method | Path | Rate | Description |
| --- | --- | --- | --- |
| `GET` | `/api/search` | read | Full-text across notes, assignments, courses. |

```ts
type SearchReq = {
  q: string;            // 1..200, trimmed
  type?: Array<"note" | "assignment" | "course">; // default: all
  cursor?: string;
  limit?: number;       // default 50, max 200
};
type SearchRes = {
  results: Array<
    | { kind: "note";       id: string; title: string; snippet: string; rank: number; updatedAt: string }
    | { kind: "assignment"; id: string; title: string; snippet: string; rank: number; dueAt: string }
    | { kind: "course";     id: string; title: string; snippet: string; rank: number }
  >;
  nextCursor: string | null;
};
```

- Implementation: `tsvector @@ plainto_tsquery('english', $1)` with
  `ts_rank` ordering, a hard cap of `limit`, and a `cursor` of the form
  `<base64(rank:lastId)>`.
- **Errors:** `401`, `422 E_VALIDATION`.

### 4.7 Upcoming

| Method | Path | Rate | Description |
| --- | --- | --- | --- |
| `GET` | `/api/upcoming` | read | Today + next 7 days, grouped by day. |
| `GET` | `/api/upcoming?range=month` | read | Month grid (calendar view). |

```ts
type UpcomingReq = {
  from?: string;   // ISO date
  to?: string;     // ISO date
  tz?: string;     // override (defaults to session user.timezone)
};
type UpcomingRes = {
  tz: string;
  days: Array<{
    date: string;            // YYYY-MM-DD in user's TZ
    items: Array<{
      kind: "assignment";
      id: string;
      title: string;
      courseId: string;
      courseName: string;
      courseColor: string;
      dueAt: string;
      priority: "low" | "med" | "high";
      status: "todo" | "doing" | "done";
    }>;
  }>;
};
```

The server renders the grouping in the user's timezone; the client does
not redo the bucketing.

### 4.8 Artifacts

| Method | Path | Rate | Description |
| --- | --- | --- | --- |
| `GET`    | `/api/artifacts`                | read   | List (filter: `format`, `from`, `to`). |
| `GET`    | `/api/artifacts/{id}`           | read   | Get metadata. |
| `GET`    | `/api/artifacts/{id}/download`  | read   | Stream blob with `Content-Disposition`. |
| `DELETE` | `/api/artifacts/{id}`           | write  | Soft delete. |

```ts
type Artifact = {
  id: string;
  noteId: string | null;
  format: string;          // see 13 §3
  title: string;           // 1..120
  sizeBytes: number;
  mime: string;
  status: "ready" | "error";
  createdAt: string;
};
```

- Download endpoint sets `Content-Disposition: attachment; filename="<safe-title>.<ext>"`.
- Aligns with `13_ARTIFACT_GENERATION.md §3` (format matrix).
- **Errors:** `401`, `403 E_CROSS_TENANT`, `404 E_NOT_FOUND`,
  `409 E_NOT_READY` (artifact status is `error`), `410 E_GONE` (soft-deleted).

### 4.9 Capabilities

| Method | Path | Rate | Description |
| --- | --- | --- | --- |
| `GET`  | `/api/capabilities`          | read | List registered capability modules (id, label, formats). |
| `GET`  | `/api/capabilities/{id}`     | read | Get one (parameters schema, description). |
| `POST` | `/api/capabilities/{id}/run` | write | Enqueue a run. |

```ts
type CapabilityDef = {
  id: string;                 // "docx" | "pdf" | "mermaid" | ...
  label: string;              // "Microsoft Word document"
  formats: string[];          // ["docx"]
  inputShape: "note" | "assignment" | "any";
  parameters: ZodSchema;      // JSON Schema export
};

type RunCapabilityReq = {
  inputRefType?: "note" | "assignment";
  inputRefId?: string;
  parameters: unknown;        // validated by CapabilityDef.parameters
  title?: string;             // artifact title, 1..120
};
type RunCapabilityRes = {
  capabilityRunId: string;    // poll via /api/capabilities/runs/{id}
  status: "queued" | "running";
};
```

Aligns with `14_PLUGIN_AND_CAPABILITY_SYSTEM.md §4`. The run is enqueued
in BullMQ and processed by the worker (which has `actor = "system"` for
its DB updates; see §6).

#### 4.9.1 Run status

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/capabilities/runs/{id}` | Get run status (status, duration, artifactId, errorCode). |

```ts
type CapabilityRunStatus = {
  id: string;
  capabilityId: string;
  format: string;
  status: "queued" | "running" | "ready" | "error";
  artifactId: string | null;
  errorCode: string | null;
  startedAt: string;
  finishedAt: string | null;
};
```

### 4.10 Agents

| Method | Path | Rate | Description |
| --- | --- | --- | --- |
| `POST` | `/api/agents/summarize`  | ai (5/min/user) | Summarize a note. |
| `POST` | `/api/agents/breakdown`  | ai (3/min/user) | Turn an assignment into sub-tasks. |
| `POST` | `/api/agents/create`     | ai (2/min/user) | Plan + dispatch a `CapabilityRun`. |

```ts
// /api/agents/summarize
type SummarizeReq = { noteId: string };
type SummarizeRes = {
  agentRunId: string;
  summary: string;        // 3 bullets, plain text
  storedOn: "note";       // summary is written to note.summary
  noteVersion: number;    // version after the write
};

// /api/agents/breakdown
type BreakdownReq = { assignmentId: string };
type BreakdownRes = {
  agentRunId: string;
  subTasks: Array<{ text: string; position: number }>;
  storedOn: "assignment.checklist";
};

// /api/agents/create
type CreateReq = {
  request: string;        // 1..600 chars, plain language
  format: string;         // must be in the P0 format set
  noteId?: string;        // optional source
  parameters?: unknown;   // capability-specific
};
type CreateRes = {
  agentRunId: string;
  capabilityRunId: string; // dispatched immediately
  status: "queued" | "running";
};
```

Aligns with `00_EXECUTIVE_PLAN.md §5` (Summarizer, Breakdown, Creator).

- The Summarizer response **persists** the summary on the note
  (`note.summary` field) and bumps the note `version`; the client
  refreshes from the returned `noteVersion`.
- The Breakdown response **persists** the items on the assignment
  checklist.
- The Create response is the same shape as `RunCapabilityRes`; the
  client polls `/api/capabilities/runs/{id}` for completion.

### 4.11 Export

| Method | Path | Description |
| --- | --- | --- |
| `GET`  | `/api/export.json`       | Full export of the user's data as JSON. |
| `GET`  | `/api/export.csv?kind=assignments` | CSV export of assignments. |
| `GET`  | `/api/export.zip`        | ZIP: JSON + all owned artifacts + attachments. |

- All three stream the response (`Content-Disposition: attachment`).
- The ZIP is built server-side by the `zip` capability module; no temp
  files on local FS in production.
- Each export writes an `audit_logs` row with the file size, blob key,
  and `action = "user.export"`.

### 4.12 Import (Server Action, called from `/settings/import`)

A single Server Action `importData(prevState, formData)` validates the
upload, then runs in a single transaction:

```ts
type ImportResult =
  | { ok: true;  counts: { courses: number; assignments: number; notes: number; artifacts: number; attachments: number } }
  | { ok: false; errors: Array<{ row: number; path: string; message: string }> };
```

- **No partial writes** on validation failure (transactional).
- CSV import of assignments: columns `courseName, title, dueAt, priority, status, description`.
  A row that references an unknown `courseName` is reported as an error.
- JSON import: full export re-importable; rows with conflicting
  identifiers are reported (no upsert by default — explicit `mode: "merge"`
  flag in the form).

### 4.13 Delete account (revisit of §4.1.6)

The `DELETE /api/auth/account` route (4.1.6) handles this; this entry
exists so the API index in the OpenAPI doc lists it under "Account
lifecycle" alongside `account/cancel-deletion`.

### 4.14 Health

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Returns 200 if DB, Redis, and BlobStore all ping. |

Response shape:

```ts
type HealthRes = {
  ok: true;
  checks: {
    db:    { ok: true; latencyMs: number };
    redis: { ok: true; latencyMs: number };
    blob:  { ok: true; latencyMs: number };
  };
  version: string;        // app version
  uptimeSec: number;
};
```

- 503 with the failing check if any subsystem is down.
- No auth; the URL is restricted by the load balancer to internal
  monitoring only.

### 4.15 Server Actions (Next.js 14)

Used for forms where a redirect + revalidate is natural. Each action:

- is wrapped in `withAuth({ ownerId: true })`,
- validates input with the matching Zod schema (see §5),
- returns `{ ok: true, data } | { ok: false, errors }`,
- writes a corresponding `audit_logs` row.

| Server Action | Used by |
| --- | --- |
| `createCourseAction`        | `/courses/new` |
| `updateCourseAction`        | `/courses/{id}` |
| `deleteCourseAction`        | course settings |
| `reorderCoursesAction`      | course list drag |
| `createAssignmentAction`    | `/assignments/new` |
| `updateAssignmentAction`    | assignment detail |
| `deleteAssignmentAction`    | assignment settings |
| `toggleAssignmentStatusAction` | quick action on home |
| `reorderAssignmentsAction`  | assignment list drag |
| `addChecklistItemAction`    | assignment detail |
| `toggleChecklistItemAction` | checklist (optimistic) |
| `createNoteAction`          | home "New note" |
| `importDataAction`          | settings import (§4.12) |
| `requestAccountDeletionAction` | settings danger zone |
| `cancelAccountDeletionAction` | banner on home |

REST routes are preferred for anything the AI agents, the worker, or
the mobile-style client might call. Server Actions are preferred for
form submissions in the web app.

### 4.16 Search filters — quick reference

- `GET /api/assignments?from=2026-10-20&to=2026-10-27&status=todo,doing`
- `GET /api/notes?courseId=…&limit=50&cursor=…`
- `GET /api/notes?q=midterm` (server combines with `q` from the search
  endpoint for `type=note`).

### 4.17 Audit log (self only)

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/audit-log` | List the caller's own log. |

```ts
type AuditLogEntry = {
  id: string;
  action: string;
  targetType: string | null;
  targetId: string | null;
  ip: string | null;
  userAgent: string | null;
  meta: Record<string, unknown>;
  createdAt: string;
};
```

- Filter: `from`, `to`, `action` (exact), `targetType`, `targetId`.
- **No `ownerId` filter param.** The endpoint always returns
  `ownerId == session.userId`. Admins do not exist in v1.
- **Errors:** `401`. Always paginated (cursor, default 50, max 200).

---

## 5. Validation rules (Zod)

All Zod schemas live in `lib/validators/*.ts`. The runtime check is the
single source of truth; the TypeScript types are derived via `z.infer`.

### 5.1 Auth

```ts
export const SignupReq = z.object({
  email:    z.string().email().max(254).toLowerCase().trim(),
  password: z.string().min(12).max(200),  // 12+ chars per D-05
  name:     z.string().min(1).max(80).trim(),
  timezone: z.string().refine(isIanaTimezone, "IANA timezone required"),
});

export const LoginReq = z.object({
  email:    z.string().email().max(254).toLowerCase().trim(),
  password: z.string().min(1).max(200),
});

export const ResetConfirmReq = z.object({
  token:       z.string().min(20).max(200),
  newPassword: z.string().min(12).max(200),
});

export const DeleteAccountReq = z.object({
  password: z.string().min(1).max(200),
  confirm:  z.literal("DELETE"),
});
```

### 5.2 Course

```ts
export const CreateCourseReq = z.object({
  name:     z.string().min(1).max(120).trim(),
  code:     z.string().max(24).trim().optional(),
  term:     z.string().max(32).trim().optional(),
  color:    z.string().regex(/^#[0-9A-Fa-f]{6}$/).default("#6B7280"),
  notes:    z.string().max(2000).optional(),
  position: z.number().int().min(0).max(10_000).optional(),
});
export const UpdateCourseReq = CreateCourseReq.partial();
```

### 5.3 Assignment

```ts
const IsoWithOffset = z.string().datetime({ offset: true });

export const CreateAssignmentReq = z.object({
  courseId:    z.string().min(20).max(40),  // ULID
  title:       z.string().min(1).max(160).trim(),
  description: z.string().max(20_000).optional(),
  dueAt:       IsoWithOffset,
  timezone:    z.string().refine(isIanaTimezone),
  status:      z.enum(["todo", "doing", "done"]).default("todo"),
  priority:    z.enum(["low", "med", "high"]).default("med"),
  position:    z.number().int().min(0).max(10_000).optional(),
}).superRefine((val, ctx) => {
  // The user's TZ at request time determines the wall-clock semantics.
  // We accept past dates (a student may record something overdue),
  // but the date must be valid in the named TZ.
  const parsed = new Date(val.dueAt);
  if (Number.isNaN(parsed.getTime())) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["dueAt"], message: "Invalid ISO-8601 date" });
  }
  // The TZ must match the user's stored timezone (locks the wall clock).
  if (val.timezone !== session.user.timezone) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["timezone"], message: "Timezone must match your account timezone" });
  }
});
```

- `dueAt` accepts past *or* future — the requirement was future-or-past
  in the user's timezone. We store UTC; the timezone string is stored
  alongside so re-renders are unambiguous.
- `timezone` must equal the session user's timezone. The signup flow
  sets the user's `timezone`; it is *not* silently mutated (see §8).

### 5.4 Checklist

```ts
export const CreateChecklistReq = z.object({
  text:     z.string().min(1).max(280).trim(),
  position: z.number().int().min(0).max(10_000).optional(),
});
export const UpdateChecklistReq = z.object({
  text:     z.string().min(1).max(280).trim().optional(),
  done:     z.boolean().optional(),
  position: z.number().int().min(0).max(10_000).optional(),
});
```

### 5.5 Note

```ts
const MAX_BODY_BYTES = 1_048_576; // 1 MB

export const CreateNoteReq = z.object({
  title:        z.string().min(1).max(200).trim().default("Untitled"),
  body:         z.string().max(MAX_BODY_BYTES).default(""),
  courseId:     z.string().min(20).max(40).optional(),
  assignmentId: z.string().min(20).max(40).optional(),
}).superRefine((val, ctx) => {
  if (Buffer.byteLength(val.body, "utf8") > MAX_BODY_BYTES) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["body"], message: "Note body must be ≤ 1 MB" });
  }
});

export const UpdateNoteReq = z.object({
  title:        z.string().min(1).max(200).trim().optional(),
  body:         z.string().max(MAX_BODY_BYTES).optional(),
  courseId:     z.string().min(20).max(40).nullable().optional(),
  assignmentId: z.string().min(20).max(40).nullable().optional(),
  version:      z.number().int().min(1),         // required, optimistic
}).superRefine((val, ctx) => {
  if (val.body != null && Buffer.byteLength(val.body, "utf8") > MAX_BODY_BYTES) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["body"], message: "Note body must be ≤ 1 MB" });
  }
});
```

`MAX_BODY_BYTES = 1_048_576` enforces the **1 MB body** cap from the task
brief; both `body` and the resulting `bodyBytes` column are checked.

### 5.6 Attachment upload

```ts
const ALLOWED_MIMES = new Set([
  "application/pdf",
  "image/png",
  "image/jpeg",
  "text/plain",
  "text/markdown",
]);
const MAX_BYTES = 10 * 1024 * 1024;

// Validated in the route handler because multipart bodies are streamed.
// The Zod schema below is for the surrounding metadata (file name etc.).
export const AttachmentMetaReq = z.object({
  fileName: z.string().min(1).max(255),
  mime:     z.string().refine((m) => ALLOWED_MIMES.has(m), "Unsupported mime"),
  sizeBytes: z.number().int().min(1).max(MAX_BYTES),
});
```

### 5.7 Search

```ts
export const SearchReq = z.object({
  q:      z.string().min(1).max(200).trim(),
  type:   z.array(z.enum(["note", "assignment", "course"])).optional(),
  cursor: z.string().max(500).optional(),
  limit:  z.number().int().min(1).max(200).default(50),
});
```

### 5.8 Artifact

```ts
export const ArtifactTitleReq = z.string().min(1).max(120).trim();

export const CreateCapabilityRunReq = z.object({
  inputRefType: z.enum(["note", "assignment"]).optional(),
  inputRefId:   z.string().min(20).max(40).optional(),
  parameters:   z.unknown(),  // narrowed by the per-capability Zod schema
  title:        ArtifactTitleReq.optional(),
}).refine(
  (v) => (v.inputRefType == null) === (v.inputRefId == null),
  { message: "inputRefType and inputRefId must be set together" },
);
```

### 5.9 Agents

```ts
export const SummarizeReq = z.object({ noteId: z.string().min(20).max(40) });

export const BreakdownReq = z.object({ assignmentId: z.string().min(20).max(40) });

export const CreateAgentReq = z.object({
  request:    z.string().min(1).max(600).trim(),
  format:     z.string().min(1).max(16),  // validated against the registry
  noteId:     z.string().min(20).max(40).optional(),
  parameters: z.unknown().optional(),
});
```

### 5.10 Audit log

```ts
export const AuditLogQueryReq = z.object({
  from:       z.string().datetime({ offset: true }).optional(),
  to:         z.string().datetime({ offset: true }).optional(),
  action:     z.string().max(80).optional(),
  targetType: z.string().max(40).optional(),
  targetId:   z.string().min(20).max(40).optional(),
  cursor:     z.string().max(500).optional(),
  limit:      z.number().int().min(1).max(200).default(50),
});
```

---

## 6. Authorization rules (row × role × action → allow/deny)

The three roles in v1:

- **owner** — a logged-in user acting on their own resources.
- **system** — the worker process (BullMQ consumer, restore drill,
  purge sweeper). Identified by an `X-Cogstone-System` header carrying
  a short-lived shared secret (rotated by Fly.io secrets). The header
  is checked at the request entry and the request is bound to a
  synthetic `User { id: "system", role: "system" }`.
- **none** — anonymous (signup, login, reset confirm, health).

| Resource | Action | owner | system | none | Notes |
| --- | --- | --- | --- | --- | --- |
| `users`             | `create`             | allow (own row) | deny           | allow (signup) | Email uniqueness enforced. |
| `users`             | `read.self`          | allow           | deny           | deny           | Only `/api/auth/me`. |
| `users`             | `read.other`         | deny            | deny           | deny           | No admin role. |
| `users`             | `update.self`        | allow (own row) | deny           | deny           | Timezone editable from settings (audit-logged). |
| `users`             | `delete.self`        | allow (own row) | deny           | deny           | Soft delete; 30-day grace. |
| `users`             | `purge`              | deny            | allow (after grace) | deny      | Nightly sweep only. |
| `sessions`          | `create`             | allow           | deny           | allow (login)  | Lucia session row. |
| `sessions`          | `read`               | allow (own)     | deny           | deny           | `session.userId == me`. |
| `sessions`          | `delete`             | allow (own)     | deny           | deny           | Logout deletes own. |
| `password_resets`   | `create`             | deny            | allow (system-on-behalf) | allow (request) | Request writes a row. |
| `password_resets`   | `use`                | deny            | deny           | allow (confirm) | Token is the proof. |
| `courses`           | `create`             | allow           | deny           | deny           | `ownerId = me`. |
| `courses`           | `read`               | allow (own)     | allow (any)    | deny           | System reads for search reindex. |
| `courses`           | `update`             | allow (own)     | deny           | deny           | |
| `courses`           | `delete`             | allow (own)     | deny           | deny           | Soft delete. |
| `assignments`       | `create`             | allow (own course) | deny        | deny           | `courseId` must belong to `me`. |
| `assignments`       | `read`               | allow (own)     | allow (any)    | deny           | |
| `assignments`       | `update`             | allow (own)     | deny           | deny           | |
| `assignments`       | `delete`             | allow (own)     | deny           | deny           | Soft delete. |
| `checklist_items`   | `create/update/delete` | allow (own assignment) | deny   | deny           | Verified by `assignment.ownerId`. |
| `notes`             | `create`             | allow (own course) | deny        | deny           | `courseId` (if set) must belong to `me`. |
| `notes`             | `read`               | allow (own)     | allow (any)    | deny           | |
| `notes`             | `update`             | allow (own)     | allow (autosave during AI summary) | deny | System writes only via `agent.summarize`. |
| `notes`             | `delete`             | allow (own)     | deny           | deny           | |
| `attachments`       | `create`             | allow (own note) | deny          | deny           | One per note (unique). |
| `attachments`       | `read`               | allow (own)     | allow (during restore) | deny  | |
| `attachments`       | `delete`             | allow (own)     | deny           | deny           | Deletes blob. |
| `artifacts`         | `create`             | deny            | allow (worker writes) | deny | User triggers via `/api/agents/create` or `/api/capabilities/{id}/run`; the *row* is written by the worker under `actor=system`. |
| `artifacts`         | `read`               | allow (own)     | allow (any)    | deny           | |
| `artifacts`         | `delete`             | allow (own)     | deny           | deny           | |
| `agent_runs`        | `create`             | deny            | allow          | deny           | The router writes the row. |
| `agent_runs`        | `read`               | allow (own)     | allow (any)    | deny           | |
| `capability_runs`   | `create`             | deny            | allow          | deny           | The worker writes the row. |
| `capability_runs`   | `read`               | allow (own)     | allow (any)    | deny           | |
| `audit_logs`        | `create`             | deny            | allow          | deny           | The app writes the row; the actor is recorded in the row. |
| `audit_logs`        | `read`               | allow (own)     | allow (any)    | deny           | **Self only** — no admin view in v1. |
| `audit_logs`        | `update/delete`      | deny            | deny           | deny           | Append-only. |

**Enforcement point:** every route handler calls a `requireAuth({ role,
resource, action, resourceId? })` helper. The helper:

1. Checks the session cookie → derives `session.userId` and `session.role`.
2. Resolves the resource by `id` (if provided).
3. Verifies `resource.ownerId == session.userId` for `owner` actions.
4. For `system` actions, verifies the `X-Cogstone-System` header and
   binds the request to a synthetic `session.userId = "system"`.
5. Throws a `CogstoneError({ status: 403, code: "E_FORBIDDEN" })` on
   mismatch, with no extra detail in the response body (to avoid
   leaking which guard failed).

**IDOR release gate:** `06_TESTING_AND_RELEASE.md §5` lists the
adversarial test that attempts to read and mutate another user's
resources across every endpoint. A single success is a release
blocker.

---

## 7. Tenant isolation

**Rule.** Every read and write that touches a user-owned table must
either:

- (a) be issued through a repository method that takes `ownerId` and
  injects it as a SQL filter (`WHERE owner_id = $1`), **or**
- (b) be a system query that explicitly opts in (and is allowed per the
  table in §6).

There is no third option. A direct `prisma.course.findUnique({ where: { id } })`
call is **forbidden** anywhere outside the repository layer.

### 7.1 Repository contract

```ts
// lib/repo/courses.ts (signature only)
export const courses = {
  list(ownerId: ULID, q: ListQuery): Promise<Page<Course>>,
  get(ownerId: ULID, id: ULID): Promise<Course | null>,
  create(ownerId: ULID, data: CreateCourseInput): Promise<Course>,
  update(ownerId: ULID, id: ULID, data: UpdateCourseInput): Promise<Course>,
  delete(ownerId: ULID, id: ULID): Promise<void>,
  reorder(ownerId: ULID, orderedIds: ULID[]): Promise<void>,
};
```

`ownerId` is **mandatory** in every method. A method that doesn't take
it is a code smell and is rejected in review.

### 7.2 Lint / grep enforcement

The repo ships a CI check `scripts/check-tenant-isolation.sh` that
fails the build on any of the following patterns:

```bash
# 1. Direct prisma.<model>.find* / .update* / .delete* in app code (not in lib/repo/).
#    Allow-list: lib/repo/**, prisma/**, tests/fixtures/**.
grep -RnE 'prisma\.(course|assignment|checklistItem|note|attachment|artifact|agentRun|capabilityRun|auditLog)\.(find|update|delete|create|upsert|count|groupBy|aggregate)' \
  --include='*.ts' --include='*.tsx' \
  app lib/validators lib/auth lib/api | \
  grep -v '^lib/repo/' && fail "Direct prisma call outside lib/repo"

# 2. Any SQL string containing one of the owned tables without an "owner_id" filter.
grep -RnE 'FROM (courses|assignments|checklist_items|notes|attachments|artifacts|agent_runs|capability_runs|audit_logs)' \
  --include='*.ts' lib scripts | \
  grep -vE '(owner_id|ownerId)' && fail "SQL query missing owner_id filter"

# 3. Any route handler that imports prisma directly (must import from lib/repo).
grep -RnE "from ['\"].*['\"]\\s*prisma" app lib/api && fail "Route handler imports prisma client directly"
```

The script exits non-zero on any hit. CI uploads the matching lines as
a build artifact. The script is run on every PR; the merge gate is
green CI.

### 7.3 Test-time enforcement

`06_TESTING_AND_RELEASE.md §5` includes an adversarial test that, for
every endpoint, attempts a request as user B against a resource owned
by user A. The test asserts 403/404 (not 200) on every attempt.

---

## 8. Timezone handling

- **`User.timezone`** is an IANA zone string, captured at signup, and
  stored on the user row. The signup form requires the field; the
  client picks it from `Intl.DateTimeFormat().resolvedOptions().timeZone`
  with a manual override.
- **Never silently changed.** Any change is a user action on
  `/settings/timezone` and writes an `audit_logs` row
  (`action = "user.timezone.changed"`, `meta` = `{ from, to }`). The
  change does **not** rewrite any existing `dueAt`; the stored
  `assignment.timezone` column preserves the wall-clock intent of the
  original entry. (The UI shows a banner: "Times below are shown in
  your new timezone. Existing entries were not converted.")
- **DB storage:** every timestamp is `timestamptz` (UTC). Every API
  input/output uses ISO-8601 with offset (e.g. `2026-10-26T18:00:00-04:00`).
  The Zod schemas use `z.string().datetime({ offset: true })`.
- **Rendering:** the home, upcoming, and calendar views render in the
  user's `timezone`. The server pre-buckets dates in the user's TZ and
  returns `YYYY-MM-DD` keys for the day buckets (see §4.7).
- **Library:** `date-fns-tz` for IANA-aware arithmetic; `luxon` is
  acceptable as a substitute if added consistently. No `Date` math
  without a TZ argument in app code outside of presentation.

---

## 9. Concurrent edit handling

**Policy (v1):** optimistic concurrency on `Note` only. Other resources
last-write-wins (the audit log makes regressions visible).

### 9.1 Note version semantics

- `Note.version` is an `Int` that starts at `1` on create and is
  incremented by exactly `1` on every successful `PATCH /api/notes/{id}`.
- The client sends the version it last saw in the response. The server
  reads the current row inside a transaction:

  ```sql
  SELECT id, version, body, title FROM notes
   WHERE id = $1 AND owner_id = $2 AND deleted_at IS NULL
   FOR UPDATE;
  ```

  If the read `version` ≠ the client's `version`, the server returns
  `409 E_STALE` with the server's current `body` and `version` so the
  client can resolve. The DB row is not changed.

- If the versions match, the server applies the update, sets
  `version = version + 1`, `lastSavedAt = now()`, and returns the new
  row. The audit log gets an `audit_logs` row (the volume of writes
  means the audit log is *batched*: a 30-second window of edits to the
  same note collapses to one `note.update` entry with a `count` meta
  field; the per-row `AgentRun` table is the fine-grained record).

### 9.2 Stale-write warning

When a client receives `409 E_STALE`, the UI shows a non-blocking
banner: *"This note was changed elsewhere. Reload to see the latest
version, or copy your edits to the clipboard before reloading."* The
client never silently overwrites. The banner is in the tone spec
(calm, second-person, no exclamation marks).

### 9.3 Autosave specifics

- The autosave endpoint (`PATCH /api/notes/{id}`) is the only writer
  in normal use.
- The client caps autosave at one in-flight request at a time; older
  responses are discarded silently.
- A server-side 409 surfaces as a *stale* banner, not an error toast.

### 9.4 Future-work note (v1.1)

Yjs / CRDT is the v1.1 plan. The `version` column is the v1 lever; the
data model is forward-compatible (adding `Note.yjsState Bytes?` is a
non-breaking migration in v1.1).

---

## 10. Backup and restore

### 10.1 Nightly `pg_dump`

- **What:** full logical backup of the primary Postgres database,
  compressed with `zstd`, written to a S3 bucket
  (`s3://cogstone-backups/pg/<YYYY-MM-DD>.sql.zst`).
- **When:** every night at `03:15 UTC` (off-peak; tolerates ±30 min).
- **How:** a Fly.io scheduled job runs
  `pg_dump --no-owner --no-privileges --format=custom | zstd -19 | aws s3 cp - s3://...`.
- **Retention:** 14 days (NFR-9). Older backups are deleted by an S3
  lifecycle rule (`Expiry: 14 days`).
- **Blobs:** S3 blobs are versioned and the bucket itself has its own
  lifecycle (90 days, then Glacier; per the storage cost model in
  `01_PRD.md §6 NFR-9`).

### 10.2 Weekly restore drill

- **What:** every Sunday at `04:00 UTC`, a CI job spins up a throwaway
  Postgres on Fly.io, downloads the previous night's dump, runs
  `pg_restore`, then runs a contract test that compares row counts and
  sample rows to the source DB.
- **Where:** `tests/backup/restore-drill.test.ts`. The script is also
  runnable locally against a Docker Postgres for the engineer's
  pre-merge check.
- **Pass criteria:** row counts match within 0.1% (the dump is a
  snapshot, not a sync), all FK constraints pass on restore, and the
  contract test can read every Artifact's blob from S3.
- **Failure:** an alert goes to Sentry; the on-call (Mavis, then
  owner) has until Monday morning to investigate before the next
  nightly backup.

### 10.3 Point-in-time notes

- `pg_dump` is a snapshot, not PITR. For a PITR-lite guarantee, the
  nightly job is paired with Postgres's `wal_level=replica` and a
  24-hour WAL archive on a separate Fly.io volume. PITR is **out of
  scope for v1** but the WAL archive is enabled so we can flip the
  switch in v1.1.

### 10.4 User-initiated export (separate from backups)

User-initiated JSON/ZIP export (see §4.11) is **not** a backup. It is
the user's right to their data and runs on demand. The nightly backup
exists to recover the service; user exports exist to recover the user.

---

## 11. Pagination

All list endpoints use **cursor pagination** with a stable, opaque
cursor. No `offset`/`page` params in the public API.

### 11.1 Cursor shape

`<base64url(rank:lastId)>` for ranked endpoints (search), or
`<base64url(createdAt:lastId)>` for time-ordered endpoints. The cursor
is treated as opaque by clients; the server validates length and
decodes.

### 11.2 Defaults and limits

- **Default `limit`:** 50.
- **Max `limit`:** 200.
- The Zod schema clamps `limit` at 200 (see §5.7, §5.10). An explicit
  `limit` over 200 returns 422.

### 11.3 Response shape

```ts
type Page<T> = {
  items: T[];
  nextCursor: string | null;
};
```

- `nextCursor: null` means "no more pages."
- An empty page returns `items: []` and `nextCursor: null` (not 404).

### 11.4 Endpoints

Every list endpoint in §4 paginates: courses, assignments, notes,
artifacts, search, audit log, agent runs (self-history in v1.1),
capability runs (self-history in v1.1). The only exception is the
upcoming endpoint, which is bounded by a date range and is not
paginated.

---

## 12. Cross-references

- **Artifact (entity) ↔ `13_ARTIFACT_GENERATION.md`.** The `Artifact`
  row (§2.9) is the *output record*; the format set
  (`md, html, pdf, docx, pptx, xlsx, csv, json, ipynb, py, js, ts, sql,
  zip, mermaid-svg`) is defined in `13 §3`. The `Artifact.title`
  validation (1..120 chars) is defined in `13 §6` and re-stated in
  §5.8 of this doc. The `status: "ready" | "error"` field is the
  contract for `13 §10` ("validate, never execute" for notebooks;
  readiness is signaled by `status = "ready"` and a non-null
  `blobKey`).
- **CapabilityRun (entity) ↔ `14_PLUGIN_AND_CAPABILITY_SYSTEM.md`.**
  The `CapabilityRun` row (§2.11) is the *execution record* for the
  in-process `CapabilityRegistry` described in `14 §4`. The
  `capabilityId` column matches the registry's `id` exactly
  (`docx, pdf, mermaid, notebook, zip, ...`). The status enum
  (`queued, running, ready, error`) is the contract for `14 §7` (run
  lifecycle).
- **Authorization ↔ `05_SECURITY_PRIVACY_ACCESSIBILITY.md`.** The
  row × role × action table (§6) is the *implementation surface* of
  the threat-model permissions described in `05 §3` (IDOR, ownership
  bypass, system impersonation). The CI grep in §7.2 is the
  *enforcement* that `05 §3` requires.
- **Test surface ↔ `06_TESTING_AND_RELEASE.md`.** The adversarial
  cross-tenant test referenced in §7.3 and the optimistic-concurrency
  test for `Note` referenced in §9 are the *data-layer* half of the
  test matrix in `06 §5`. The restore drill in §10.2 is the *infra*
  half of `06 §7` (release checklist).
- **Routes referenced by `02_USER_JOURNEYS_AND_UX.md`.** Every URL
  mentioned in the UX flow doc is one of the routes in §4. Specifically
  the home dashboard consumes `/api/upcoming?range=week`, the note
  editor consumes `PATCH /api/notes/{id}`, and the "Create…" affordance
  consumes `POST /api/agents/create`.
- **Time semantics ↔ `03_ARCHITECTURE.md`.** The "timestamptz in DB,
  render in IANA TZ on client" rule (§8) is the *data* half of the
  presentation rule stated in `03 §6`.

**Deviations and assumptions called out:**

- **Assumption (confidence: high):** the P0 format set listed in §4.8
  matches D-16 and `13 §3`. If `13 §3` adds or removes a format, the
  `Artifact.format` column accepts any short string up to 16 chars
  (Zod-clamped), so a late change is non-breaking at the DB level.
- **Assumption (confidence: medium):** the capability registry IDs in
  `CapabilityRun.capabilityId` are the same as the public
  `/api/capabilities` IDs. `14 §4` is the canonical list.
- **Assumption (confidence: high):** the three agents in `00 §5`
  (Summarizer, Breakdown, Creator) are the only `agentType` values
  used in v1. New agents in v1.1 will add a column to a Zod enum,
  not a new table.

---

**Word count (this document):** ~6,800 words. Within the 12,000-word
budget. End of `04_DATA_MODEL_AND_API.md`.
