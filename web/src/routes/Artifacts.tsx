import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  CheckCircle2,
  ExternalLink,
  FileText,
  Link2,
  Search,
  Trash2,
  X,
  XCircle,
} from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { PageHeader } from "../components/PageHeader";
import { Pagination } from "../components/Pagination";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { api, inlineDownloadUrl, type Artifact } from "../lib/api";
import { formatBytes, formatDate } from "../lib/utils";

const PREVIEWABLE = new Set([
  "pdf",
  "html",
  "md",
  "json",
  "csv",
  "svg",
  "mermaid",
  "ipynb",
  "py",
  "js",
  "ts",
  "sql",
]);

const CATEGORIES: Array<{
  id: string;
  label: string;
  formats: Set<string> | null;
}> = [
  { id: "all", label: "All files", formats: null },
  {
    id: "documents",
    label: "Documents",
    formats: new Set(["docx", "pdf", "md", "html"]),
  },
  { id: "slides", label: "Slides", formats: new Set(["pptx"] ) },
  { id: "data", label: "Data", formats: new Set(["csv", "json", "xlsx"]) },
  {
    id: "code",
    label: "Code & notebooks",
    formats: new Set(["py", "js", "ts", "sql", "ipynb"]),
  },
  {
    id: "visuals",
    label: "Images & diagrams",
    formats: new Set(["svg", "mermaid"]),
  },
  { id: "packages", label: "Packages", formats: new Set(["zip"]) },
];

const SORTS = [
  { id: "newest", label: "Newest first" },
  { id: "oldest", label: "Oldest first" },
  { id: "name", label: "Name A–Z" },
  { id: "size", label: "Largest first" },
  { id: "format", label: "Format A–Z" },
];

function categoryFor(format: string): string {
  const match = CATEGORIES.find(
    (category) => category.formats?.has(format) ?? false,
  );
  return match?.label ?? "Other";
}

function sortArtifacts(items: Artifact[], sort: string): Artifact[] {
  const copy = [...items];
  switch (sort) {
    case "oldest":
      return copy.sort((a, b) => a.created_at.localeCompare(b.created_at));
    case "name":
      return copy.sort((a, b) =>
        a.title.localeCompare(b.title, undefined, { sensitivity: "base" }),
      );
    case "size":
      return copy.sort((a, b) => b.size_bytes - a.size_bytes);
    case "format":
      return copy.sort(
        (a, b) =>
          a.format.localeCompare(b.format) || a.title.localeCompare(b.title),
      );
    default:
      return copy.sort((a, b) => b.created_at.localeCompare(a.created_at));
  }
}

export default function Artifacts() {
  const queryClient = useQueryClient();
  const artifacts = useQuery({
    queryKey: ["artifacts"],
    queryFn: () => api.artifacts(500),
  });
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [category, setCategory] = useState("all");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("newest");
  const pageSize = 15;

  const allArtifacts = useMemo(() => artifacts.data ?? [], [artifacts.data]);
  const activeCategory =
    CATEGORIES.find((item) => item.id === category) ?? CATEGORIES[0];

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return allArtifacts.filter((artifact) => {
      const inCategory =
        activeCategory.formats === null ||
        activeCategory.formats.has(artifact.format);
      const matches =
        !query ||
        artifact.title.toLowerCase().includes(query) ||
        artifact.format.toLowerCase().includes(query);
      return inCategory && matches;
    });
  }, [allArtifacts, activeCategory, search]);

  const sorted = useMemo(() => sortArtifacts(filtered, sort), [filtered, sort]);
  const currentPage = Math.min(
    page,
    Math.max(1, Math.ceil(sorted.length / pageSize)),
  );
  const visible = sorted.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize,
  );
  const selected = allArtifacts.find((item) => item.id === pendingDelete);
  const filtering = category !== "all" || Boolean(search.trim());

  const remove = useMutation({
    mutationFn: (id: string) => api.deleteArtifact(id),
    onSuccess: () => {
      setPendingDelete(null);
      void queryClient.invalidateQueries({ queryKey: ["artifacts"] });
      toast.success("Artifact deleted");
    },
    onError: (error: Error) =>
      toast.error("Could not delete the artifact", {
        description: error.message,
      }),
  });

  function categoryCount(id: string): number {
    const target = CATEGORIES.find((item) => item.id === id);
    if (!target?.formats) return allArtifacts.length;
    return allArtifacts.filter((item) => target.formats?.has(item.format))
      .length;
  }

  async function copyLink(artifact: Artifact) {
    const url = `${window.location.origin}${artifact.download_url}`;
    try {
      await navigator.clipboard.writeText(url);
      toast.success("Download link copied");
    } catch {
      toast.error("Could not copy the link", { description: url });
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Files"
        title="Files"
        description={
          allArtifacts.length
            ? "Created on this device."
            : "Create your first file from Home."
        }
        actions={
          <Link to="/">
            <Button variant="secondary">
              <FileText className="h-4 w-4" />
              Create a file
            </Button>
          </Link>
        }
      />

      <Card>
        <CardHeader className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <CardTitle>All files</CardTitle>
            <span className="text-xs text-ink-3">
              {sorted.length === allArtifacts.length
                ? `${allArtifacts.length} file${allArtifacts.length === 1 ? "" : "s"}`
                : `${sorted.length} of ${allArtifacts.length} files`}
            </span>
          </div>
          <div
            role="group"
            aria-label="Filter files by category"
            className="flex flex-wrap gap-1.5"
          >
            {CATEGORIES.map((item) => {
              const active = item.id === category;
              return (
                <button
                  key={item.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => {
                    setCategory(item.id);
                    setPage(1);
                  }}
                  className={
                    active
                      ? "inline-flex h-8 items-center gap-1.5 rounded-lg bg-ink-1 px-2.5 text-xs font-semibold text-paper"
                      : "inline-flex h-8 items-center gap-1.5 rounded-lg bg-surface-2 px-2.5 text-xs font-medium text-ink-2 transition-colors hover:bg-border hover:text-ink-1"
                  }
                >
                  {item.label}
                  <span
                    className={
                      active ? "text-[10px] text-paper/70" : "text-[10px] text-ink-3"
                    }
                  >
                    {categoryCount(item.id)}
                  </span>
                </button>
              );
            })}
          </div>
          <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_200px]">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-3" />
              <Input
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setPage(1);
                }}
                placeholder="Search by name or format"
                aria-label="Search files"
                className="pl-8 pr-8"
              />
              {search ? (
                <button
                  type="button"
                  onClick={() => {
                    setSearch("");
                    setPage(1);
                  }}
                  aria-label="Clear file search"
                  title="Clear search"
                  className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-ink-3 hover:bg-surface-2 hover:text-ink-1"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              ) : null}
            </div>
            <Select
              value={sort}
              onChange={(event) => {
                setSort(event.target.value);
                setPage(1);
              }}
              aria-label="Sort files"
            >
              {SORTS.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.label}
                </option>
              ))}
            </Select>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {artifacts.isPending ? (
            <div className="space-y-3" aria-label="Loading files" role="status">
              {Array.from({ length: 5 }).map((_, index) => (
                <div
                  key={index}
                  className="flex items-center gap-3 py-3"
                >
                  <div className="h-9 w-9 animate-pulse rounded-lg bg-surface-2" />
                  <div className="flex-1 space-y-2">
                    <div className="h-3 w-1/3 animate-pulse rounded bg-surface-2" />
                    <div className="h-2.5 w-1/4 animate-pulse rounded bg-surface-2" />
                  </div>
                </div>
              ))}
            </div>
          ) : artifacts.isError ? (
            <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
              {artifacts.error.message}
            </p>
          ) : sorted.length ? (
            <>
              <ul className="divide-y divide-border">
                {visible.map((artifact) => (
                  <li
                    key={artifact.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div className="flex min-w-0 items-start gap-3">
                      <div className="mt-0.5 rounded-lg bg-surface-2 p-2 text-ink-2">
                        <FileText className="h-4 w-4" />
                      </div>
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="truncate text-sm font-medium text-ink-1">
                            {artifact.title}
                          </p>
                          <Badge variant="accent">
                            {artifact.format.toUpperCase()}
                          </Badge>
                          <span className="text-[11px] text-ink-3">
                            {categoryFor(artifact.format)}
                          </span>
                          {artifact.validation.ok ? (
                            <span className="inline-flex items-center gap-1 text-xs text-success">
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              Validated
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-xs text-warn">
                              <XCircle className="h-3.5 w-3.5" />
                              Warning
                            </span>
                          )}
                        </div>
                        <p className="mt-0.5 text-xs text-ink-3">
                          {formatBytes(artifact.size_bytes)} ·{" "}
                          {formatDate(artifact.created_at)}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {PREVIEWABLE.has(artifact.format) ? (
                        <a
                          href={inlineDownloadUrl(artifact)}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-3 text-xs font-medium text-ink-2 hover:bg-surface-2"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                          Preview
                        </a>
                      ) : null}
                      <a
                        href={artifact.download_url}
                        className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-accent px-3 text-xs font-medium text-paper hover:opacity-90"
                      >
                        <ArrowDownToLine className="h-3.5 w-3.5" />
                        Download
                      </a>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => void copyLink(artifact)}
                        aria-label={`Copy link to ${artifact.title}`}
                        title="Copy download link"
                      >
                        <Link2 className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setPendingDelete(artifact.id)}
                        aria-label={`Delete ${artifact.title}`}
                        title="Delete file"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
              <Pagination
                page={currentPage}
                pageSize={pageSize}
                total={sorted.length}
                onPageChange={setPage}
                label="files"
              />
            </>
          ) : (
            <div className="py-8 text-center">
              <p className="text-sm text-ink-2">
                {filtering
                  ? "No files match this filter."
                  : "No files yet."}
              </p>
              {filtering ? (
                <button
                  type="button"
                  onClick={() => {
                    setCategory("all");
                    setSearch("");
                    setPage(1);
                  }}
                  className="mt-2 text-sm font-medium text-accent hover:underline"
                >
                  Clear filters
                </button>
              ) : (
                <Link
                  to="/"
                  className="mt-2 inline-block text-sm font-medium text-accent hover:underline"
                >
                  Create your first file
                </Link>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <ConfirmDialog
        open={Boolean(selected)}
        title={`Delete “${selected?.title ?? "this artifact"}”?`}
        description="The stored file will be removed from this device. Type the artifact title to confirm."
        confirmText={selected?.title ?? ""}
        busy={remove.isPending}
        onCancel={() => setPendingDelete(null)}
        onConfirm={() => selected && remove.mutate(selected.id)}
      />
    </div>
  );
}
