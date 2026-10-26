import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ListChecks, Plus } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { AssignmentForm } from "../components/AssignmentForm";
import { AssignmentList } from "../components/AssignmentRow";
import { EmptyState } from "../components/EmptyState";
import { PageHeader } from "../components/PageHeader";
import { Pagination } from "../components/Pagination";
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
  type AssignmentStatus,
} from "../lib/api";

export default function Assignments() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [courseFilter, setCourseFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<AssignmentStatus | "">("");
  const [showForm, setShowForm] = useState(false);
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const courses = useQuery({ queryKey: ["courses"], queryFn: api.courses });
  const assignments = useQuery({
    queryKey: [
      "assignments",
      { course_id: courseFilter, status: statusFilter },
    ],
    queryFn: () =>
      api.assignments({
        course_id: courseFilter || undefined,
        status: statusFilter || undefined,
      }),
  });

  const create = useMutation({
    mutationFn: async ({ payload, files }: { payload: AssignmentPayload; files?: File[] }) => {
      const assignment = await api.createAssignment(payload);
      for (const file of files ?? []) {
        await uploadTargetAttachment("assignment", assignment.id, file, "assignment_brief");
      }
      return assignment;
    },
    onSuccess: (assignment) => {
      setShowForm(false);
      void queryClient.invalidateQueries({ queryKey: ["assignments"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Assignment created");
      navigate(`/assignments/${assignment.id}`);
    },
    onError: (error: Error) =>
      toast.error("Could not create the assignment", {
        description: error.message,
      }),
  });

  const timezone = config.data?.timezone ?? "UTC";
  const courseList = courses.data ?? [];
  const canCreate = courseList.length > 0;
  const allAssignments = assignments.data ?? [];
  const visible = allAssignments.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Assignments"
        title="Assignments"
        description="Sorted by deadline."
        actions={
          <Button
            onClick={() => setShowForm((value) => !value)}
            disabled={!canCreate}
          >
            <Plus className="h-4 w-4" />
            New assignment
          </Button>
        }
      />

      {showForm && canCreate ? (
        <Card>
          <CardHeader>
            <CardTitle>New assignment</CardTitle>
            <CardDescription>
              Choose a course, a due date, and an optional checklist.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <AssignmentForm
              courses={courseList}
              timezone={timezone}
              defaultCourseId={courseFilter || undefined}
              onSubmit={(payload, files) => create.mutate({ payload, files })}
              onCancel={() => setShowForm(false)}
              submitting={create.isPending}
            />
          </CardContent>
        </Card>
      ) : null}

      {!canCreate && !courses.isPending ? (
        <p className="rounded-lg bg-warn-soft px-3 py-2 text-sm text-warn">
          Create a course first.{" "}
          <Link to="/courses" className="font-medium underline">
            Go to courses
          </Link>
        </p>
      ) : null}

      <div className="flex flex-wrap gap-2">
        <Select
          aria-label="Filter by course"
          value={courseFilter}
          onChange={(event) => {
            setCourseFilter(event.target.value);
            setPage(1);
          }}
          className="w-auto min-w-40"
        >
          <option value="">All courses</option>
          {courseList.map((course) => (
            <option key={course.id} value={course.id}>
              {course.name}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(event) => {
            setStatusFilter(event.target.value as AssignmentStatus | "");
            setPage(1);
          }}
          className="w-auto min-w-36"
        >
          <option value="">All statuses</option>
          <option value="todo">To do</option>
          <option value="doing">In progress</option>
          <option value="done">Done</option>
        </Select>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Assignments</CardTitle>
          <CardDescription>
            {allAssignments.length
              ? "Click any row to open it."
              : "No assignments match these filters."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {assignments.isPending ? (
            <div className="flex items-center gap-2 py-8 text-sm text-ink-3">
              <Spinner /> Loading assignments…
            </div>
          ) : assignments.isError ? (
            <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
              {assignments.error.message}
            </p>
          ) : allAssignments.length ? (
            <AssignmentList assignments={visible} timezone={timezone} />
          ) : (
            <EmptyState
              icon={<ListChecks className="h-5 w-5" />}
              title="No assignments here"
              description="When you add one, it shows up here and on your calendar."
              action={
                canCreate ? (
                  <Button onClick={() => setShowForm(true)}>
                    <Plus className="h-4 w-4" />
                    Add an assignment
                  </Button>
                ) : undefined
              }
              className="border-0 shadow-none"
            />
          )}
          {allAssignments.length ? (
            <Pagination
              page={page}
              pageSize={pageSize}
              total={allAssignments.length}
              onPageChange={setPage}
              label="assignments"
            />
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}
