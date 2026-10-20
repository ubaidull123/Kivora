import { CheckSquare } from "lucide-react";
import { Link } from "react-router-dom";
import type { AssignmentSummary } from "../lib/api";
import { formatDue, isOverdue } from "../lib/time";
import { cn } from "../lib/utils";
import { PriorityBadge, StatusBadge } from "./StatusBadge";

export function AssignmentRow({
  assignment,
  timezone,
  showCourse = true,
}: {
  assignment: AssignmentSummary;
  timezone: string;
  showCourse?: boolean;
}) {
  const overdue =
    isOverdue(assignment.due_at) && assignment.status !== "done";

  return (
    <Link
      to={`/assignments/${assignment.id}`}
      className="group flex items-center gap-3 rounded-lg px-2 py-2.5 transition-colors hover:bg-surface-2"
    >
      <span
        className="h-8 w-1 shrink-0 rounded-full"
        style={{ backgroundColor: assignment.course_color }}
      />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="truncate text-sm font-medium text-ink-1 group-hover:text-accent">
            {assignment.title}
          </span>
          <PriorityBadge priority={assignment.priority} />
          <StatusBadge status={assignment.status} />
        </div>
        <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-ink-3">
          {showCourse ? <span>{assignment.course_name}</span> : null}
          <span className={overdue ? "text-danger" : ""}>
            {formatDue(assignment.due_at, timezone)}
          </span>
          {assignment.checklist_total > 0 ? (
            <span className="inline-flex items-center gap-1">
              <CheckSquare className="h-3 w-3" />
              {assignment.checklist_done}/{assignment.checklist_total}
            </span>
          ) : null}
        </div>
      </div>
    </Link>
  );
}

export function AssignmentList({
  assignments,
  timezone,
  showCourse = true,
  className,
}: {
  assignments: AssignmentSummary[];
  timezone: string;
  showCourse?: boolean;
  className?: string;
}) {
  return (
    <div className={cn("divide-y divide-border", className)}>
      {assignments.map((assignment) => (
        <AssignmentRow
          key={assignment.id}
          assignment={assignment}
          timezone={timezone}
          showCourse={showCourse}
        />
      ))}
    </div>
  );
}
