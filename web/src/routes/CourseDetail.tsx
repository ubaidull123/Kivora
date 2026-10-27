import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  BookOpen,
  Paperclip,
  Pencil,
  Plus,
  StickyNote,
  Trash2,
} from "lucide-react";
import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { AssignmentForm } from "../components/AssignmentForm";
import { AssignmentList } from "../components/AssignmentRow";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { CourseForm } from "../components/CourseForm";
import { EmptyState } from "../components/EmptyState";
import { NoteList } from "../components/NoteRow";
import { Pagination } from "../components/Pagination";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Select } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import {
  api,
  uploadTargetAttachment,
  type AssignmentPayload,
  type AssignmentSummary,
  type CoursePayload,
} from "../lib/api";
import { cn } from "../lib/utils";

type Tab = "assignments" | "notes";

export default function CourseDetail() {
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [tab, setTab] = useState<Tab>("assignments");
  const [editing, setEditing] = useState(false);
  const [uploadingMaterials, setUploadingMaterials] = useState(false);
  const bookInputRef = useRef<HTMLInputElement>(null);
  const slidesInputRef = useRef<HTMLInputElement>(null);
  const [adding, setAdding] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [assignmentPage, setAssignmentPage] = useState(1);
  const [notePage, setNotePage] = useState(1);
  const [assignmentOrder, setAssignmentOrder] = useState<"due" | "manual">(
    "due",
  );
  const assignmentQueryKey = ["assignments", { course_id: id }];

  const course = useQuery({
    queryKey: ["course", id],
    queryFn: () => api.course(id ?? ""),
    enabled: Boolean(id),
  });
  const assignments = useQuery({
    queryKey: ["assignments", { course_id: id }],
    queryFn: () => api.assignments({ course_id: id }),
    enabled: Boolean(id),
  });
  const notes = useQuery({
    queryKey: ["notes", { course_id: id }],
    queryFn: () => api.notes({ course_id: id }),
    enabled: Boolean(id),
  });
  const courseMaterials = useQuery({
    queryKey: ["attachments", "course", id],
    queryFn: () => api.targetAttachments("course", id ?? ""),
    enabled: Boolean(id),
  });
  const config = useQuery({ queryKey: ["config"], queryFn: api.config });

  const update = useMutation({
    mutationFn: (payload: CoursePayload) => api.updateCourse(id ?? "", payload),
    onSuccess: () => {
      setEditing(false);
      void queryClient.invalidateQueries({ queryKey: ["course", id] });
      void queryClient.invalidateQueries({ queryKey: ["courses"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Course updated");
    },
    onError: (error: Error) =>
      toast.error("Could not update the course", {
        description: error.message,
      }),
  });

  const remove = useMutation({
    mutationFn: () => api.deleteCourse(id ?? ""),
    onSuccess: () => {
      setDeleteOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["courses"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Course deleted");
      navigate("/courses");
    },
    onError: (error: Error) =>
      toast.error("Could not delete the course", {
        description: error.message,
      }),
  });

  const createNote = useMutation({
    mutationFn: () =>
      api.createNote({ title: "Untitled", course_id: id ?? undefined }),
    onSuccess: (note) => {
      void queryClient.invalidateQueries({ queryKey: ["notes"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      navigate(`/notes/${note.id}`);
    },
    onError: (error: Error) =>
      toast.error("Could not create the note", {
        description: error.message,
      }),
  });

  const reorderAssignments = useMutation({
    mutationFn: ({ assignmentIds }: { assignmentIds: string[] }) =>
      api.reorderAssignments(id ?? "", assignmentIds),
    onMutate: async ({ assignmentIds }) => {
      await queryClient.cancelQueries({ queryKey: assignmentQueryKey });
      const previous = queryClient.getQueryData<AssignmentSummary[]>(
        assignmentQueryKey,
      );
      queryClient.setQueryData<AssignmentSummary[]>(
        assignmentQueryKey,
        (current) =>
          current?.map((item) => ({
            ...item,
            position: assignmentIds.indexOf(item.id),
          })),
      );
      return { previous };
    },
    onError: (error: Error, _variables, context) => {
      if (context?.previous) {
        queryClient.setQueryData(assignmentQueryKey, context.previous);
      }
      toast.error("Could not save the new order", {
        description: error.message,
      });
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["assignments"] });
    },
  });

  const createAssignment = useMutation({
    mutationFn: async ({ payload, files }: { payload: AssignmentPayload; files?: File[] }) => {
      const assignment = await api.createAssignment(payload);
      for (const file of files ?? []) {
        await uploadTargetAttachment("assignment", assignment.id, file, "assignment_brief");
      }
      return assignment;
    },
    onSuccess: (assignment) => {
      setAdding(false);
      void queryClient.invalidateQueries({ queryKey: ["assignments"] });
      void queryClient.invalidateQueries({ queryKey: ["course", id] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Assignment created");
      navigate(`/assignments/${assignment.id}`);
    },
    onError: (error: Error) =>
      toast.error("Could not create the assignment", {
        description: error.message,
      }),
  });

  const removeMaterial = useMutation({
    mutationFn: (attachmentId: string) => api.deleteAttachment(attachmentId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["attachments", "course", id] });
      toast.success("Material removed");
    },
    onError: (error: Error) =>
      toast.error("Could not remove material", { description: error.message }),
  });

  async function uploadCourseFiles(files: File[], purpose: "course_book" | "lecture_slides") {
    if (!id || !files.length) return;
    setUploadingMaterials(true);
    try {
      for (const file of files) await uploadTargetAttachment("course", id, file, purpose);
      await queryClient.invalidateQueries({ queryKey: ["attachments", "course", id] });
      toast.success(purpose === "course_book" ? "Course book added" : "Lecture slides added");
    } catch (error) {
      toast.error("Could not upload course materials", { description: error instanceof Error ? error.message : "Try again." });
    } finally {
      setUploadingMaterials(false);
    }
  }

  if (course.isPending) {
    return (
      <div className="flex items-center gap-2 py-10 text-sm text-ink-3">
        <Spinner /> Loading course…
      </div>
    );
  }

  if (course.isError) {
    return (
      <div className="space-y-4">
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {course.error.message}
        </p>
        <Link to="/courses">
          <Button variant="secondary">
            <ArrowLeft className="h-4 w-4" />
            Back to courses
          </Button>
        </Link>
      </div>
    );
  }

  const data = course.data;
  const timezone = config.data?.timezone ?? "UTC";
  const assignmentItems = assignments.data ?? [];
  const noteItems = notes.data ?? [];
  const sortedAssignments =
    assignmentOrder === "manual"
      ? [...assignmentItems].sort(
          (left, right) =>
            left.position - right.position ||
            left.due_at.localeCompare(right.due_at),
        )
      : assignmentItems;
  const visibleAssignments = sortedAssignments.slice(
    (assignmentPage - 1) * 15,
    assignmentPage * 15,
  );
  const visibleNotes = noteItems.slice((notePage - 1) * 15, notePage * 15);

  function commitAssignmentOrder(next: AssignmentSummary[]) {
    if (reorderAssignments.isPending) return;
    reorderAssignments.mutate({
      assignmentIds: next.map((assignment) => assignment.id),
    });
  }

  function dropAssignment(sourceId: string, targetId: string) {
    if (sourceId === targetId) return;
    const withoutSource = sortedAssignments.filter(
      (assignment) => assignment.id !== sourceId,
    );
    const targetIndex = withoutSource.findIndex(
      (assignment) => assignment.id === targetId,
    );
    if (targetIndex < 0) return;
    const moved = sortedAssignments.find(
      (assignment) => assignment.id === sourceId,
    );
    if (!moved) return;
    withoutSource.splice(targetIndex, 0, moved);
    commitAssignmentOrder(withoutSource);
  }

  function moveAssignment(assignmentId: string, direction: -1 | 1) {
    const index = sortedAssignments.findIndex(
      (assignment) => assignment.id === assignmentId,
    );
    const nextIndex = index + direction;
    if (index < 0 || nextIndex < 0 || nextIndex >= sortedAssignments.length) {
      return;
    }
    const next = [...sortedAssignments];
    [next[index], next[nextIndex]] = [next[nextIndex], next[index]];
    commitAssignmentOrder(next);
  }

  return (
    <div className="space-y-6">
      <Link
        to="/courses"
        className="inline-flex items-center gap-1 text-[13px] text-ink-3 hover:text-ink-1"
      >
        <ArrowLeft className="h-4 w-4" />
        Courses
      </Link>

      <section className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-5">
        <div className="flex min-w-0 items-start gap-3">
          <span
            className="mt-1 h-8 w-1 shrink-0 rounded-full"
            style={{ backgroundColor: data.color }}
          />
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-3">
              Course
            </p>
            <h1 className="mt-1 truncate text-[26px] font-semibold leading-tight tracking-[-0.025em] text-ink-1">
              {data.name}
            </h1>
            <p className="mt-1 text-[13px] text-ink-3">
              {[data.code, data.term].filter(Boolean).join(" · ") ||
                "No code or term yet"}
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Badge variant="accent">
                {data.assignment_count} assignment
                {data.assignment_count === 1 ? "" : "s"}
              </Badge>
              <Badge variant="neutral">
                {data.open_assignment_count} open
              </Badge>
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
          <Button onClick={() => setAdding(true)}>
            <Plus className="h-4 w-4" />
            Add assignment
          </Button>
        </div>
      </section>

      {editing ? (
        <Card>
          <CardHeader>
            <CardTitle>Edit course</CardTitle>
          </CardHeader>
          <CardContent>
            <CourseForm
              initial={data}
              onSubmit={(payload) => update.mutate(payload)}
              onCancel={() => setEditing(false)}
              submitting={update.isPending}
              submitLabel="Save course"
            />
          </CardContent>
        </Card>
      ) : null}

      {adding ? (
        <Card>
          <CardHeader>
            <CardTitle>New assignment</CardTitle>
            <CardDescription>
              Add a deadline and an optional checklist.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <AssignmentForm
              courses={[data]}
              timezone={timezone}
              defaultCourseId={data.id}
              onSubmit={(payload, files) => createAssignment.mutate({ payload, files })}
              onCancel={() => setAdding(false)}
              submitting={createAssignment.isPending}
            />
          </CardContent>
        </Card>
      ) : null}

      <>
      <input ref={bookInputRef} type="file" accept=".pdf,application/pdf" aria-label="Upload course book PDF" className="sr-only" onChange={(event) => { void uploadCourseFiles(Array.from(event.target.files ?? []), "course_book"); event.currentTarget.value = ""; }} />
      <input ref={slidesInputRef} type="file" multiple accept=".pdf,.pptx,application/pdf,application/vnd.openxmlformats-officedocument.presentationml.presentation" aria-label="Upload lecture slides" className="sr-only" onChange={(event) => { void uploadCourseFiles(Array.from(event.target.files ?? []), "lecture_slides"); event.currentTarget.value = ""; }} />
        <Card>
          <CardHeader className="flex flex-wrap items-start justify-between gap-3"><div><CardTitle>Course materials</CardTitle><CardDescription>Reference files are included when the Agent works with this course.</CardDescription></div><div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => bookInputRef.current?.click()} disabled={uploadingMaterials}><Paperclip className="h-3.5 w-3.5" /> Add book</Button><Button size="sm" variant="secondary" onClick={() => slidesInputRef.current?.click()} disabled={uploadingMaterials}><Paperclip className="h-3.5 w-3.5" /> Add slides</Button></div></CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {courseMaterials.data?.length ? courseMaterials.data.map((file) => <span key={file.id} className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface-1 px-3 py-2 text-xs text-ink-2"><a href={file.download_url} className="font-medium text-ink-1 hover:text-accent hover:underline">{file.file_name}</a><span className="text-ink-3">{file.purpose === "course_book" ? "Course book" : file.purpose === "lecture_slides" ? "Lecture slides" : "Reference"}</span><button type="button" aria-label={`Remove ${file.file_name}`} onClick={() => removeMaterial.mutate(file.id)} disabled={removeMaterial.isPending} className="rounded p-0.5 text-ink-3 hover:bg-danger-soft hover:text-danger"><Trash2 className="h-3.5 w-3.5" /></button></span>) : <p className="text-xs text-ink-3">Add a book or slides to give the Agent course-specific material.</p>}
          </CardContent>
        </Card>
      </>

      <ConfirmDialog
        open={deleteOpen}
        title={`Delete “${data.name}”?`}
        description="Its assignments and notes will be hidden. Type the course name to confirm."
        confirmText={data.name}
        busy={remove.isPending}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={() => remove.mutate()}
      />

      <div className="flex gap-1 border-b border-border">
        <button
          type="button"
          onClick={() => setTab("assignments")}
          className={cn(
            "border-b-2 px-3 py-2 text-sm font-medium transition-colors",
            tab === "assignments"
              ? "border-accent text-accent"
              : "border-transparent text-ink-3 hover:text-ink-1",
          )}
        >
          Assignments
        </button>
        <button
          type="button"
          onClick={() => setTab("notes")}
          className={cn(
            "border-b-2 px-3 py-2 text-sm font-medium transition-colors",
            tab === "notes"
              ? "border-accent text-accent"
              : "border-transparent text-ink-3 hover:text-ink-1",
          )}
        >
          Notes
        </button>
      </div>

      {tab === "assignments" ? (
        <Card>
          <CardContent className="pt-4">
            {assignments.isPending ? (
              <div className="flex items-center gap-2 py-6 text-sm text-ink-3">
                <Spinner /> Loading assignments…
              </div>
            ) : assignmentItems.length ? (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs text-ink-3">
                    {assignmentOrder === "manual"
                      ? "Drag the grip or use the arrow buttons. Order is saved for this course."
                      : "Sorted by the next deadline."}
                  </p>
                  <Select
                    aria-label="Assignment order"
                    value={assignmentOrder}
                    onChange={(event) => {
                      setAssignmentOrder(
                        event.target.value as "due" | "manual",
                      );
                      setAssignmentPage(1);
                    }}
                    className="w-auto min-w-36"
                    disabled={assignmentItems.length < 2}
                  >
                    <option value="due">Due date</option>
                    <option value="manual">Manual order</option>
                  </Select>
                </div>
                <AssignmentList
                  assignments={visibleAssignments}
                  timezone={timezone}
                  showCourse={false}
                  manual={assignmentOrder === "manual"}
                  onReorder={dropAssignment}
                  onMove={moveAssignment}
                  startIndex={(assignmentPage - 1) * 15}
                  total={assignmentItems.length}
                />
                <Pagination
                  page={assignmentPage}
                  pageSize={15}
                  total={assignmentItems.length}
                  onPageChange={setAssignmentPage}
                  label="assignments"
                />
              </div>
            ) : (
              <EmptyState
                icon={<BookOpen className="h-5 w-5" />}
                title="No assignments yet"
                description="Add the first deadline for this course."
                action={
                  <Button onClick={() => setAdding(true)}>
                    <Plus className="h-4 w-4" />
                    Add assignment
                  </Button>
                }
                className="border-0 shadow-none"
              />
            )}
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle>Notes</CardTitle>
                <CardDescription>
                  {noteItems.length
                    ? `${noteItems.length} note${noteItems.length === 1 ? "" : "s"} for this course.`
                    : "Write the first note for this course."}
                </CardDescription>
              </div>
              <Button
                size="sm"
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
              <div className="flex items-center gap-2 py-6 text-sm text-ink-3">
                <Spinner /> Loading notes…
              </div>
            ) : noteItems.length ? (
              <div className="space-y-3">
                <NoteList
                  notes={visibleNotes}
                  timezone={timezone}
                  showCourse={false}
                />
                <Pagination
                  page={notePage}
                  pageSize={15}
                  total={noteItems.length}
                  onPageChange={setNotePage}
                  label="notes"
                />
              </div>
            ) : (
              <EmptyState
                icon={<StickyNote className="h-5 w-5" />}
                title="No notes yet"
                description="Start with the lecture, the reading, or the questions you want to remember."
                action={
                  <Button onClick={() => createNote.mutate()}>
                    <Plus className="h-4 w-4" />
                    Write a note
                  </Button>
                }
                className="border-0 shadow-none"
              />
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
