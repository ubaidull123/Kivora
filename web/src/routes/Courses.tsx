import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, ChevronRight, Plus } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { CourseForm } from "../components/CourseForm";
import { EmptyState } from "../components/EmptyState";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { api, type CoursePayload } from "../lib/api";

export default function Courses() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [showForm, setShowForm] = useState(false);

  const courses = useQuery({ queryKey: ["courses"], queryFn: api.courses });

  const create = useMutation({
    mutationFn: (payload: CoursePayload) => api.createCourse(payload),
    onSuccess: (course) => {
      setShowForm(false);
      void queryClient.invalidateQueries({ queryKey: ["courses"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Course created");
      navigate(`/courses/${course.id}`);
    },
    onError: (error: Error) =>
      toast.error("Could not create the course", { description: error.message }),
  });

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-accent">Courses</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-ink-1">
            Your courses.
          </h1>
          <p className="mt-2 text-sm text-ink-2">
            Each course holds its assignments and notes.
          </p>
        </div>
        <Button onClick={() => setShowForm((value) => !value)}>
          <Plus className="h-4 w-4" />
          New course
        </Button>
      </section>

      {showForm ? (
        <Card>
          <CardHeader>
            <CardTitle>New course</CardTitle>
            <CardDescription>
              A name is enough. You can add the code and term later.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <CourseForm
              onSubmit={(payload) => create.mutate(payload)}
              onCancel={() => setShowForm(false)}
              submitting={create.isPending}
            />
          </CardContent>
        </Card>
      ) : null}

      {courses.isPending ? (
        <div className="flex items-center gap-2 py-8 text-sm text-ink-3">
          <Spinner /> Loading courses…
        </div>
      ) : courses.isError ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {courses.error.message}
        </p>
      ) : courses.data.length === 0 ? (
        <EmptyState
          icon={<BookOpen className="h-5 w-5" />}
          title="No courses yet"
          description="Add the first one to get started. You can edit the details later."
          action={
            <Button onClick={() => setShowForm(true)}>
              <Plus className="h-4 w-4" />
              Create a course
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {courses.data.map((course) => (
            <Link key={course.id} to={`/courses/${course.id}`}>
              <Card className="h-full overflow-hidden transition-colors hover:border-accent/40">
                <div
                  className="h-1.5 w-full"
                  style={{ backgroundColor: course.color }}
                />
                <CardContent className="p-5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-ink-1">
                        {course.name}
                      </p>
                      <p className="mt-0.5 text-xs text-ink-3">
                        {[course.code, course.term].filter(Boolean).join(" · ") ||
                          "No code yet"}
                      </p>
                    </div>
                    <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-ink-3" />
                  </div>
                  <div className="mt-5 flex items-center gap-4 text-xs text-ink-3">
                    <span>
                      {course.assignment_count} assignment
                      {course.assignment_count === 1 ? "" : "s"}
                    </span>
                    <span>{course.open_assignment_count} open</span>
                  </div>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
