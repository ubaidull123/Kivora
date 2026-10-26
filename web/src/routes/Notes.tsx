import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search, StickyNote } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { EmptyState } from "../components/EmptyState";
import { NoteList } from "../components/NoteRow";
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
import { api } from "../lib/api";

export default function Notes() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [courseFilter, setCourseFilter] = useState("");
  const [tagFilter, setTagFilter] = useState("");
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const courses = useQuery({ queryKey: ["courses"], queryFn: api.courses });
  const notes = useQuery({
    queryKey: ["notes", { course_id: courseFilter }],
    queryFn: () =>
      api.notes({ course_id: courseFilter || undefined, limit: 200 }),
  });

  const create = useMutation({
    mutationFn: () =>
      api.createNote({
        title: "Untitled",
        course_id: courseFilter || undefined,
      }),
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

  const timezone = config.data?.timezone ?? "UTC";
  const allNotes = notes.data ?? [];
  const allTags = [...new Set(allNotes.flatMap((note) => note.tags ?? []))].sort(
    (left, right) => left.localeCompare(right),
  );
  const filteredNotes = tagFilter
    ? allNotes.filter((note) =>
        (note.tags ?? []).some(
          (tag) => tag.toLowerCase() === tagFilter.toLowerCase(),
        ),
      )
    : allNotes;
  const visible = filteredNotes.slice((page - 1) * pageSize, page * pageSize);
  const grouped = new Map<string, { course: string; section: string; notes: typeof visible }>();
  for (const note of visible) {
    const course = note.course_name ?? "No course";
    const section = note.assignment_title
      ? `${note.assignment_title}${note.lecture_title ? ` · ${note.lecture_title}` : ""}`
      : note.lecture_title || "Course notes";
    const key = `${course}\u0000${section}`;
    const group = grouped.get(key) ?? { course, section, notes: [] };
    group.notes.push(note);
    grouped.set(key, group);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Notes"
        title="Notes"
        description="Auto-saved. Attach files anytime."
        actions={
          <>
            <Link to="/search">
              <Button variant="secondary">
                <Search className="h-4 w-4" />
                Search
              </Button>
            </Link>
            <Button onClick={() => create.mutate()} disabled={create.isPending}>
              {create.isPending ? <Spinner /> : <Plus className="h-4 w-4" />}
              New note
            </Button>
          </>
        }
      />

      <div className="flex flex-wrap gap-2">
        <Select
          aria-label="Filter notes by tag"
          value={tagFilter}
          onChange={(event) => {
            setTagFilter(event.target.value);
            setPage(1);
          }}
          className="w-auto min-w-36"
        >
          <option value="">All tags</option>
          {allTags.map((tag) => (
            <option key={tag} value={tag}>
              #{tag}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Filter notes by course"
          value={courseFilter}
          onChange={(event) => {
            setCourseFilter(event.target.value);
            setPage(1);
          }}
          className="w-auto min-w-44"
        >
          <option value="">All courses</option>
          {courses.data?.map((course) => (
            <option key={course.id} value={course.id}>
              {course.name}
            </option>
          ))}
        </Select>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Notes</CardTitle>
          <CardDescription>
            Newest first. Click a note to open the editor.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {notes.isPending ? (
            <div className="flex items-center gap-2 py-8 text-sm text-ink-3">
              <Spinner /> Loading notes…
            </div>
          ) : notes.isError ? (
            <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
              {notes.error.message}
            </p>
          ) : filteredNotes.length ? (
            <>
              <div className="space-y-5">
                {[...grouped.values()].map((group) => (
                  <section key={`${group.course}-${group.section}`}>
                    <div className="mb-2 flex flex-wrap items-center gap-2 border-b border-border pb-2">
                      <span className="text-xs font-semibold text-ink-1">{group.course}</span>
                      <span className="text-[11px] text-ink-3">/ {group.section}</span>
                    </div>
                    <NoteList notes={group.notes} timezone={timezone} />
                  </section>
                ))}
              </div>
              <Pagination
                page={page}
                pageSize={pageSize}
                total={filteredNotes.length}
                onPageChange={setPage}
                label="notes"
              />
            </>
          ) : allNotes.length ? (
            <p className="py-8 text-center text-sm text-ink-3">
              No notes match this tag.
            </p>
          ) : (
            <EmptyState
              icon={<StickyNote className="h-5 w-5" />}
              title="No notes yet"
              description="Start with the lecture you just sat through, or the reading you want to remember."
              action={
                <Button onClick={() => create.mutate()} disabled={create.isPending}>
                  <Plus className="h-4 w-4" />
                  Write a note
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
