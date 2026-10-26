import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Download,
  Eye,
  Paperclip,
  Pencil,
  RotateCcw,
  Save,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { MarkdownView } from "../components/MarkdownView";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import {
  ApiError,
  api,
  inlineAttachmentUrl,
  uploadAttachment,
  type Attachment,
  type Course,
  type Note,
} from "../lib/api";
import { formatBytes, formatRelative } from "../lib/utils";

type SaveStatus = "saved" | "dirty" | "saving" | "error" | "offline" | "conflict";

interface LocalDraft {
  title: string;
  body: string;
  courseId: string;
  assignmentId: string;
  lectureTitle: string;
  tags: string[];
  version: number;
  savedAt: string;
}

function draftKey(noteId: string): string {
  return `kivora:note-draft:${noteId}`;
}

function readDraft(noteId: string): LocalDraft | null {
  try {
    const raw = localStorage.getItem(draftKey(noteId));
    return raw ? (JSON.parse(raw) as LocalDraft) : null;
  } catch {
    return null;
  }
}

function TextAttachmentPreview({ attachment }: { attachment: Attachment }) {
  const content = useQuery({
    queryKey: ["attachment-preview", attachment.id],
    queryFn: async () => {
      const response = await fetch(inlineAttachmentUrl(attachment));
      if (!response.ok) throw new Error("Could not load the text preview");
      return (await response.text()).slice(0, 20_000);
    },
    retry: false,
    staleTime: Infinity,
  });

  if (content.isPending) {
    return (
      <p className="flex items-center gap-2 py-2 text-xs text-ink-3">
        <Spinner /> Loading preview…
      </p>
    );
  }
  if (content.isError) {
    return (
      <p className="py-2 text-xs text-ink-3">
        This file could not be previewed. Download it to view.
      </p>
    );
  }
  if (attachment.mime === "text/markdown") {
    return (
      <div className="max-h-none py-2">
        <MarkdownView>{content.data}</MarkdownView>
      </div>
    );
  }
  return (
    <pre className="whitespace-pre-wrap break-words py-2 text-[13px] leading-6 text-ink-2">
      {content.data}
    </pre>
  );
}

export default function NoteEditorPage() {
  const { id } = useParams<{ id: string }>();
  const note = useQuery({
    queryKey: ["note", id],
    queryFn: () => api.note(id ?? ""),
    enabled: Boolean(id),
  });
  const courses = useQuery({ queryKey: ["courses"], queryFn: api.courses });
  const config = useQuery({ queryKey: ["config"], queryFn: api.config });

  if (note.isPending) {
    return (
      <div className="flex items-center gap-2 py-10 text-sm text-ink-3">
        <Spinner /> Loading note…
      </div>
    );
  }

  if (note.isError) {
    return (
      <div className="space-y-4">
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {note.error.message}
        </p>
        <Link to="/notes">
          <Button variant="secondary">
            <ArrowLeft className="h-4 w-4" />
            Back to notes
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <NoteEditor
      key={note.data.id}
      note={note.data}
      courses={courses.data ?? []}
      timezone={config.data?.timezone ?? "UTC"}
      aiEnabled={Boolean(config.data?.ai.enabled)}
    />
  );
}

function NoteEditor({
  note,
  courses,
  timezone,
  aiEnabled,
}: {
  note: Note;
  courses: Course[];
  timezone: string;
  aiEnabled: boolean;
}) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const [title, setTitle] = useState(note.title);
  const [body, setBody] = useState(note.body);
  const [version, setVersion] = useState(note.version);
  const [courseId, setCourseId] = useState(note.course_id ?? "");
  const [assignmentId, setAssignmentId] = useState(note.assignment_id ?? "");
  const [lectureTitle, setLectureTitle] = useState(note.lecture_title ?? "");
  const [tags, setTags] = useState<string[]>(note.tags ?? []);
  const [tagInput, setTagInput] = useState("");
  const [lastSavedAt, setLastSavedAt] = useState(note.last_saved_at);
  const [status, setStatus] = useState<SaveStatus>("saved");
  const [dirty, setDirty] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [conflict, setConflict] = useState<{
    serverVersion: number;
    serverBody: string;
  } | null>(null);
  const [draft, setDraft] = useState<LocalDraft | null>(() =>
    readDraft(note.id),
  );
  const [preview, setPreview] = useState(false);
  const [attachments, setAttachments] = useState<Attachment[]>(
    note.attachments?.length
      ? note.attachments
      : note.attachment
        ? [note.attachment]
        : [],
  );
  const [summary, setSummary] = useState(note.summary);
  const [summaryStale, setSummaryStale] = useState(note.summary_stale);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const savingRef = useRef(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const assignments = useQuery({
    queryKey: ["assignments", { course_id: courseId }],
    queryFn: () => api.assignments({ course_id: courseId }),
    enabled: Boolean(courseId),
  });
  const summaryHistory = useQuery({
    queryKey: ["note-summaries", note.id],
    queryFn: () => api.noteSummaries(note.id),
    enabled: Boolean(note.summary),
  });

  const save = useCallback(async () => {
    if (savingRef.current) return;
    savingRef.current = true;
    const snapshot = { title, body, courseId, assignmentId, lectureTitle, tags };
    setStatus("saving");
    try {
      const updated = await api.updateNote(note.id, {
        title: title.trim() || "Untitled",
        body,
        course_id: courseId || null,
        assignment_id: assignmentId || null,
        lecture_title: lectureTitle || null,
        tags,
        version,
      });
      const unchanged =
        title === snapshot.title &&
        body === snapshot.body &&
        courseId === snapshot.courseId &&
        assignmentId === snapshot.assignmentId &&
        lectureTitle === snapshot.lectureTitle &&
        tags.join("\u0000") === snapshot.tags.join("\u0000");
      setVersion(updated.version);
      setLastSavedAt(updated.last_saved_at);
      setSummary(updated.summary);
      setSummaryStale(updated.summary_stale);
      setTags(updated.tags);
      setConflict(null);
      setErrorMessage("");
      queryClient.setQueryData(["note", note.id], updated);
      void queryClient.invalidateQueries({ queryKey: ["notes"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      if (unchanged) {
        setDirty(false);
        setStatus("saved");
        setDraft(null);
        localStorage.removeItem(draftKey(note.id));
      } else {
        setDirty(true);
        setStatus("dirty");
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        const detail = (error.detail ?? {}) as {
          server_version?: number;
          server_body?: string;
        };
        setConflict({
          serverVersion: detail.server_version ?? version,
          serverBody: detail.server_body ?? "",
        });
        setStatus("conflict");
      } else if (!navigator.onLine) {
        setStatus("offline");
      } else {
        setStatus("error");
        setErrorMessage(
          error instanceof Error ? error.message : "Could not save the note",
        );
      }
      localStorage.setItem(
        draftKey(note.id),
        JSON.stringify({
          title,
          body,
          courseId,
          assignmentId,
          lectureTitle,
          version,
          savedAt: new Date().toISOString(),
        }),
      );
    } finally {
      savingRef.current = false;
    }
  }, [
    assignmentId,
    lectureTitle,
    body,
    courseId,
    note.id,
    queryClient,
    tags,
    title,
    version,
  ]);

  useEffect(() => {
    if (!dirty) return;
    const timer = window.setTimeout(() => {
      void save();
    }, 800);
    return () => window.clearTimeout(timer);
  }, [body, courseId, assignmentId, lectureTitle, dirty, save, tags, title]);

  useEffect(() => {
    const handler = () => {
      if (dirty) void save();
    };
    window.addEventListener("online", handler);
    return () => window.removeEventListener("online", handler);
  }, [dirty, save]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        void save();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [save]);

  useEffect(() => {
    if (!dirty) return;
    const handler = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [dirty]);

  function persistDraft(overrides: Partial<LocalDraft> = {}) {
    const value: LocalDraft = {
      title,
      body,
      courseId,
      assignmentId,
      lectureTitle,
      tags,
      version,
      savedAt: new Date().toISOString(),
      ...overrides,
    };
    localStorage.setItem(draftKey(note.id), JSON.stringify(value));
  }

  function markChanged(overrides: Partial<LocalDraft> = {}) {
    setDirty(true);
    setStatus("dirty");
    setErrorMessage("");
    persistDraft(overrides);
  }

  const remove = useMutation({
    mutationFn: () => api.deleteNote(note.id),
    onSuccess: () => {
      setDeleteOpen(false);
      localStorage.removeItem(draftKey(note.id));
      void queryClient.invalidateQueries({ queryKey: ["notes"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Note deleted");
      navigate("/notes");
    },
    onError: (error: Error) =>
      toast.error("Could not delete the note", {
        description: error.message,
      }),
  });

  const upload = useMutation({
    mutationFn: (file: File) => uploadAttachment(note.id, file),
    onSuccess: (result) => {
      setAttachments((current) =>
        current.some((item) => item.id === result.id)
          ? current
          : [...current, result],
      );
      void queryClient.invalidateQueries({ queryKey: ["note", note.id] });
      toast.success("Attachment added");
    },
    onError: (error: Error) =>
      toast.error("Could not attach the file", {
        description: error.message,
      }),
  });

  const removeAttachment = useMutation({
    mutationFn: (attachmentId: string) => api.deleteAttachment(attachmentId),
    onSuccess: (_result, attachmentId) => {
      setAttachments((current) =>
        current.filter((item) => item.id !== attachmentId),
      );
      void queryClient.invalidateQueries({ queryKey: ["note", note.id] });
      toast.success("Attachment removed");
    },
    onError: (error: Error) =>
      toast.error("Could not remove the attachment", {
        description: error.message,
      }),
  });

  const summarize = useMutation({
    mutationFn: () => api.summarizeNote(note.id),
    onSuccess: (result) => {
      setSummary(result.summary);
      setSummaryStale(false);
      setVersion(result.note_version);
      queryClient.setQueryData<Note>(["note", note.id], (current) =>
        current
          ? {
              ...current,
              summary: result.summary,
              summary_stale: false,
              summary_version: result.note_version,
              version: result.note_version,
            }
          : current,
      );
      void queryClient.invalidateQueries({
        queryKey: ["note-summaries", note.id],
      });
      void queryClient.invalidateQueries({ queryKey: ["notes"] });
      toast.success("Summary added");
    },
    onError: (error: Error) =>
      toast.error("Could not summarize the note", {
        description: error.message,
      }),
  });

  const reloadSaved = useMutation({
    mutationFn: () => api.note(note.id),
    onSuccess: (fresh) => {
      setTitle(fresh.title);
      setBody(fresh.body);
      setVersion(fresh.version);
      setCourseId(fresh.course_id ?? "");
      setAssignmentId(fresh.assignment_id ?? "");
      setLectureTitle(fresh.lecture_title ?? "");
      setTags(fresh.tags);
      setAttachments(
        fresh.attachments?.length
          ? fresh.attachments
          : fresh.attachment
            ? [fresh.attachment]
            : [],
      );
      setSummary(fresh.summary);
      setSummaryStale(fresh.summary_stale);
      setLastSavedAt(fresh.last_saved_at);
      setDirty(false);
      setStatus("saved");
      setConflict(null);
      setErrorMessage("");
      setDraft(null);
      localStorage.removeItem(draftKey(note.id));
      queryClient.setQueryData(["note", note.id], fresh);
    },
    onError: (error: Error) =>
      toast.error("Could not reload the note", {
        description: error.message,
      }),
  });

  const draftDiffers =
    draft !== null &&
    (draft.title !== note.title ||
      draft.body !== note.body ||
      draft.courseId !== (note.course_id ?? "") ||
      draft.assignmentId !== (note.assignment_id ?? "") ||
      (draft.lectureTitle ?? "") !== (note.lecture_title ?? "") ||
      (draft.tags ?? []).join("\u0000") !== (note.tags ?? []).join("\u0000"));

  const statusMeta = {
    saved: {
      label: `Saved ${formatRelative(lastSavedAt)}`,
      className: "text-success",
    },
    dirty: { label: "Unsaved changes", className: "text-ink-2" },
    saving: { label: "Saving…", className: "text-accent" },
    error: { label: "Save failed — retry", className: "text-danger" },
    offline: { label: "Offline — saved locally", className: "text-warn" },
    conflict: { label: "Changed elsewhere", className: "text-warn" },
  }[status];

  const wordCount = body.trim()
    ? body.trim().split(/\s+/).filter(Boolean).length
    : 0;
  const bodyBytes = new TextEncoder().encode(body).length;

  function commitTags(next: string[]) {
    setTags(next);
    markChanged({ tags: next });
  }

  function addTag() {
    const cleaned = tagInput.trim().replace(/^#/, "").trim();
    if (!cleaned) return;
    if (tags.length >= 8) {
      toast.error("A note can have at most 8 tags");
      return;
    }
    if (tags.some((tag) => tag.toLowerCase() === cleaned.toLowerCase())) {
      setTagInput("");
      return;
    }
    commitTags([...tags, cleaned.slice(0, 24)]);
    setTagInput("");
  }

  function removeTag(tag: string) {
    commitTags(tags.filter((item) => item !== tag));
  }

  function restoreDraft() {
    if (!draft) return;
    setTitle(draft.title);
    setBody(draft.body);
    setCourseId(draft.courseId);
    setAssignmentId(draft.assignmentId);
    setLectureTitle(draft.lectureTitle ?? "");
    setTags(draft.tags ?? []);
    setVersion(draft.version);
    setDraft(null);
    setDirty(true);
    setStatus("dirty");
  }

  function discardDraft() {
    localStorage.removeItem(draftKey(note.id));
    setDraft(null);
  }

  return (
    <div className="space-y-6">
      <Link
        to="/notes"
        className="inline-flex items-center gap-1 text-sm text-ink-3 hover:text-ink-1"
      >
        <ArrowLeft className="h-4 w-4" />
        Notes
      </Link>

      <section className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-start sm:justify-between">
        <div className="min-w-0 flex-1">
          <label htmlFor="note-title" className="sr-only">
            Note title
          </label>
          <input
            id="note-title"
            value={title}
            onChange={(event) => {
              setTitle(event.target.value);
              markChanged({ title: event.target.value });
            }}
            placeholder="Untitled note"
            maxLength={200}
            className="w-full border-0 bg-transparent text-[26px] font-semibold leading-tight tracking-[-0.025em] text-ink-1 placeholder:text-ink-3 focus:outline-none"
          />
          <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-3">
            <span>{wordCount} words</span>
            <span>Last saved {formatRelative(lastSavedAt)}</span>
            {bodyBytes > 0 ? <span>{formatBytes(bodyBytes)}</span> : null}
          </div>
        </div>
        <div className="flex flex-wrap gap-2 sm:justify-end">
          <Button
            variant="secondary"
            onClick={() => void save()}
            disabled={status === "saving" || (!dirty && status === "saved")}
          >
            {status === "saving" ? <Spinner /> : <Save className="h-4 w-4" />}
            Save
          </Button>
          {aiEnabled ? (
            <Button
              variant="secondary"
              onClick={() => summarize.mutate()}
              disabled={
                summarize.isPending ||
                status === "saving" ||
                dirty ||
                !body.trim()
              }
              title={
                dirty
                  ? "Wait for autosave before summarizing."
                  : "Turn this note into three bullets"
              }
            >
              {summarize.isPending ? (
                <Spinner />
              ) : (
                <Sparkles className="h-4 w-4" />
              )}
              Summarize
            </Button>
          ) : null}
          <Button
            variant="ghost"
            onClick={() => setDeleteOpen(true)}
            disabled={remove.isPending}
          >
            <Trash2 className="h-4 w-4" />
            Delete
          </Button>
        </div>
      </section>

      <ConfirmDialog
        open={deleteOpen}
        title={`Delete “${note.title}”?`}
        description="The note and all of its attachments will be removed. This cannot be undone. Type the note title to confirm."
        confirmText={note.title}
        busy={remove.isPending}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={() => remove.mutate()}
      />

      <div className="flex flex-wrap items-center gap-2">
        <Select
          aria-label="Course"
          value={courseId}
          onChange={(event) => {
            const value = event.target.value;
            setCourseId(value);
            setAssignmentId("");
            markChanged({ courseId: value, assignmentId: "" });
          }}
          className="w-auto min-w-44"
        >
          <option value="">No course</option>
          {courses.map((course) => (
            <option key={course.id} value={course.id}>
              {course.name}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Assignment"
          value={assignmentId}
          onChange={(event) => {
            const value = event.target.value;
            setAssignmentId(value);
            markChanged({ assignmentId: value });
          }}
          disabled={!courseId}
          className="w-auto min-w-44"
        >
          <option value="">No assignment</option>
          {assignments.data?.map((assignment) => (
            <option key={assignment.id} value={assignment.id}>
              {assignment.title}
            </option>
          ))}
        </Select>
        <Input
          aria-label="Lecture or topic"
          value={lectureTitle}
          onChange={(event) => {
            const value = event.target.value;
            setLectureTitle(value);
            markChanged({ lectureTitle: value });
          }}
          placeholder="Lecture or topic"
          maxLength={160}
          className="w-48"
        />
        <span className="text-xs text-ink-3">
          Times in {timezone}. Autosave runs after a short pause.
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-3">
          Tags
        </span>
        {tags.map((tag) => (
          <span
            key={tag}
            className="inline-flex items-center gap-1 rounded-md bg-accent-soft px-2 py-1 text-xs font-medium text-accent"
          >
            #{tag}
            <button
              type="button"
              aria-label={`Remove tag ${tag}`}
              onClick={() => removeTag(tag)}
              className="rounded p-0.5 hover:bg-accent/10"
            >
              ×
            </button>
          </span>
        ))}
        <input
          value={tagInput}
          onChange={(event) => setTagInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === ",") {
              event.preventDefault();
              addTag();
            } else if (event.key === "Backspace" && !tagInput && tags.length) {
              removeTag(tags[tags.length - 1]);
            }
          }}
          onBlur={addTag}
          placeholder="Add a tag"
          aria-label="Add a tag"
          maxLength={24}
          className="h-8 w-28 rounded-md border border-border bg-surface-1 px-2 text-xs text-ink-1 placeholder:text-ink-3 focus:border-accent focus:outline-none"
        />
        <span className="text-[11px] text-ink-3">Up to 8. Press Enter to add.</span>
      </div>

      {draftDiffers ? (
        <div className="rounded-lg bg-warn-soft px-3 py-2.5 text-sm text-warn">
          <p>An unsaved local draft was found for this note.</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" onClick={restoreDraft}>
              Restore draft
            </Button>
            <Button variant="ghost" size="sm" onClick={discardDraft}>
              Discard
            </Button>
          </div>
        </div>
      ) : null}

      {conflict ? (
        <div className="rounded-lg bg-warn-soft px-3 py-2.5 text-sm text-warn">
          <p>
            This note changed elsewhere. Your local edits are still here; reload
            the saved version to avoid overwriting both sets of changes.
          </p>
          <Button
            variant="secondary"
            size="sm"
            className="mt-2"
            onClick={() => reloadSaved.mutate()}
            disabled={reloadSaved.isPending}
          >
            {reloadSaved.isPending ? <Spinner /> : null}
            Reload saved version
          </Button>
        </div>
      ) : null}

      {errorMessage ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {errorMessage}
        </p>
      ) : null}

      <Card className="overflow-hidden">
        <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-2">
          <div className="flex gap-1">
            <button
              type="button"
              onClick={() => setPreview(false)}
              className={
                preview
                  ? "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-ink-3 hover:bg-surface-2"
                  : "inline-flex items-center gap-1.5 rounded-md bg-accent-soft px-2.5 py-1.5 text-xs font-medium text-accent"
              }
            >
              <Pencil className="h-3.5 w-3.5" />
              Write
            </button>
            <button
              type="button"
              onClick={() => setPreview(true)}
              className={
                preview
                  ? "inline-flex items-center gap-1.5 rounded-md bg-accent-soft px-2.5 py-1.5 text-xs font-medium text-accent"
                  : "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-ink-3 hover:bg-surface-2"
              }
            >
              <Eye className="h-3.5 w-3.5" />
              Preview
            </button>
          </div>
          <span
            aria-live="polite"
            className={`text-xs font-medium ${statusMeta.className}`}
          >
            {statusMeta.label}
          </span>
        </div>

        {preview ? (
          <div className="min-h-[420px] p-5">
            {body.trim() ? (
              <MarkdownView>{body}</MarkdownView>
            ) : (
              <p className="text-sm text-ink-3">Nothing written yet.</p>
            )}
          </div>
        ) : (
          <>
            <label htmlFor="note-body" className="sr-only">
              Note body
            </label>
            <textarea
              id="note-body"
              value={body}
              onChange={(event) => {
                setBody(event.target.value);
                markChanged({ body: event.target.value });
              }}
              placeholder="Start writing. Markdown is supported."
              className="min-h-[420px] w-full resize-y border-0 bg-transparent p-5 text-[15px] leading-7 text-ink-1 placeholder:text-ink-3 focus:outline-none"
              spellCheck
            />
          </>
        )}
      </Card>

      {summary ? (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-accent" />
                <CardTitle>AI summary</CardTitle>
                {summaryStale ? <Badge variant="warn">Stale</Badge> : null}
              </div>
              {aiEnabled ? (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => summarize.mutate()}
                  disabled={
                    summarize.isPending ||
                    status === "saving" ||
                    dirty ||
                    !body.trim()
                  }
                >
                  {summarize.isPending ? <Spinner /> : <RotateCcw className="h-3.5 w-3.5" />}
                  Regenerate
                </Button>
              ) : null}
            </div>
            <CardDescription>
              {summaryStale
                ? "This summary was generated from an older version of the note. Regenerate it after the latest edits."
                : "Three bullets saved with this note. Summarize again after a major rewrite."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <MarkdownView>{summary}</MarkdownView>
            {summaryHistory.data?.length ? (
              <details className="mt-4 border-t border-border pt-3 text-xs text-ink-3">
                <summary className="cursor-pointer select-none hover:text-ink-2">
                  Summary history ({summaryHistory.data.length})
                </summary>
                <ul className="mt-3 space-y-3">
                  {summaryHistory.data.map((item) => (
                    <li key={item.id}>
                      <div className="flex flex-wrap items-center gap-2 text-[11px]">
                        <span>{formatRelative(item.created_at)}</span>
                        <span>·</span>
                        <span>from version {item.source_version}</span>
                      </div>
                      <div className="mt-1 text-sm">
                        <MarkdownView>{item.summary}</MarkdownView>
                      </div>
                    </li>
                  ))}
                </ul>
              </details>
            ) : null}
          </CardContent>
        </Card>
      ) : aiEnabled ? (
        <p className="flex items-center gap-1.5 text-xs text-ink-3">
          <Sparkles className="h-3.5 w-3.5" />
          Summarize turns this note into three bullets. The note is sent only
          when you click.
        </p>
      ) : null}

      <p className="text-xs text-ink-3">
        Changes save automatically after 800 ms. Press ⌘S / Ctrl+S to save now.
      </p>

      <Card>
        <CardHeader>
          <div className="flex items-start justify-between gap-3">
            <div>
              <CardTitle>Attachments</CardTitle>
              <CardDescription>
                Up to 12 files. PDF, PNG, JPEG, TXT, or Markdown, 10 MB each.
                {attachments.length
                  ? ` ${attachments.length} of 12 attached.`
                  : ""}
              </CardDescription>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => fileInputRef.current?.click()}
              disabled={attachments.length >= 12 || upload.isPending}
              className="shrink-0 whitespace-nowrap"
            >
              {upload.isPending ? <Spinner /> : <Paperclip className="h-3.5 w-3.5" />}
              Attach file
            </Button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.txt,.md"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) upload.mutate(file);
                event.target.value = "";
              }}
            />
          </div>
        </CardHeader>
        <CardContent>
          {attachments.length ? (
            <ul className="divide-y divide-border">
              {attachments.map((item) => {
                const removing =
                  removeAttachment.isPending &&
                  removeAttachment.variables === item.id;
                return (
                  <li key={item.id} className="py-3 first:pt-0 last:pb-0">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex min-w-0 items-center gap-2">
                        <Paperclip className="h-4 w-4 shrink-0 text-ink-3" />
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-ink-1">
                            {item.file_name}
                          </p>
                          <p className="text-xs text-ink-3">
                            {formatBytes(item.size_bytes)} · {item.mime}
                          </p>
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <a
                          href={item.download_url}
                          aria-label={`Download ${item.file_name}`}
                          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-3 text-xs font-medium text-ink-2 hover:bg-surface-2"
                        >
                          <Download className="h-3.5 w-3.5" />
                          Download
                        </a>
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`Remove ${item.file_name}`}
                          onClick={() => removeAttachment.mutate(item.id)}
                          disabled={removing}
                        >
                          {removing ? <Spinner /> : <Trash2 className="h-3.5 w-3.5" />}
                          Remove
                        </Button>
                      </div>
                    </div>
                    <details className="mt-2 text-xs text-ink-3">
                      <summary className="cursor-pointer select-none hover:text-ink-2">
                        Preview
                      </summary>
                      {item.mime === "application/pdf" ? (
                        <iframe
                          src={inlineAttachmentUrl(item)}
                          title={item.file_name}
                          className="mt-2 h-80 w-full rounded-lg border border-border"
                        />
                      ) : item.mime.startsWith("image/") ? (
                        <img
                          src={inlineAttachmentUrl(item)}
                          alt={item.file_name}
                          className="mt-2 max-h-72 rounded-lg border border-border"
                        />
                      ) : (
                        <TextAttachmentPreview attachment={item} />
                      )}
                    </details>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-sm text-ink-3">
              No files attached. Add a PDF, image, or text file if you need one.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
