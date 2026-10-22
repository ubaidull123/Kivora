import { Paperclip } from "lucide-react";
import { Link } from "react-router-dom";
import type { NoteSummary } from "../lib/api";
import { formatNoteDate } from "../lib/time";
import { cn } from "../lib/utils";

export function NoteRow({
  note,
  timezone,
  showCourse = true,
}: {
  note: NoteSummary;
  timezone: string;
  showCourse?: boolean;
}) {
  return (
    <Link
      to={`/notes/${note.id}`}
      className="group flex items-center gap-3 rounded-lg px-2 py-2.5 transition-colors hover:bg-surface-2"
    >
      <span
        className="h-8 w-1 shrink-0 rounded-full"
        style={{
          backgroundColor: note.course_color ?? "var(--k-border)",
        }}
      />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <p className="truncate text-sm font-medium text-ink-1 group-hover:text-accent">
            {note.title}
          </p>
          {note.has_attachment ? (
            <Paperclip className="h-3.5 w-3.5 shrink-0 text-ink-3" />
          ) : null}
        </div>
        <p className="mt-0.5 truncate text-xs text-ink-3">
          {[
            showCourse ? note.course_name : null,
            note.assignment_title,
            formatNoteDate(note.updated_at, timezone),
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
        {note.tags?.length ? (
          <p className="mt-1 flex flex-wrap gap-1 text-[10px] text-ink-3">
            {note.tags.slice(0, 3).map((tag) => (
              <span key={tag} className="rounded bg-surface-2 px-1.5 py-0.5">
                #{tag}
              </span>
            ))}
            {note.tags.length > 3 ? <span>+{note.tags.length - 3}</span> : null}
          </p>
        ) : null}
      </div>
    </Link>
  );
}

export function NoteList({
  notes,
  timezone,
  showCourse = true,
  className,
}: {
  notes: NoteSummary[];
  timezone: string;
  showCourse?: boolean;
  className?: string;
}) {
  return (
    <div className={cn("divide-y divide-border", className)}>
      {notes.map((note) => (
        <NoteRow
          key={note.id}
          note={note}
          timezone={timezone}
          showCourse={showCourse}
        />
      ))}
    </div>
  );
}
