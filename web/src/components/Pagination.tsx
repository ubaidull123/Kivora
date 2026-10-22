import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "./ui/Button";

export function Pagination({
  page,
  pageSize,
  total,
  onPageChange,
  label = "items",
}: {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
  label?: string;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const current = Math.min(page, pages);
  const noun =
    total === 1 && label.endsWith("s") ? label.slice(0, -1) : label;
  if (total <= pageSize) {
    return (
      <p className="text-xs text-ink-3">
        {total} {noun}
      </p>
    );
  }
  const start = (current - 1) * pageSize + 1;
  const end = Math.min(current * pageSize, total);
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-3">
      <p className="text-xs text-ink-3">
        {start}–{end} of {total} {noun}
      </p>
      <div className="flex items-center gap-2">
        <Button
          size="sm"
          variant="secondary"
          onClick={() => onPageChange(current - 1)}
          disabled={current <= 1}
          aria-label="Previous page"
        >
          <ChevronLeft className="h-3.5 w-3.5" />
          Previous
        </Button>
        <span className="min-w-16 text-center text-xs font-medium text-ink-2">
          {current} / {pages}
        </span>
        <Button
          size="sm"
          variant="secondary"
          onClick={() => onPageChange(current + 1)}
          disabled={current >= pages}
          aria-label="Next page"
        >
          Next
          <ChevronRight className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  );
}
