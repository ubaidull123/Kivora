import type { HTMLAttributes } from "react";
import { cn } from "../../lib/utils";

type Variant = "neutral" | "accent" | "success" | "warn" | "danger";

const variants: Record<Variant, string> = {
  neutral: "bg-surface-2 text-ink-2",
  accent: "bg-accent-soft text-accent",
  success: "bg-success-soft text-success",
  warn: "bg-warn-soft text-warn",
  danger: "bg-danger-soft text-danger",
};

const dotColors: Record<Variant, string> = {
  neutral: "bg-ink-3",
  accent: "bg-accent",
  success: "bg-success",
  warn: "bg-warn",
  danger: "bg-danger",
};

export function Badge({
  className,
  variant = "neutral",
  dot = false,
  ...props
}: HTMLAttributes<HTMLSpanElement> & { variant?: Variant; dot?: boolean }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium leading-4",
        variants[variant],
        className,
      )}
      {...props}
    >
      {dot ? (
        <span
          aria-hidden
          className={cn("h-1.5 w-1.5 shrink-0 rounded-full", dotColors[variant])}
        />
      ) : null}
      {props.children}
    </span>
  );
}

/**
 * The shared status language: a filled dot with a soft ring, used in lists
 * and rows instead of a full badge where the label is already present.
 */
export function StatusDot({
  tone = "neutral",
  pulse = false,
  className,
}: {
  tone?: Variant;
  pulse?: boolean;
  className?: string;
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "inline-block h-2 w-2 shrink-0 rounded-full ring-4 ring-current/10",
        dotColors[tone],
        pulse && "animate-pulse",
        className,
      )}
    />
  );
}
