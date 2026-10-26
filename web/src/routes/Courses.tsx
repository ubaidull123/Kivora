import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, ChevronRight, Plus } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { CourseForm } from "../components/CourseForm";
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
import { Spinner } from "../components/ui/Spinner";
import { api, uploadTargetAttachment, type CoursePayload } from "../lib/api";

export default function Courses() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [showForm, setShowForm] = useState(false);
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const courses = useQuery({ queryKey: ["courses"], queryFn: api.courses });

  const create = useMutation({
    mutationFn: async ({ payload, files }: { payload: CoursePayload; files?: { courseBook: File | null; lectureSlides: File[] } }) => {
      const course = await api.createCourse(payload);
      if (files?.courseBook) await uploadTargetAttachment("course", course.id, files.courseBook, "course_book");
      for (const file of files?.lectureSlides ?? []) {
        await uploadTargetAttachment("course", course.id, file, "lecture_slides");
      }
      return course;
    },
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

  const allCourses = courses.data ?? [];
  const visible = allCourses.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Courses"
        title="Your courses"
        description="Your classes, assignments, and notes."
        actions={
          <Button onClick={() => setShowForm((value) => !value)}>
            <Plus className="h-4 w-4" />
            New course
          </Button>
        }
      />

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
              onSubmit={(payload, files) => create.mutate({ payload, files })}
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
        <>
          <Card>
            <CardContent className="py-1.5">
              <div className="divide-y divide-border">
                {visible.map((course) => (
                  <Link
                    key={course.id}
                    to={`/courses/${course.id}`}
                    className="group flex items-center gap-3 rounded-lg px-2 py-3 transition-colors hover:bg-surface-2"
                  >
                    <span
                      className="h-8 w-1 shrink-0 rounded-full"
                      style={{ backgroundColor: course.color }}
                    />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[13px] font-medium text-ink-1 group-hover:text-accent">
                        {course.name}
                      </p>
                      <p className="mt-0.5 truncate text-xs text-ink-3">
                        {[course.code, course.term].filter(Boolean).join(" · ") ||
                          "No code or term"}
                      </p>
                    </div>
                    <div className="hidden items-center gap-4 text-xs text-ink-3 sm:flex">
                      <span>
                        {course.assignment_count} assignment
                        {course.assignment_count === 1 ? "" : "s"}
                      </span>
                      <span className="text-ink-2">
                        {course.open_assignment_count} open
                      </span>
                    </div>
                    <ChevronRight className="h-4 w-4 shrink-0 text-ink-3" />
                  </Link>
                ))}
              </div>
            </CardContent>
          </Card>
          <Pagination
            page={page}
            pageSize={pageSize}
            total={allCourses.length}
            onPageChange={setPage}
            label="courses"
          />
        </>
      )}
    </div>
  );
}
