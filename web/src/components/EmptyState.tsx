import type { ReactNode } from "react";
import { cn } from "../lib/utils";
import { Card, CardContent } from "./ui/Card";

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
    <Card className={cn("border-dashed shadow-none", className)}>
      <CardContent className="flex flex-col items-center py-10 text-center">
        {icon ? (
          <div className="mb-3 rounded-xl bg-surface-2 p-3 text-ink-2">
            {icon}
          </div>
        ) : null}
        <h3 className="text-sm font-semibold text-ink-1">{title}</h3>
        <p className="mt-1 max-w-md text-sm text-ink-3">{description}</p>
        {action ? <div className="mt-4">{action}</div> : null}
      </CardContent>
    </Card>
  );
}
