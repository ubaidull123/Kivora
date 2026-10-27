import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Check,
  ListChecks,
  Paperclip,
  Pencil,
  Plus,
  Sparkles,
  StickyNote,
  Trash2,
} from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { AssignmentForm } from "../components/AssignmentForm";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState } from "../components/EmptyState";
import { NoteList } from "../components/NoteRow";
import { PlanCard } from "../components/PlanCard";
import { PriorityBadge, StatusBadge } from "../components/StatusBadge";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import {
  api,
  uploadTargetAttachment,
  type AssignmentPayload,
  type AssignmentStatus,
} from "../lib/api";
import { formatDueLong } from "../lib/time";
import { cn } from "../lib/utils";

const STATUS_OPTIONS: Array<{ value: AssignmentStatus; label: string }> = [
  { value: "todo", label: "To do" },
  { value: "doing", label: "In progress" },
  { value: "done", label: "Done" },
];

export default function AssignmentDetail() {
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [editing, setEditing] = useState(false);
  const [uploadingInstructorFiles, setUploadingInstructorFiles] = useState(false);
  const instructorFileInputRef = useRef<HTMLInputElement>(null);
  const [newItem, setNewItem] = useState("");
  const [deleteOpen, setDeleteOpen] = useState(false);

  const assignment = useQuery({
    queryKey: ["assignment", id],
    queryFn: () => api.assignment(id ?? ""),
    enabled: Boolean(id),
  });
  const instructorFiles = useQuery({
    queryKey: ["attachments", "assignment", id],
    queryFn: () => api.targetAttachments("assignment", id ?? ""),
    enabled: Boolean(id),
  });
  const courses = useQuery({ queryKey: ["courses"], queryFn: api.courses });
  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const notes = useQuery({
    queryKey: ["notes", { assignment_id: id }],
    queryFn: () => api.notes({ assignment_id: id }),
    enabled: Boolean(id),
  });
  const plans = useQuery({
    queryKey: ["plans", id],
    queryFn: () => api.plans(id ?? undefined),
    enabled: Boolean(id),
  });

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: ["assignment", id] });
    void queryClient.invalidateQueries({ queryKey: ["assignments"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    void queryClient.invalidateQueries({ queryKey: ["courses"] });
    void queryClient.invalidateQueries({ queryKey: ["notes"] });
    void queryClient.invalidateQueries({ queryKey: ["plans", id] });
  }

  const createPlan = useMutation({
    mutationFn: () =>
      api.createPlan({
        assignment_id: id ?? null,
        title: assignment.data?.title ?? "Work plan",
        goal: "Produce and verify the deliverables for this assignment.",
        steps: [
          {
            title: "Read the brief and files",
            detail: "Check the assignment brief, rubric, and any dataset.",
            acceptance: "The requirements are understood and listed.",
          },
          {
            title: "Do the work",
            detail: "Produce the analysis or writing the brief asks for.",
            acceptance: "Draft content exists and covers the requirements.",
          },
          {
            title: "Review and produce the deliverable",
            detail: "Check the draft against every requirement, then export.",
            acceptance: "The final file is validated and downloadable.",
          },
        ],
      }),
    onSuccess: () => {
      invalidate();
      toast.success("Work plan created — review the steps, then approve");
    },
    onError: (error: Error) =>
      toast.error("Could not create the plan", { description: error.message }),
  });

  const extractPlan = useMutation({
    mutationFn: () => api.extractPlan(id ?? ""),
    onSuccess: () => {
      invalidate();
      toast.success("Plan proposed from the brief and files — review and approve");
    },
    onError: (error: Error) =>
      toast.error("Could not extract a plan", { description: error.message }),
  });

  const update = useMutation({
    mutationFn: (payload: AssignmentPayload) =>
      api.updateAssignment(id ?? "", payload),
    onSuccess: () => {
      setEditing(false);
      invalidate();
      toast.success("Assignment updated");
    },
    onError: (error: Error) =>
      toast.error("Could not update the assignment", {
        description: error.message,
      }),
  });

  const remove = useMutation({
    mutationFn: () => api.deleteAssignment(id ?? ""),
    onSuccess: () => {
      setDeleteOpen(false);
      invalidate();
      toast.success("Assignment deleted");
      navigate("/assignments");
    },
    onError: (error: Error) =>
      toast.error("Could not delete the assignment", {
        description: error.message,
      }),
  });

  const setStatus = useMutation({
    mutationFn: (status: AssignmentStatus) =>
      api.setAssignmentStatus(id ?? "", status),
    onSuccess: () => {
      invalidate();
      toast.success("Status updated");
    },
    onError: (error: Error) =>
      toast.error("Could not update the status", {
        description: error.message,
      }),
  });

  const createNote = useMutation({
    mutationFn: () =>
      api.createNote({ title: "Untitled", assignment_id: id ?? undefined }),
    onSuccess: (note) => {
      invalidate();
      toast.success("Note created");
      navigate(`/notes/${note.id}`);
    },
    onError: (error: Error) =>
      toast.error("Could not create the note", {
        description: error.message,
      }),
  });

  const addItem = useMutation({
    mutationFn: (text: string) => api.addChecklistItem(id ?? "", text),
    onSuccess: () => {
      setNewItem("");
      invalidate();
    },
    onError: (error: Error) =>
      toast.error("Could not add the item", { description: error.message }),
  });

  const toggleItem = useMutation({
    mutationFn: ({
      itemId,
      done,
    }: {
      itemId: string;
      done: boolean;
    }) => api.updateChecklistItem(id ?? "", itemId, { done }),
    onSuccess: () => invalidate(),
    onError: (error: Error) =>
      toast.error("Could not update the item", {
        description: error.message,
      }),
  });

  const deleteItem = useMutation({
    mutationFn: (itemId: string) => api.deleteChecklistItem(id ?? "", itemId),
    onSuccess: () => invalidate(),
    onError: (error: Error) =>
      toast.error("Could not delete the item", {
        description: error.message,
      }),
  });

  const removeInstructorFile = useMutation({
    mutationFn: (attachmentId: string) => api.deleteAttachment(attachmentId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["attachments", "assignment", id] });
      toast.success("Instructor file removed");
    },
    onError: (error: Error) =>
      toast.error("Could not remove instructor file", { description: error.message }),
  });

  async function uploadInstructorFiles(files: File[]) {
    if (!id || !files.length) return;
    setUploadingInstructorFiles(true);
    try {
      for (const file of files.slice(0, 12)) {
        await uploadTargetAttachment("assignment", id, file, "assignment_brief");
      }
      await queryClient.invalidateQueries({ queryKey: ["attachments", "assignment", id] });
      toast.success("Instructor files added");
    } catch (error) {
      toast.error("Could not upload instructor files", { description: error instanceof Error ? error.message : "Try again." });
    } finally {
      setUploadingInstructorFiles(false);
    }
  }

  const breakdown = useMutation({
    mutationFn: () => api.breakdownAssignment(id ?? ""),
    onSuccess: (result) => {
      invalidate();
      toast.success("Checklist created", {
        description: `${result.sub_tasks.length} steps added.`,
      });
    },
    onError: (error: Error) =>
      toast.error("Could not break down the assignment", {
        description: error.message,
      }),
  });

  function submitItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!newItem.trim()) return;
    addItem.mutate(newItem.trim());
  }

  if (assignment.isPending) {
    return (
      <div className="flex items-center gap-2 py-10 text-sm text-ink-3">
        <Spinner /> Loading assignment…
      </div>
    );
  }

  if (assignment.isError) {
    return (
      <div className="space-y-4">
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {assignment.error.message}
        </p>
        <Link to="/assignments">
          <Button variant="secondary">
            <ArrowLeft className="h-4 w-4" />
            Back to assignments
          </Button>
        </Link>
      </div>
    );
  }

  const data = assignment.data;
  const timezone = config.data?.timezone ?? data.timezone;
  const aiEnabled = Boolean(config.data?.ai.enabled);
  const doneCount = data.checklist.filter((item) => item.done).length;
  const total = data.checklist.length;

  return (
    <div className="space-y-6">
      <Link
        to="/assignments"
        className="inline-flex items-center gap-1 text-sm text-ink-3 hover:text-ink-1"
      >
        <ArrowLeft className="h-4 w-4" />
        Assignments
      </Link>

      <section className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 items-start gap-3">
          <span
            className="mt-1.5 h-10 w-2 shrink-0 rounded-full"
            style={{ backgroundColor: data.course_color }}
          />
          <div className="min-w-0">
            <h1 className="text-[26px] font-semibold leading-tight tracking-[-0.025em] text-ink-1">
              {data.title}
            </h1>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-ink-3">
              <Link
                to={`/courses/${data.course_id}`}
                className="font-medium text-accent hover:underline"
              >
                {data.course_name}
              </Link>
              <span>·</span>
              <span>{formatDueLong(data.due_at, timezone)}</span>
            </div>
            <div className="mt-2 flex flex-wrap gap-2">
              <PriorityBadge priority={data.priority} />
              <StatusBadge status={data.status} />
              {total > 0 ? (
                <Badge variant="neutral">
                  {doneCount}/{total} checklist
                </Badge>
              ) : null}
            </div>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setEditing((value) => !value)}>
            <Pencil className="h-4 w-4" />
            Edit
          </Button>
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
        title={`Delete “${data.title}”?`}
        description="The assignment will be hidden with its checklist and linked notes. Type the assignment title to confirm."
        confirmText={data.title}
        busy={remove.isPending}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={() => remove.mutate()}
      />

      <div className="flex flex-wrap gap-1">
        {STATUS_OPTIONS.map((option) => (
          <Button
            key={option.value}
            size="sm"
            variant={data.status === option.value ? "primary" : "secondary"}
            onClick={() => setStatus.mutate(option.value)}
            disabled={setStatus.isPending || data.status === option.value}
          >
            {data.status === option.value ? <Check className="h-3.5 w-3.5" /> : null}
            {option.label}
          </Button>
        ))}
      </div>

      {editing ? (
        <Card>
          <CardHeader>
            <CardTitle>Edit assignment</CardTitle>
          </CardHeader>
          <CardContent>
            <AssignmentForm
              courses={courses.data ?? []}
              timezone={timezone}
              initial={data}
              onSubmit={(payload) => update.mutate(payload)}
              onCancel={() => setEditing(false)}
              submitting={update.isPending}
              submitLabel="Save assignment"
            />
          </CardContent>
        </Card>
      ) : null}

      <>
        <input ref={instructorFileInputRef} type="file" multiple className="sr-only" aria-label="Upload instructor assignment files" accept=".pdf,.docx,.pptx,.txt,.md,.csv,.py,.js,.ts,.sql,.ipynb" onChange={(event) => { void uploadInstructorFiles(Array.from(event.target.files ?? [])); event.currentTarget.value = ""; }} />
        <Card>
          <CardHeader className="flex flex-wrap items-start justify-between gap-3"><div><CardTitle>Instructor files</CardTitle><CardDescription>The Agent uses these files when this assignment is selected as context.</CardDescription></div><Button size="sm" variant="secondary" onClick={() => instructorFileInputRef.current?.click()} disabled={uploadingInstructorFiles}><Paperclip className="h-3.5 w-3.5" /> Add files</Button></CardHeader>
          <CardContent className="flex flex-wrap gap-2">{instructorFiles.data?.length ? instructorFiles.data.map((file) => <span key={file.id} className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface-1 px-3 py-2 text-xs text-ink-2"><a href={file.download_url} className="font-medium text-ink-1 hover:text-accent hover:underline">{file.file_name}</a><button type="button" aria-label={`Remove ${file.file_name}`} onClick={() => removeInstructorFile.mutate(file.id)} disabled={removeInstructorFile.isPending} className="rounded p-0.5 text-ink-3 hover:bg-danger-soft hover:text-danger"><Trash2 className="h-3.5 w-3.5" /></button></span>) : <p className="text-xs text-ink-3">Add the prompt, rubric, or starter files from your instructor.</p>}</CardContent>
        </Card>
      </>

      <div className="grid items-start gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle>Description</CardTitle>
          </CardHeader>
          <CardContent>
            {data.description ? (
              <p className="whitespace-pre-wrap text-sm leading-6 text-ink-2">
                {data.description}
              </p>
            ) : (
              <p className="text-sm text-ink-3">No description yet.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-2">
                <ListChecks className="h-4 w-4 text-accent" />
                <CardTitle>Checklist</CardTitle>
              </div>
              {aiEnabled ? (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => breakdown.mutate()}
                  disabled={breakdown.isPending}
                  title="Use AI to suggest 3–7 steps"
                >
                  {breakdown.isPending ? (
                    <Spinner />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5" />
                  )}
                  Break it down
                </Button>
              ) : null}
            </div>
            <CardDescription>
              {total
                ? `${doneCount} of ${total} done`
                : aiEnabled
                  ? "Add the first step below, or let AI suggest a plan."
                  : "Break the work into small steps."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.checklist.length === 0 ? (
              <EmptyState
                title="No subtasks yet"
                description="Add the first step below."
                className="border-0 px-0 shadow-none"
              />
            ) : (
              <ul className="space-y-2">
                {data.checklist.map((item) => (
                  <li
                    key={item.id}
                    className="group flex items-center gap-2 rounded-lg px-1 py-1 hover:bg-surface-2"
                  >
                    <input
                      type="checkbox"
                      checked={item.done}
                      onChange={() =>
                        toggleItem.mutate({
                          itemId: item.id,
                          done: !item.done,
                        })
                      }
                      className="h-4 w-4 accent-[var(--k-accent)]"
                      aria-label={`Mark ${item.text} ${item.done ? "not done" : "done"}`}
                    />
                    <span
                      className={cn(
                        "flex-1 text-sm",
                        item.done
                          ? "text-ink-3 line-through"
                          : "text-ink-2",
                      )}
                    >
                      {item.text}
                    </span>
                    <button
                      type="button"
                      aria-label={`Delete ${item.text}`}
                      onClick={() => deleteItem.mutate(item.id)}
                      className="rounded p-1 text-ink-3 opacity-0 hover:bg-danger-soft hover:text-danger group-hover:opacity-100"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}

            <form onSubmit={submitItem} className="flex gap-2">
              <Input
                value={newItem}
                onChange={(event) => setNewItem(event.target.value)}
                placeholder="Add a step"
                aria-label="New checklist item"
                maxLength={280}
              />
              <Button
                type="submit"
                variant="secondary"
                disabled={!newItem.trim() || addItem.isPending}
              >
                {addItem.isPending ? <Spinner /> : <Plus className="h-4 w-4" />}
                Add
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <section aria-labelledby="work-plan-heading" className="space-y-3">
        <h2 id="work-plan-heading" className="sr-only">
          Work plan
        </h2>
        {plans.isPending ? (
          <div className="flex items-center gap-2 py-4 text-sm text-ink-3">
            <Spinner /> Loading plan…
          </div>
        ) : plans.data && plans.data.plans.length > 0 ? (
          plans.data.plans.map((plan) => (
            <PlanCard key={plan.id} plan={plan} onChanged={invalidate} />
          ))
        ) : (
          <Card>
            <CardContent className="flex flex-wrap items-center justify-between gap-3 py-4">
              <p className="text-sm text-ink-3">
                No work plan yet. Create one, review its steps, and approve it
                before the Agent starts work.
              </p>
              <div className="flex items-center gap-1.5">
                {aiEnabled ? (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => extractPlan.mutate()}
                    disabled={extractPlan.isPending}
                    title="Propose a plan from the brief and linked files"
                  >
                    {extractPlan.isPending ? (
                      <Spinner />
                    ) : (
                      <Sparkles className="h-3.5 w-3.5" />
                    )}
                    Extract with AI
                  </Button>
                ) : null}
                <Button
                  size="sm"
                  onClick={() => createPlan.mutate()}
                  disabled={createPlan.isPending}
                >
                  {createPlan.isPending ? (
                    <Spinner />
                  ) : (
                    <ListChecks className="h-3.5 w-3.5" />
                  )}
                  Create work plan
                </Button>
              </div>
            </CardContent>
          </Card>
        )}
      </section>

      <Card>
        <CardHeader>
          <div className="flex items-start justify-between gap-3">
            <div>
              <CardTitle>Linked notes</CardTitle>
              <CardDescription>
                Working notes attached to this assignment.
              </CardDescription>
            </div>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => createNote.mutate()}
              disabled={createNote.isPending}
            >
              {createNote.isPending ? <Spinner /> : <Plus className="h-3.5 w-3.5" />}
              New note
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {notes.isPending ? (
            <div className="flex items-center gap-2 py-4 text-sm text-ink-3">
              <Spinner /> Loading notes…
            </div>
          ) : notes.data?.length ? (
            <NoteList
              notes={notes.data}
              timezone={timezone}
              showCourse={false}
            />
          ) : (
            <EmptyState
              icon={<StickyNote className="h-5 w-5" />}
              title="No notes linked yet"
              description="Keep the brief, the sources, and your draft in one place."
              action={
                <Button onClick={() => createNote.mutate()}>
                  <Plus className="h-4 w-4" />
                  New note
                </Button>
              }
              className="border-0 shadow-none"
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
