import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Database,
  Download,
  FileJson,
  FileSpreadsheet,
  RefreshCw,
  Trash2,
  Upload,
} from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog } from "./ConfirmDialog";
import { Button } from "./ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "./ui/Card";
import { Spinner } from "./ui/Spinner";
import {
  ApiError,
  api,
  importData,
  restoreBackup,
  type ConfigResponse,
  type ImportResult,
} from "../lib/api";
import { formatBytes, formatRelative } from "../lib/utils";

function importErrors(error: Error): string[] {
  if (!(error instanceof ApiError)) return [error.message];
  const detail = error.detail as
    | { errors?: Array<{ row?: string; message?: string }> }
    | undefined;
  if (!detail?.errors?.length) return [error.message];
  return detail.errors.slice(0, 8).map((item) =>
    item.row ? `${item.row}: ${item.message ?? "Invalid value"}` : item.message ?? "Invalid value",
  );
}

export function DataSettings() {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const restoreInputRef = useRef<HTMLInputElement>(null);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [issues, setIssues] = useState<string[]>([]);
  const [restoreFile, setRestoreFile] = useState<File | null>(null);
  const [restoreOpen, setRestoreOpen] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [backupToDelete, setBackupToDelete] = useState<string | null>(null);

  const summary = useQuery({
    queryKey: ["data-summary"],
    queryFn: api.dataSummary,
  });
  const config = useQuery({ queryKey: ["config"], queryFn: api.config });

  const backup = useMutation({
    mutationFn: api.createBackup,
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ["data-summary"] });
      toast.success("Backup created", { description: result.name });
    },
    onError: (error: Error) =>
      toast.error("Could not create the backup", {
        description: error.message,
      }),
  });

  const backupSettings = useMutation({
    mutationFn: (backupAuto: boolean) =>
      api.updateConfig({ backup_auto: backupAuto }),
    onMutate: async (backupAuto) => {
      await queryClient.cancelQueries({ queryKey: ["config"] });
      const previous = queryClient.getQueryData<ConfigResponse>(["config"]);
      if (previous) {
        queryClient.setQueryData<ConfigResponse>(["config"], {
          ...previous,
          backup_auto: backupAuto,
        });
      }
      return { previous };
    },
    onSuccess: () => {
      toast.success("Backup setting updated");
    },
    onError: (error: Error, _backupAuto, context) => {
      if (context?.previous) {
        queryClient.setQueryData(["config"], context.previous);
      }
      toast.error("Could not update the backup setting", {
        description: error.message,
      });
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
    },
  });

  const deleteBackup = useMutation({
    mutationFn: (name: string) => api.deleteBackup(name),
    onSuccess: () => {
      setBackupToDelete(null);
      void queryClient.invalidateQueries({ queryKey: ["data-summary"] });
      toast.success("Backup deleted");
    },
    onError: (error: Error) =>
      toast.error("Could not delete the backup", {
        description: error.message,
      }),
  });

  const importMutation = useMutation({
    mutationFn: (file: File) => importData(file),
    onSuccess: (result) => {
      setImportResult(result);
      setIssues([]);
      setImportFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      void queryClient.invalidateQueries();
      toast.success("Import complete", {
        description: `${result.courses_created} courses, ${result.assignments_created} assignments, ${result.notes_created} notes.`,
      });
    },
    onError: (error: Error) => {
      setImportResult(null);
      setIssues(importErrors(error));
      toast.error("Import not applied", { description: error.message });
    },
  });

  const restoreMutation = useMutation({
    mutationFn: (file: File) => restoreBackup(file),
    onSuccess: (result) => {
      setRestoreOpen(false);
      setRestoreFile(null);
      toast.success("Backup restored", { description: result.message });
      window.setTimeout(() => window.location.reload(), 800);
    },
    onError: (error: Error) => {
      setRestoreOpen(false);
      toast.error("Could not restore the backup", {
        description: error.message,
      });
    },
  });

  const resetMutation = useMutation({
    mutationFn: (confirmation: string) => api.resetData(confirmation),
    onSuccess: () => {
      setResetOpen(false);
      toast.success("Workspace reset");
      window.setTimeout(() => window.location.reload(), 600);
    },
    onError: (error: Error) =>
      toast.error("Could not reset the workspace", {
        description: error.message,
      }),
  });

  const counts = summary.data?.counts;
  const countText = counts
    ? [
        `${counts.courses} course${counts.courses === 1 ? "" : "s"}`,
        `${counts.assignments} assignment${counts.assignments === 1 ? "" : "s"}`,
        `${counts.notes} note${counts.notes === 1 ? "" : "s"}`,
      ].join(" · ")
    : "Loading counts…";

  return (
    <>
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-accent" />
            <CardTitle>Data &amp; backups</CardTitle>
          </div>
          <CardDescription>
            Export everything, import a previous workspace, or make a local
            backup before big changes. API keys are never included.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-border bg-surface-2/50 p-3">
              <p className="text-sm font-medium text-ink-1">Export</p>
              <p className="mt-1 text-xs text-ink-3">
                {countText}
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                <a href="/api/data/export/json" className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-3 text-xs font-medium text-ink-2 hover:bg-surface-2">
                  <FileJson className="h-3.5 w-3.5" />
                  JSON
                </a>
                <a href="/api/data/export/json?include_files=1" className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-3 text-xs font-medium text-ink-2 hover:bg-surface-2">
                  <FileJson className="h-3.5 w-3.5" />
                  JSON with files
                </a>
                <a href="/api/data/export/csv" className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-3 text-xs font-medium text-ink-2 hover:bg-surface-2">
                  <FileSpreadsheet className="h-3.5 w-3.5" />
                  Assignments CSV
                </a>
                <a href="/api/data/export/zip" className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-3 text-xs font-medium text-ink-2 hover:bg-surface-2">
                  <Download className="h-3.5 w-3.5" />
                  ZIP with files
                </a>
              </div>
            </div>

            <div className="rounded-lg border border-border bg-surface-2/50 p-3">
              <p className="text-sm font-medium text-ink-1">Import</p>
              <p className="mt-1 text-xs text-ink-3">
                JSON exports or an assignments CSV. Nothing is written until
                every row validates.
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".json,.csv"
                  aria-label="Import file"
                  className="hidden"
                  onChange={(event) => {
                    setImportFile(event.target.files?.[0] ?? null);
                    setImportResult(null);
                    setIssues([]);
                  }}
                />
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => fileInputRef.current?.click()}
                >
                  <Upload className="h-3.5 w-3.5" />
                  Choose file
                </Button>
                <span className="min-w-0 max-w-48 truncate text-xs text-ink-3">
                  {importFile?.name ?? "No file chosen"}
                </span>
                <Button
                  size="sm"
                  disabled={!importFile || importMutation.isPending}
                  onClick={() => importFile && importMutation.mutate(importFile)}
                >
                  {importMutation.isPending ? <Spinner /> : <Upload className="h-3.5 w-3.5" />}
                  Import
                </Button>
              </div>
              {importResult ? (
                <p className="mt-2 text-xs text-success">
                  Added {importResult.courses_created} courses,{" "}
                  {importResult.assignments_created} assignments,{" "}
                  {importResult.notes_created} notes
                  {importResult.attachments_created
                    ? `, ${importResult.attachments_created} attachments`
                    : ""}
                  {importResult.artifacts_created
                    ? `, ${importResult.artifacts_created} artifacts`
                    : ""}.{" "}
                  {importResult.courses_reused
                    ? `${importResult.courses_reused} existing courses reused. `
                    : ""}
                  {importResult.warnings.length
                    ? `${importResult.warnings.length} warning${importResult.warnings.length === 1 ? "" : "s"}.`
                    : ""}
                </p>
              ) : null}
              {issues.length ? (
                <ul className="mt-2 space-y-1 text-xs text-danger" role="alert">
                  {issues.map((issue) => (
                    <li key={issue}>{issue}</li>
                  ))}
                </ul>
              ) : null}
            </div>
          </div>

          <div className="rounded-lg border border-border p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-sm font-medium text-ink-1">Local backups</p>
                <p className="mt-1 text-xs text-ink-3">
                  A backup includes the SQLite database, artifacts, and attachments.
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => backup.mutate()}
                  disabled={backup.isPending}
                >
                  {backup.isPending ? <Spinner /> : <RefreshCw className="h-3.5 w-3.5" />}
                  Back up now
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => restoreInputRef.current?.click()}
                  disabled={restoreMutation.isPending}
                >
                  <Upload className="h-3.5 w-3.5" />
                  Restore
                </Button>
                <input
                  ref={restoreInputRef}
                  type="file"
                  accept=".zip"
                  aria-label="Backup file"
                  className="hidden"
                  onChange={(event) => {
                    const file = event.target.files?.[0] ?? null;
                    setRestoreFile(file);
                    if (file) setRestoreOpen(true);
                    event.target.value = "";
                  }}
                />
              </div>
            </div>
            <label className="mt-3 flex items-start gap-2 rounded-md bg-surface-2/50 p-2.5 text-xs">
              <input
                type="checkbox"
                checked={Boolean(config.data?.backup_auto)}
                onChange={(event) => backupSettings.mutate(event.target.checked)}
                disabled={config.isPending || backupSettings.isPending}
                className="mt-0.5 h-3.5 w-3.5 shrink-0 accent-accent"
              />
              <span>
                <span className="block font-medium text-ink-1">
                  Automatic safety backup
                </span>
                <span className="mt-0.5 block text-ink-3">
                  Runs when Kivora starts, at most once a day. Keeps the newest{" "}
                  {config.data?.backup_keep ?? 10} backups.
                </span>
              </span>
            </label>
            {summary.data?.backups.length ? (
              <ul className="mt-3 divide-y divide-border">
                {summary.data.backups.map((item) => (
                  <li key={item.name} className="flex flex-wrap items-center justify-between gap-2 py-2">
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium text-ink-1">
                        {item.name}
                      </p>
                      <p className="text-[11px] text-ink-3">
                        {formatBytes(item.size_bytes)} · {formatRelative(item.created_at)}
                      </p>
                    </div>
                    <div className="flex gap-1.5">
                      <a
                        href={item.download_url}
                        className="inline-flex h-7 items-center gap-1 rounded-md border border-border px-2 text-[11px] font-medium text-ink-2 hover:bg-surface-2"
                      >
                        <Download className="h-3 w-3" />
                        Download
                      </a>
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-label={`Delete backup ${item.name}`}
                        onClick={() => setBackupToDelete(item.name)}
                        disabled={deleteBackup.isPending}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-xs text-ink-3">No backups yet.</p>
            )}
          </div>

          <div className="rounded-lg border border-danger/30 bg-danger-soft/40 p-3">
            <p className="text-sm font-medium text-danger">Reset this workspace</p>
            <p className="mt-1 text-xs text-ink-2">
              Removes the database, artifacts, attachments, backups, and AI key.
              This cannot be undone.
            </p>
            <Button
              variant="danger"
              size="sm"
              className="mt-3"
              onClick={() => setResetOpen(true)}
            >
              <Trash2 className="h-3.5 w-3.5" />
              Reset workspace
            </Button>
          </div>
        </CardContent>
      </Card>

      <ConfirmDialog
        open={restoreOpen}
        title="Restore this backup?"
        description="The current database and files will be replaced. Kivora creates a safety backup first. Reload the window after the restore completes."
        confirmText="RESTORE"
        confirmLabel="Restore backup"
        busy={restoreMutation.isPending}
        onCancel={() => {
          setRestoreOpen(false);
          setRestoreFile(null);
        }}
        onConfirm={() => restoreFile && restoreMutation.mutate(restoreFile)}
      />
      <ConfirmDialog
        open={Boolean(backupToDelete)}
        title="Delete this backup?"
        description="The backup file will be removed from this device. Other backups and your current workspace are unaffected."
        confirmText="DELETE"
        confirmLabel="Delete backup"
        busy={deleteBackup.isPending}
        onCancel={() => setBackupToDelete(null)}
        onConfirm={() => {
          if (backupToDelete) deleteBackup.mutate(backupToDelete);
        }}
      />
      <ConfirmDialog
        open={resetOpen}
        title="Reset the whole workspace?"
        description="Every course, assignment, note, artifact, attachment, backup, and the stored AI key will be removed. Type the phrase exactly to continue."
        confirmText="DELETE ALL DATA"
        confirmLabel="Reset workspace"
        busy={resetMutation.isPending}
        onCancel={() => setResetOpen(false)}
        onConfirm={() => resetMutation.mutate("DELETE ALL DATA")}
      />
    </>
  );
}
