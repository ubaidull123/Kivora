import type { ReactNode } from "react";
import { cn } from "../lib/utils";

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  meta,
  className,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: ReactNode;
  meta?: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={cn(
        "flex flex-wrap items-center justify-between gap-x-6 gap-y-2",
        className,
      )}
    >
      <div className="min-w-0">
        {eyebrow ? (
          <p className="label-caps mb-1 flex items-center gap-1.5">
            <span
              aria-hidden
              className="inline-block h-px w-3 bg-border-strong"
            />
            {eyebrow}
          </p>
        ) : null}
        <h1 className="text-[25px] font-semibold leading-tight tracking-[-0.045em] text-ink-1 md:text-[27px]">
          {title}
        </h1>
        {description ? (
          <p className="mt-1 max-w-[64ch] text-xs leading-5 text-ink-3">
            {description}
          </p>
        ) : null}
        {meta ? <div className="mt-3">{meta}</div> : null}
      </div>
      {actions ? (
        <div className="flex flex-wrap items-center gap-2">{actions}</div>
      ) : null}
    </header>
  );
}
