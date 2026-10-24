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
        "flex flex-wrap items-end justify-between gap-x-8 gap-y-4",
        className,
      )}
    >
      <div className="min-w-0">
        {eyebrow ? (
          <p className="label-caps mb-2 flex items-center gap-2">
            <span
              aria-hidden
              className="inline-block h-px w-5 bg-border-strong"
            />
            {eyebrow}
          </p>
        ) : null}
        <h1 className="font-display text-[30px] font-semibold leading-[1.08] text-ink-1 md:text-[32px]">
          {title}
        </h1>
        {description ? (
          <p className="mt-2 max-w-[64ch] text-[13px] leading-6 text-ink-2">
            {description}
          </p>
        ) : null}
        {meta ? <div className="mt-3">{meta}</div> : null}
      </div>
      {actions ? (
        <div className="flex flex-wrap items-center gap-2 pb-0.5">{actions}</div>
      ) : null}
    </header>
  );
}
