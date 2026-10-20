import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  CheckCircle2,
  FilePlus2,
  FileText,
  HardDrive,
  Sparkles,
  Wand2,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Field, Input, Textarea } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import { api, inlineDownloadUrl, type Artifact } from "../lib/api";
import { cn, formatBytes, formatRelative } from "../lib/utils";

const DEFAULT_REQUEST =
  "Make a short report outline for my course. Three sections, clear next steps.";

function StatCard({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: string;
  hint: string;
  icon: ReactNode;
}) {
  return (
    <Card>
      <CardContent className="flex items-start justify-between gap-4 pt-5">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-ink-3">
            {label}
          </p>
          <p className="mt-1 text-2xl font-semibold tracking-tight text-ink-1">
            {value}
          </p>
          <p className="mt-1 text-xs text-ink-3">{hint}</p>
        </div>
        <div className="rounded-lg bg-surface-2 p-2 text-ink-2">{icon}</div>
      </CardContent>
    </Card>
  );
}

function ResultCard({ artifact }: { artifact: Artifact }) {
  const previewable = ["pdf", "html", "md", "json", "csv"].includes(
    artifact.format,
  );

  return (
    <div className="rounded-xl border border-success/30 bg-success-soft/60 p-4">
      <div className="flex items-start gap-3">
        <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-success" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="truncate text-sm font-semibold text-ink-1">
              {artifact.title}
            </p>
            <Badge variant="success">{artifact.format.toUpperCase()}</Badge>
          </div>
          <p className="mt-1 text-xs text-ink-3">
            {formatBytes(artifact.size_bytes)} · validation{" "}
            {artifact.validation.ok ? "passed" : "has warnings"} ·{" "}
            {formatRelative(artifact.created_at)}
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <a
              href={artifact.download_url}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-accent px-3 text-xs font-medium text-paper hover:opacity-90"
            >
              <ArrowDownToLine className="h-3.5 w-3.5" />
              Download
            </a>
            {previewable ? (
              <a
                href={inlineDownloadUrl(artifact)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-3 text-xs font-medium text-ink-2 hover:bg-surface-2"
              >
                Preview
              </a>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Home() {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("Kivora sample");
  const [prompt, setPrompt] = useState(DEFAULT_REQUEST);
  const [format, setFormat] = useState("docx");
  const [lastArtifact, setLastArtifact] = useState<Artifact | null>(null);

  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const formats = useQuery({ queryKey: ["formats"], queryFn: api.formats });
  const artifacts = useQuery({ queryKey: ["artifacts"], queryFn: api.artifacts });
  const diagnostics = useQuery({
    queryKey: ["diagnostics"],
    queryFn: api.diagnostics,
  });

  const activeFormat =
    formats.data?.some((item) => item.format === format)
      ? format
      : (formats.data?.[0]?.format ?? format);

  const create = useMutation({
    mutationFn: () =>
      api.createArtifact({
        title: title.trim() || "Kivora sample",
        format: activeFormat,
        prompt: prompt.trim(),
      }),
    onSuccess: (artifact) => {
      setLastArtifact(artifact);
      void queryClient.invalidateQueries({ queryKey: ["artifacts"] });
      void queryClient.invalidateQueries({ queryKey: ["diagnostics"] });
      toast.success("File created", {
        description: `${artifact.title} · ${formatBytes(artifact.size_bytes)}`,
      });
    },
    onError: (error: Error) => {
      toast.error("Could not create the file", { description: error.message });
    },
  });

  const firstName =
    config.data?.profile_name?.trim().split(/\s+/)[0] || "there";
  const aiStatus = config.data?.ai.enabled
    ? config.data.ai.has_api_key ||
      config.data.ai.provider === "ollama" ||
      config.data.ai.provider === "lmstudio"
      ? "Configured"
      : "Needs a key"
    : "Off";
  const artifactCount = artifacts.data?.length ?? 0;
  const localBytes =
    (diagnostics.data?.database_bytes ?? 0) +
    (diagnostics.data?.artifacts_bytes ?? 0);

  return (
    <div className="space-y-8">
      <section>
        <p className="text-sm font-medium text-accent">Local workspace</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight text-ink-1">
          Good to see you, {firstName}.
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-ink-2">
          Kivora keeps your courses, assignments, and notes on this device. It
          can also turn a plain-language request into a real file you can hand
          in.
        </p>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label="Artifacts"
          value={String(artifactCount)}
          hint="Real files generated locally"
          icon={<FileText className="h-5 w-5" />}
        />
        <StatCard
          label="AI"
          value={aiStatus}
          hint="Optional · off by default"
          icon={<Sparkles className="h-5 w-5" />}
        />
        <StatCard
          label="Local data"
          value={formatBytes(localBytes)}
          hint="Database plus generated files"
          icon={<HardDrive className="h-5 w-5" />}
        />
      </section>

      <section className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Wand2 className="h-4 w-4 text-accent" />
              <CardTitle>Create a real file</CardTitle>
            </div>
            <CardDescription>
              Describe what you need. Kivora generates the file locally and
              validates it before saving.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Field label="Title" htmlFor="artifact-title">
              <Input
                id="artifact-title"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                maxLength={200}
                placeholder="Kivora sample"
              />
            </Field>

            <Field
              label="What should it contain?"
              htmlFor="artifact-prompt"
              hint="This first build uses a deterministic sample plan. AI planning arrives in Phase 4."
            >
              <Textarea
                id="artifact-prompt"
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                rows={4}
                maxLength={20_000}
              />
            </Field>

            <div className="space-y-2">
              <p className="text-sm font-medium text-ink-2">Format</p>
              <div className="flex flex-wrap gap-2">
                {formats.data?.map((item) => (
                  <button
                    key={item.format}
                    type="button"
                    onClick={() => setFormat(item.format)}
                    className={cn(
                      "rounded-lg border px-3 py-2 text-left text-xs transition-colors",
                      activeFormat === item.format
                        ? "border-accent bg-accent-soft text-accent"
                        : "border-border bg-surface-1 text-ink-2 hover:bg-surface-2",
                    )}
                  >
                    <span className="font-semibold">{item.label}</span>
                    <span className="ml-1 text-ink-3">{item.extension}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Button
                onClick={() => create.mutate()}
                disabled={create.isPending || !activeFormat}
              >
                {create.isPending ? (
                  <Spinner />
                ) : (
                  <FilePlus2 className="h-4 w-4" />
                )}
                {create.isPending ? "Creating…" : "Create file"}
              </Button>
              <p className="text-xs text-ink-3">
                Nothing leaves this device.
              </p>
            </div>

            {create.isError ? (
              <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
                {create.error.message}
              </p>
            ) : null}

            {lastArtifact ? <ResultCard artifact={lastArtifact} /> : null}
          </CardContent>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>What works now</CardTitle>
              <CardDescription>The Phase 0 foundation.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-ink-2">
              {[
                "SQLite database in your local data folder",
                "Real DOCX, PDF, Markdown, HTML, CSV, and JSON files",
                "Structural validation before a file is saved",
                "Dynamic AI provider settings with encrypted key storage",
                "The same UI in the desktop window and your browser",
              ].map((item) => (
                <div key={item} className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />
                  <span>{item}</span>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Recent artifacts</CardTitle>
              <CardDescription>
                {artifactCount
                  ? `${artifactCount} file${artifactCount === 1 ? "" : "s"} on this device.`
                  : "Nothing generated yet."}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {artifacts.isPending ? (
                <div className="flex items-center gap-2 text-sm text-ink-3">
                  <Spinner /> Loading artifacts…
                </div>
              ) : artifacts.data?.length ? (
                <ul className="divide-y divide-border">
                  {artifacts.data.slice(0, 5).map((artifact) => (
                    <li
                      key={artifact.id}
                      className="flex items-center justify-between gap-3 py-2.5"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm text-ink-1">
                          {artifact.title}
                        </p>
                        <p className="text-xs text-ink-3">
                          {artifact.format.toUpperCase()} ·{" "}
                          {formatBytes(artifact.size_bytes)} ·{" "}
                          {formatRelative(artifact.created_at)}
                        </p>
                      </div>
                      <a
                        href={artifact.download_url}
                        aria-label={`Download ${artifact.title}`}
                        className="rounded-lg p-2 text-ink-3 hover:bg-surface-2 hover:text-ink-1"
                      >
                        <ArrowDownToLine className="h-4 w-4" />
                      </a>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-ink-3">
                  Create your first file to see it here.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </section>
    </div>
  );
}
