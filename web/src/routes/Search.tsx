import { useQuery } from "@tanstack/react-query";
import { BookOpen, FileText, ListChecks, Search as SearchIcon, X } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { SearchSnippet } from "../components/MarkdownView";
import { PageHeader } from "../components/PageHeader";
import { Pagination } from "../components/Pagination";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent } from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import { api, type SearchResult } from "../lib/api";
import { formatDue, formatNoteDate } from "../lib/time";

type Filter = "all" | "note" | "assignment" | "course";

const FILTERS: Array<{ value: Filter; label: string }> = [
  { value: "all", label: "All" },
  { value: "note", label: "Notes" },
  { value: "assignment", label: "Assignments" },
  { value: "course", label: "Courses" },
];

const KIND_META: Record<
  SearchResult["kind"],
  { label: string; variant: "accent" | "success" | "warn"; icon: typeof FileText }
> = {
  note: { label: "Note", variant: "accent", icon: FileText },
  assignment: { label: "Assignment", variant: "warn", icon: ListChecks },
  course: { label: "Course", variant: "success", icon: BookOpen },
};

function resultHref(result: SearchResult): string {
  if (result.kind === "note") return `/notes/${result.id}`;
  if (result.kind === "assignment") return `/assignments/${result.id}`;
  return `/courses/${result.id}`;
}

export default function SearchPage() {
  const [searchParams] = useSearchParams();
  const initial = searchParams.get("q") ?? "";
  const [query, setQuery] = useState(initial);
  const [debounced, setDebounced] = useState(initial.trim());
  const [filter, setFilter] = useState<Filter>("all");
  const [page, setPage] = useState(1);
  const pageSize = 15;

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebounced(query.trim());
    }, 200);
    return () => window.clearTimeout(timer);
  }, [query]);

  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const timezone = config.data?.timezone ?? "UTC";
  const enabled = debounced.length >= 2;
  const results = useQuery({
    queryKey: ["search", debounced, filter, page],
    queryFn: () =>
      api.search(
        debounced,
        filter === "all" ? undefined : [filter],
        pageSize,
        (page - 1) * pageSize,
      ),
    enabled,
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setDebounced(query.trim());
    setPage(1);
  }

  const items = results.data?.results ?? [];
  const total = results.data?.total ?? 0;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Search"
        title="Find what you wrote"
        description="Search notes, assignments, and courses. Results are ranked by relevance."
      />

      <form onSubmit={submit} className="relative">
        <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" />
        <Input
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setPage(1);
          }}
          placeholder="Search notes, assignments, courses"
          aria-label="Search"
          className="h-10 pl-9 pr-10"
          autoFocus
        />
        {query ? (
          <button
            type="button"
            onClick={() => setQuery("")}
            aria-label="Clear search"
            className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-ink-3 hover:bg-surface-2 hover:text-ink-1"
          >
            <X className="h-4 w-4" />
          </button>
        ) : null}
      </form>

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((item) => (
          <Button
            key={item.value}
            size="sm"
            variant={filter === item.value ? "primary" : "secondary"}
            onClick={() => {
              setFilter(item.value);
              setPage(1);
            }}
          >
            {item.label}
          </Button>
        ))}
      </div>

      {!enabled ? (
        <Card>
          <CardContent className="py-10 text-center">
            <SearchIcon className="mx-auto h-6 w-6 text-ink-3" />
            <p className="mt-3 text-sm font-medium text-ink-1">
              {query.trim().length === 1
                ? "Type at least two characters."
                : "Search across your work."}
            </p>
            <p className="mt-1 text-sm text-ink-3">
              A word from a note, an assignment title, or a course name is
              enough.
            </p>
          </CardContent>
        </Card>
      ) : results.isPending ? (
        <div className="flex items-center gap-2 py-8 text-sm text-ink-3">
          <Spinner /> Searching…
        </div>
      ) : results.isError ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {results.error.message}
        </p>
      ) : items.length === 0 ? (
        <Card>
          <CardContent className="py-10 text-center">
            <p className="text-sm font-medium text-ink-1">
              No matches for “{debounced}”
            </p>
            <p className="mt-1 text-sm text-ink-3">
              Try a shorter word, or check the spelling.
            </p>
            <Button
              variant="secondary"
              className="mt-4"
              onClick={() => setQuery("")}
            >
              Clear search
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {results.data?.fallback ? (
            <p className="rounded-lg bg-warn-soft px-3 py-2 text-sm text-warn">
              No exact full-text matches. Showing approximate substring matches.
            </p>
          ) : null}
          <Card>
            <CardContent className="space-y-3 py-3">
            <div className="divide-y divide-border">
              {items.map((result) => {
                const meta = KIND_META[result.kind];
                const Icon = meta.icon;
                return (
                  <Link
                    key={`${result.kind}-${result.id}`}
                    to={resultHref(result)}
                    className="group flex items-start gap-3 rounded-lg px-2 py-3 transition-colors hover:bg-surface-2"
                  >
                    <div className="mt-0.5 rounded-lg bg-surface-2 p-2 text-ink-2">
                      <Icon className="h-4 w-4" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="truncate text-sm font-medium text-ink-1 group-hover:text-accent">
                          {result.title}
                        </p>
                        <Badge variant={meta.variant}>{meta.label}</Badge>
                      </div>
                      <p className="mt-1 line-clamp-2 text-xs leading-5 text-ink-2">
                        <SearchSnippet text={result.snippet} />
                      </p>
                      <p className="mt-1 flex flex-wrap gap-2 text-xs text-ink-3">
                        {result.course_name ? (
                          <span>{result.course_name}</span>
                        ) : null}
                        {result.due_at ? (
                          <span>
                            due {formatDue(result.due_at, timezone)}
                          </span>
                        ) : null}
                        {result.updated_at ? (
                          <span>
                            updated{" "}
                            {formatNoteDate(result.updated_at, timezone)}
                          </span>
                        ) : null}
                      </p>
                    </div>
                  </Link>
                );
              })}
            </div>
            <Pagination
              page={page}
              pageSize={pageSize}
              total={total}
              onPageChange={setPage}
              label="results"
            />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
