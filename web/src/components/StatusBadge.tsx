import type {
  AssignmentPriority,
  AssignmentStatus,
} from "../lib/api";
import { Badge } from "./ui/Badge";

const STATUS_LABELS: Record<AssignmentStatus, string> = {
  todo: "To do",
  doing: "In progress",
  done: "Done",
};

const STATUS_VARIANTS: Record<
  AssignmentStatus,
  "neutral" | "accent" | "success"
> = {
  todo: "neutral",
  doing: "accent",
  done: "success",
};

const PRIORITY_LABELS: Record<AssignmentPriority, string> = {
  low: "Low",
  med: "Medium",
  high: "High",
};

const PRIORITY_VARIANTS: Record<
  AssignmentPriority,
  "neutral" | "warn" | "danger"
> = {
  low: "neutral",
  med: "warn",
  high: "danger",
};

export function StatusBadge({ status }: { status: AssignmentStatus }) {
  return (
    <Badge variant={STATUS_VARIANTS[status]}>{STATUS_LABELS[status]}</Badge>
  );
}

export function PriorityBadge({
  priority,
}: {
  priority: AssignmentPriority;
}) {
  return (
    <Badge variant={PRIORITY_VARIANTS[priority]}>
      {PRIORITY_LABELS[priority]}
    </Badge>
  );
}

export function StatusLabel({ status }: { status: AssignmentStatus }) {
  return <>{STATUS_LABELS[status]}</>;
}
