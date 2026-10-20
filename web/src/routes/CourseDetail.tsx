import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  BookOpen,
  FileText,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { AssignmentForm } from "../components/AssignmentForm";
import { AssignmentList } from "../components/AssignmentRow";
import { CourseForm } from "../components/CourseForm";
import { EmptyState } from "../components/EmptyState";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import {
  api,
  type AssignmentPayload,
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
  const [adding, setAdding] = useState(false);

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

  const createAssignment = useMutation({
    mutationFn: (payload: AssignmentPayload) => api.createAssignment(payload),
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

  return (
    <div className="space-y-6">
      <Link
        to="/courses"
        className="inline-flex items-center gap-1 text-sm text-ink-3 hover:text-ink-1"
      >
        <ArrowLeft className="h-4 w-4" />
        Courses
      </Link>

      <section className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 items-start gap-3">
          <span
            className="mt-1.5 h-10 w-2 shrink-0 rounded-full"
            style={{ backgroundColor: data.color }}
          />
          <div className="min-w-0">
            <h1 className="truncate text-3xl font-semibold tracking-tight text-ink-1">
              {data.name}
            </h1>
            <p className="mt-1 text-sm text-ink-3">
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
            onClick={() => {
              if (
                window.confirm(
                  `Delete "${data.name}"? Its assignments and notes will be hidden.`,
                )
              ) {
                remove.mutate();
              }
            }}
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
              onSubmit={(payload) => createAssignment.mutate(payload)}
              onCancel={() => setAdding(false)}
              submitting={createAssignment.isPending}
            />
          </CardContent>
        </Card>
      ) : null}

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
            ) : assignments.data?.length ? (
              <AssignmentList
                assignments={assignments.data}
                timezone={timezone}
                showCourse={false}
              />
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
          <CardContent className="pt-6">
            <EmptyState
              icon={<FileText className="h-5 w-5" />}
              title="Notes arrive in Phase 2"
              description="The course is ready. The Markdown note editor and autosave come next."
              className="border-0 shadow-none"
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
