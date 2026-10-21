import type { ReactNode } from "react";
import { cn } from "../lib/utils";

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center rounded-xl border border-dashed border-border px-5 py-10 text-center",
        className,
      )}
    >
      {icon ? <div className="mb-3 text-ink-3">{icon}</div> : null}
      <h3 className="text-sm font-semibold text-ink-1">{title}</h3>
      <p className="mt-1 max-w-sm text-[13px] leading-5 text-ink-3">
        {description}
      </p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
