import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  CheckCircle2,
  ExternalLink,
  FileText,
  Trash2,
  XCircle,
} from "lucide-react";
import { useState } from "react";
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
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { api, inlineDownloadUrl } from "../lib/api";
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

export default function Artifacts() {
  const queryClient = useQueryClient();
  const artifacts = useQuery({
    queryKey: ["artifacts"],
    queryFn: () => api.artifacts(500),
  });
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const allArtifacts = artifacts.data ?? [];
  const count = allArtifacts.length;
  const currentPage = Math.min(
    page,
    Math.max(1, Math.ceil(allArtifacts.length / pageSize)),
  );
  const visible = allArtifacts.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize,
  );
  const selected = allArtifacts.find((item) => item.id === pendingDelete);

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

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Files"
        title="Files you have made"
        description={
          count
            ? "Generated files, validated and kept on this device."
            : "Nothing generated yet. Create a file from the home screen."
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
        <CardHeader>
          <CardTitle>All files</CardTitle>
          <CardDescription>
            Every file is validated before it is saved here.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {artifacts.isPending ? (
            <div className="flex items-center gap-2 py-8 text-sm text-ink-3">
              <Spinner /> Loading files…
            </div>
          ) : artifacts.isError ? (
            <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
              {artifacts.error.message}
            </p>
          ) : allArtifacts.length ? (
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
                      onClick={() => setPendingDelete(artifact.id)}
                      aria-label={`Delete ${artifact.title}`}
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
                total={allArtifacts.length}
                onPageChange={setPage}
                label="files"
              />
            </>
          ) : (
            <div className="py-8 text-center">
              <p className="text-sm text-ink-2">No files yet.</p>
              <Link
                to="/"
                className="mt-2 inline-block text-sm font-medium text-accent hover:underline"
              >
                Create your first file
              </Link>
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
