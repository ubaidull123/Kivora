import { CheckSquare, ChevronDown, ChevronUp, GripVertical } from "lucide-react";
import type { DragEvent } from "react";
import { Link } from "react-router-dom";
import type { AssignmentSummary } from "../lib/api";
import { formatDue, isOverdue } from "../lib/time";
import { cn } from "../lib/utils";
import { PriorityBadge, StatusBadge } from "./StatusBadge";

export function AssignmentRow({
  assignment,
  timezone,
  showCourse = true,
  draggable = false,
  onDrop,
  onMove,
  canMoveUp = false,
  canMoveDown = false,
}: {
  assignment: AssignmentSummary;
  timezone: string;
  showCourse?: boolean;
  draggable?: boolean;
  onDrop?: (sourceId: string) => void;
  onMove?: (assignmentId: string, direction: -1 | 1) => void;
  canMoveUp?: boolean;
  canMoveDown?: boolean;
}) {
  const overdue =
    isOverdue(assignment.due_at) && assignment.status !== "done";

  function handleDragStart(event: DragEvent<HTMLSpanElement>) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", assignment.id);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    const sourceId = event.dataTransfer.getData("text/plain");
    if (sourceId && sourceId !== assignment.id) onDrop?.(sourceId);
  }

  return (
    <div
      className="group flex items-center gap-1 rounded-lg px-2 py-2.5 transition-colors hover:bg-surface-2"
      onDragOver={(event) => {
        if (draggable) event.preventDefault();
      }}
      onDrop={handleDrop}
    >
      {draggable ? (
        <span
          draggable
          onDragStart={handleDragStart}
          aria-hidden="true"
          title="Drag to reorder"
          className="cursor-grab rounded p-1 text-ink-3 active:cursor-grabbing"
        >
          <GripVertical className="h-4 w-4" />
        </span>
      ) : null}
      <Link
        to={`/assignments/${assignment.id}`}
        className="flex min-w-0 flex-1 items-center gap-3 rounded-md focus-visible:outline-none"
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
      {draggable && onMove ? (
        <div className="flex shrink-0 gap-0.5">
          <button
            type="button"
            aria-label={`Move ${assignment.title} up`}
            onClick={() => onMove(assignment.id, -1)}
            disabled={!canMoveUp}
            className="rounded-md p-1.5 text-ink-2 hover:bg-surface-1 hover:text-ink-1 disabled:cursor-not-allowed disabled:opacity-30"
          >
            <ChevronUp className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            aria-label={`Move ${assignment.title} down`}
            onClick={() => onMove(assignment.id, 1)}
            disabled={!canMoveDown}
            className="rounded-md p-1.5 text-ink-2 hover:bg-surface-1 hover:text-ink-1 disabled:cursor-not-allowed disabled:opacity-30"
          >
            <ChevronDown className="h-3.5 w-3.5" />
          </button>
        </div>
      ) : null}
    </div>
  );
}

export function AssignmentList({
  assignments,
  timezone,
  showCourse = true,
  className,
  manual = false,
  onReorder,
  onMove,
  startIndex = 0,
  total = assignments.length,
}: {
  assignments: AssignmentSummary[];
  timezone: string;
  showCourse?: boolean;
  className?: string;
  manual?: boolean;
  onReorder?: (sourceId: string, targetId: string) => void;
  onMove?: (assignmentId: string, direction: -1 | 1) => void;
  startIndex?: number;
  total?: number;
}) {
  return (
    <div className={cn("divide-y divide-border", className)}>
      {assignments.map((assignment, index) => (
        <AssignmentRow
          key={assignment.id}
          assignment={assignment}
          timezone={timezone}
          showCourse={showCourse}
          draggable={manual}
          onDrop={
            manual && onReorder
              ? (sourceId) => onReorder(sourceId, assignment.id)
              : undefined
          }
          onMove={manual ? onMove : undefined}
          canMoveUp={startIndex + index > 0}
          canMoveDown={startIndex + index < total - 1}
        />
      ))}
    </div>
  );
}
