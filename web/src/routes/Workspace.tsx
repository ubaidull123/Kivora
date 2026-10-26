import { useQuery } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  ArrowRight,
  Code2,
  ExternalLink,
  FileText,
  FolderOpen,
  Presentation,
  Settings2,
  Sparkles,
  Table2,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, NavLink, useParams, useSearchParams } from "react-router-dom";
import { EmptyState } from "../components/EmptyState";
import { PageHeader } from "../components/PageHeader";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "../components/ui/Card";
import { Field, Select } from "../components/ui/Input";
import { api, inlineDownloadUrl, type Artifact } from "../lib/api";
import { formatBytes, formatDate } from "../lib/utils";

const WORKSPACES = {
  slides: {
    label: "Slides",
    description: "Plan and build presentations.",
    formats: new Set(["pptx"]),
    action: "Start a presentation",
    preferenceLabel: "Presentation workflow",
    options: ["Outline first", "Draft slides", "Review a deck"],
    Icon: Presentation,
  },
  documents: {
    label: "Documents",
    description: "Draft reports, essays, and study guides.",
    formats: new Set(["docx", "pdf", "md", "html"]),
    action: "Start a document",
    preferenceLabel: "Writing workflow",
    options: ["Outline first", "Draft from a brief", "Edit existing writing"],
    Icon: FileText,
  },
  data: {
    label: "Data",
    description: "Explore datasets and spreadsheets.",
    formats: new Set(["csv", "json", "xlsx"]),
    action: "Analyze data",
    preferenceLabel: "Analysis workflow",
    options: ["Summarize first", "Find patterns", "Build a visualization"],
    Icon: Table2,
  },
  code: {
    label: "Code",
    description: "Write, review, and understand code.",
    formats: new Set(["py", "js", "ts", "sql", "ipynb"]),
    action: "Work on code",
    preferenceLabel: "Code workflow",
    options: ["Explain before changing", "Plan then implement", "Review existing code"],
    Icon: Code2,
  },
} as const;

type WorkspaceId = keyof typeof WORKSPACES;
type WorkspaceTab = "overview" | "files" | "settings";
type Preferences = Partial<Record<WorkspaceId, string>>;
const PREFERENCES_KEY = "kivora:workspace-preferences";
const PREVIEWABLE = new Set(["pdf", "html", "md", "json", "csv", "svg", "mermaid", "ipynb", "py", "js", "ts", "sql"]);

function readPreferences(): Preferences {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(PREFERENCES_KEY) ?? "{}");
    return value && typeof value === "object" ? value as Preferences : {};
  } catch {
    return {};
  }
}

function sortRecent(files: Artifact[]): Artifact[] {
  return [...files].sort((a, b) => b.created_at.localeCompare(a.created_at));
}

function FileRows({ files }: { files: Artifact[] }) {
  if (!files.length) {
    return (
      <EmptyState
        icon={<FolderOpen className="h-5 w-5" />}
        title="No files here yet"
        description="Files created in this workspace will appear here."
      />
    );
  }
  return (
    <ul className="divide-y divide-border">
      {files.map((file) => (
        <li key={file.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
          <div className="flex min-w-0 items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-2 text-ink-2">
              <FileText className="h-4 w-4" />
            </span>
            <span className="min-w-0">
              <span className="block truncate text-sm font-medium text-ink-1">{file.title}</span>
              <span className="text-xs text-ink-3">{formatBytes(file.size_bytes)} · {formatDate(file.created_at)}</span>
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant="accent">{file.format.toUpperCase()}</Badge>
            {PREVIEWABLE.has(file.format) ? <a href={inlineDownloadUrl(file)} target="_blank" rel="noreferrer" className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-2.5 text-xs font-medium text-ink-2 hover:bg-surface-2"><ExternalLink className="h-3.5 w-3.5" /> Preview</a> : null}
            <a href={file.download_url} className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-2.5 text-xs font-medium text-ink-2 hover:bg-surface-2">
              <ArrowDownToLine className="h-3.5 w-3.5" /> Download
            </a>
          </div>
        </li>
      ))}
    </ul>
  );
}

export default function Workspace() {
  const { workspaceId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const id = workspaceId as WorkspaceId;
  const workspace = WORKSPACES[id];
  const tab = (searchParams.get("tab") ?? "overview") as WorkspaceTab;
  const [preferences, setPreferences] = useState<Preferences>(readPreferences);
  const artifacts = useQuery({ queryKey: ["artifacts"], queryFn: () => api.artifacts(500) });
  const files = useMemo(
    () => sortRecent((artifacts.data ?? []).filter((file) => workspace?.formats.has(file.format))),
    [artifacts.data, workspace],
  );

  useEffect(() => {
    try {
      localStorage.setItem(PREFERENCES_KEY, JSON.stringify(preferences));
    } catch {
      // The preference is optional; an unavailable storage area must not block the workspace.
    }
  }, [preferences]);

  if (!workspace) {
    return <EmptyState title="Workspace not found" description="Choose a workspace from the sidebar." action={<Link to="/workspaces/slides" className="text-sm font-medium text-accent hover:underline">Open Slides</Link>} />;
  }

  const Icon = workspace.Icon;
  const agentUrl = `/assistant?workspace=${id}&workflow=${encodeURIComponent(preferences[id] ?? workspace.options[0])}`;
  const tabs: Array<{ id: WorkspaceTab; label: string; icon: typeof FolderOpen }> = [
    { id: "overview", label: "Overview", icon: FolderOpen },
    { id: "files", label: "Files", icon: FileText },
    { id: "settings", label: "Settings", icon: Settings2 },
  ];
  const selectedTab: WorkspaceTab = tabs.some((item) => item.id === tab) ? tab : "overview";
  const setTab = (next: WorkspaceTab) => {
    const params = new URLSearchParams(searchParams);
    if (next === "overview") params.delete("tab");
    else params.set("tab", next);
    setSearchParams(params);
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Workspace"
        title={workspace.label}
        description={workspace.description}
        meta={
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="accent">{files.length} {files.length === 1 ? "file" : "files"}</Badge>
          </div>
        }
        actions={<Link to={agentUrl}><Button><Sparkles className="h-4 w-4" /> {workspace.action}</Button></Link>}
      />

      <nav aria-label={`${workspace.label} workspace sections`} className="flex w-fit max-w-full gap-1 overflow-x-auto rounded-2xl border border-border/70 bg-surface-1 p-1 shadow-[var(--k-shadow-soft)]">
        {tabs.map((item) => {
          const TabIcon = item.icon;
          const active = selectedTab === item.id;
          return (
            <button key={item.id} type="button" aria-current={active ? "page" : undefined} onClick={() => setTab(item.id)} className={`inline-flex h-9 shrink-0 items-center gap-2 rounded-xl px-3 text-xs font-semibold transition-colors ${active ? "bg-accent text-paper shadow-sm" : "text-ink-3 hover:bg-surface-2 hover:text-ink-1"}`}>
              <TabIcon className="h-4 w-4" /> {item.label}
            </button>
          );
        })}
      </nav>

      {selectedTab === "overview" ? (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(250px,0.8fr)]">
          <Card className="overflow-hidden">
            <CardHeader className="flex flex-row items-center justify-between gap-3">
              <CardTitle>Recent {workspace.label.toLowerCase()}</CardTitle>
              <button type="button" onClick={() => setTab("files")} className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline">View files <ArrowRight className="h-3.5 w-3.5" /></button>
            </CardHeader>
            <CardContent>
              {artifacts.isPending ? <p role="status" className="py-8 text-center text-sm text-ink-3">Loading workspace files…</p> : artifacts.isError ? <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">{artifacts.error.message}</p> : <FileRows files={files.slice(0, 5)} />}
            </CardContent>
          </Card>
          <Card className="overflow-hidden">
            <CardHeader><CardTitle>Work with Kivora</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <p className="text-sm leading-6 text-ink-2">Kivora Chat can help plan, create, and review {workspace.label.toLowerCase()} work.</p>
              <p className="rounded-xl bg-accent-soft/70 px-3 py-2 text-xs text-ink-2">Starting style: <span className="font-semibold text-ink-1">{preferences[id] ?? workspace.options[0]}</span></p>
              <Link to={agentUrl}><Button variant="secondary" className="w-full"><Sparkles className="h-4 w-4" /> Open Chat</Button></Link>
            </CardContent>
          </Card>
          <Card className="border-accent/20 bg-accent-soft/35 lg:col-span-2">
            <CardContent className="flex flex-wrap items-center justify-between gap-4 py-5">
              <div className="flex items-start gap-3"><span className="rounded-lg bg-accent-soft p-2 text-accent"><Icon className="h-5 w-5" /></span><div><h2 className="text-sm font-semibold text-ink-1">Start with a focused workflow</h2><p className="mt-1 text-sm text-ink-2">Kivora’s shared Agent can help plan, create, or review work for {workspace.label.toLowerCase()}.</p></div></div>
              <Link to={agentUrl}><Button variant="secondary">Continue in Chat <ArrowRight className="h-4 w-4" /></Button></Link>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {selectedTab === "files" ? (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-3"><CardTitle>{workspace.label} files</CardTitle><Link to="/artifacts" className="text-xs font-medium text-accent hover:underline">Browse all files</Link></CardHeader>
          <CardContent>
            {artifacts.isPending ? <p role="status" className="py-8 text-center text-sm text-ink-3">Loading workspace files…</p> : artifacts.isError ? <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">{artifacts.error.message}</p> : <FileRows files={files} />}
          </CardContent>
        </Card>
      ) : null}

      {selectedTab === "settings" ? (
        <Card>
          <CardHeader><CardTitle>{workspace.label} preferences</CardTitle></CardHeader>
          <CardContent className="max-w-xl space-y-5">
            <p className="text-sm leading-6 text-ink-2">These preferences guide {workspace.label.toLowerCase()} work on this device. Model and provider settings are managed in Settings.</p>
            <Field label={workspace.preferenceLabel} htmlFor={`${id}-workflow`}>
              <Select id={`${id}-workflow`} value={preferences[id] ?? workspace.options[0]} onChange={(event) => setPreferences((current) => ({ ...current, [id]: event.target.value }))}>
                {workspace.options.map((option) => <option key={option}>{option}</option>)}
              </Select>
            </Field>
            <div className="flex flex-wrap gap-2">
              <Link to={agentUrl}><Button variant="secondary"><Sparkles className="h-4 w-4" /> Open Chat</Button></Link>
              <NavLink to="/settings" className="inline-flex h-9 items-center rounded-lg px-3 text-sm font-medium text-ink-2 hover:bg-surface-2">Global settings <ArrowRight className="ml-1.5 h-4 w-4" /></NavLink>
            </div>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
