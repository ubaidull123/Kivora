import { useEffect, useRef, useState, type ReactNode } from "react";
import { Check, Copy, Terminal } from "lucide-react";

/* ------------------------------------------------------------------ reveal */

/**
 * Marks its content for the scroll-reveal transition. Content is visible by
 * default when IntersectionObserver is unavailable, so nothing can be hidden
 * permanently by a browser quirk.
 */
export function Reveal({
  children,
  delay = 0,
  className = "",
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
}) {
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node || typeof IntersectionObserver === "undefined") {
      node?.setAttribute("data-reveal", "shown");
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            node.setAttribute("data-reveal", "shown");
            observer.disconnect();
          }
        }
      },
      { rootMargin: "0px 0px -10% 0px", threshold: 0.1 },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      data-reveal=""
      className={className}
      style={delay ? { transitionDelay: `${delay}ms` } : undefined}
    >
      {children}
    </div>
  );
}

/* -------------------------------------------------------------- app window */

/**
 * The frame Kivora's own UI is shown in. Deliberately quiet: a hairline
 * border, a title bar with the product name, and a real screenshot.
 */
export function AppWindow({
  name,
  alt,
  caption,
  priority = false,
  className = "",
}: {
  /** Base name in /public/shots, without the width suffix. */
  name: string;
  alt: string;
  caption?: string;
  priority?: boolean;
  className?: string;
}) {
  const base = `/shots/${name}`;
  return (
    <figure className={className}>
      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-[0_24px_80px_-32px_rgba(0,0,0,0.9)] sm:rounded-2xl">
        <div className="flex items-center gap-2 border-b border-line bg-surface px-3.5 py-2.5 sm:px-4">
          <span aria-hidden className="flex gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-[#3a3f4c]" />
            <span className="h-2.5 w-2.5 rounded-full bg-[#3a3f4c]" />
            <span className="h-2.5 w-2.5 rounded-full bg-[#3a3f4c]" />
          </span>
          <span className="ml-1 truncate text-[11px] font-medium text-ink-muted">
            Kivora — Study workspace
          </span>
        </div>
        <img
          src={`${base}-1600.webp`}
          srcSet={`${base}-800.webp 800w, ${base}-1600.webp 1600w`}
          sizes="(min-width: 1200px) 1120px, (min-width: 768px) 90vw, 100vw"
          width={1600}
          height={1000}
          alt={alt}
          loading={priority ? "eager" : "lazy"}
          decoding={priority ? "sync" : "async"}
          fetchPriority={priority ? "high" : "auto"}
          className="block h-auto w-full"
        />
      </div>
      {caption ? (
        <figcaption className="mt-3 text-center text-[11.5px] text-ink-muted">
          {caption}
        </figcaption>
      ) : null}
    </figure>
  );
}

/* ------------------------------------------------------------- copy button */

export function CommandCopy({ command }: { command: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(command);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="flex items-center gap-2 rounded-lg border border-line bg-page/60 p-1.5 pl-3">
      <Terminal className="h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden />
      <code className="min-w-0 flex-1 overflow-x-auto whitespace-nowrap font-mono text-[11.5px] text-ink-soft">
        {command}
      </code>
      <button
        type="button"
        onClick={() => void copy()}
        aria-label={copied ? "Command copied" : "Copy install command"}
        className="inline-flex h-7 shrink-0 items-center gap-1.5 rounded-md border border-line px-2 text-[11px] font-medium text-ink-soft transition-colors hover:border-ink-muted hover:text-ink"
      >
        {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}

/* ------------------------------------------------------------------ shell */

export function Eyebrow({ children }: { children: ReactNode }) {
  return (
    <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-ink-muted">
      {children}
    </p>
  );
}
