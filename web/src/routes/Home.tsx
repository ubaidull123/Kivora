import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  CalendarClock,
  CheckCircle2,
  Code2,
  FilePlus2,
  FileText,
  ImagePlus,
  ListChecks,
  Presentation,
  Sparkles,
  Table2,
} from "lucide-react";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { AssignmentList } from "../components/AssignmentRow";
import { PageHeader } from "../components/PageHeader";
import { UpdateNotice } from "../components/UpdateNotice";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Field, Input, Select, Textarea } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import {
  ApiError,
  api,
  inlineDownloadUrl,
  type Artifact,
  type ReportTitlePagePayload,
} from "../lib/api";
import { renderMermaid } from "../lib/mermaid";
import { dayLabel, formatNoteDate } from "../lib/time";
import { formatBytes, formatRelative } from "../lib/utils";

const DEFAULT_REQUEST =
  "Make a short report outline for my course. Three sections, clear next steps.";

function ResultCard({ artifact }: { artifact: Artifact }) {
  const previewable = [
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
  ].includes(artifact.format);

  return (
    <div className="rounded-lg border border-success/30 bg-success-soft/60 px-3 py-2.5">
      <div className="flex items-start gap-2.5">
        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="truncate text-[13px] font-medium text-ink-1">
              {artifact.title}
            </p>
            <Badge variant="success">{artifact.format.toUpperCase()}</Badge>
          </div>
          <p className="mt-0.5 text-xs text-ink-3">
            {formatBytes(artifact.size_bytes)} · validation passed ·{" "}
            {formatRelative(artifact.created_at)}
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <a
              href={artifact.download_url}
              className="inline-flex h-7 items-center gap-1.5 rounded-md bg-accent px-2.5 text-xs font-medium text-paper hover:opacity-90"
            >
              <ArrowDownToLine className="h-3.5 w-3.5" />
              Download
            </a>
            {previewable ? (
              <a
                href={inlineDownloadUrl(artifact)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex h-7 items-center gap-1.5 rounded-md border border-border bg-surface-1 px-2.5 text-xs font-medium text-ink-2 hover:bg-surface-2"
              >
                Preview
              </a>
            ) : null}
            <Link
              to="/artifacts"
              className="inline-flex h-7 items-center gap-1 text-xs font-medium text-ink-3 hover:text-ink-1"
            >
              All files
              <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Home() {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("Untitled");
  const [prompt, setPrompt] = useState(DEFAULT_REQUEST);
  const [format, setFormat] = useState("docx");
  const [mermaidSource, setMermaidSource] = useState(
    "graph TD\n  A[Assignment] --> B[Break it down]\n  B --> C[Create the file]\n  C --> D[Submit]",
  );
  const [lastArtifact, setLastArtifact] = useState<Artifact | null>(null);
  const [useAi, setUseAi] = useState(true);
  const [sourceNoteId, setSourceNoteId] = useState("");
  const [addTitlePage, setAddTitlePage] = useState(false);
  const [titlePageMode, setTitlePageMode] = useState<"details" | "image">("details");
  const [titlePageStyle, setTitlePageStyle] = useState<"classic" | "minimal">("classic");
  const [coverImage, setCoverImage] = useState("");
  const [coverImageName, setCoverImageName] = useState("");
  const titlePageFileRef = useRef<HTMLInputElement | null>(null);
  const [titlePageDetails, setTitlePageDetails] = useState({
    institution: "",
    department: "",
    document_type: "",
    subtitle: "",
    group_members: "",
    student_name: "",
    degree_program: "",
    registration_number: "",
    supervisor: "",
    course: "",
    submission_date: "",
  });

  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const formats = useQuery({ queryKey: ["formats"], queryFn: api.formats });
  const dashboard = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });
  const notes = useQuery({
    queryKey: ["notes", { limit: 100 }],
    queryFn: () => api.notes({ limit: 100 }),
  });

  const activeFormat =
    formats.data?.some((item) => item.format === format)
      ? format
      : (formats.data?.[0]?.format ?? format);
  const aiEnabled = Boolean(config.data?.ai.enabled);

  const create = useMutation({
    mutationFn: async (): Promise<{
      artifact: Artifact;
      notice: string | null;
    }> => {
      let options: Record<string, unknown> | undefined;
      if (activeFormat === "mermaid") {
        if (!mermaidSource.trim()) {
          throw new Error("Add Mermaid source before creating the diagram.");
        }
        try {
          const svg = await renderMermaid(mermaidSource);
          options = { svg, source: mermaidSource };
        } catch {
          throw new Error(
            "The Mermaid diagram could not be rendered. Check the syntax and try again.",
          );
        }
      }

      if (addTitlePage && titlePageMode === "image" && !coverImage) {
        throw new Error("Choose a PNG or JPEG image for your title page.");
      }
      const reportTitlePage: ReportTitlePagePayload | undefined =
        addTitlePage && ["docx", "pdf"].includes(activeFormat)
          ? {
              enabled: true,
              mode: titlePageMode,
              style: titlePageStyle,
              ...titlePageDetails,
              image_data: titlePageMode === "image" ? coverImage : undefined,
            }
          : undefined;

      const payload = {
        title: title.trim() || "Untitled",
        format: activeFormat,
        prompt: prompt.trim(),
        options,
        report_title_page: reportTitlePage,
        source_note_id: sourceNoteId || null,
      };

      if (activeFormat !== "mermaid" && aiEnabled && useAi) {
        if (!prompt.trim()) {
          throw new Error("Describe what the file should contain.");
        }
        try {
          const result = await api.agentCreate({
            request: prompt.trim(),
            format: activeFormat,
            title: title.trim() || undefined,
            note_id: sourceNoteId || undefined,
            report_title_page: reportTitlePage,
          });
          return { artifact: result.artifact, notice: result.notice };
        } catch (error) {
          if (error instanceof ApiError && error.status === 429) {
            throw error;
          }
        }
        return {
          artifact: await api.createArtifact(payload),
          notice: "AI was unavailable — used the simple local planner.",
        };
      }

      return {
        artifact: await api.createArtifact(payload),
        notice: null,
      };
    },
    onSuccess: ({ artifact, notice }) => {
      setLastArtifact(artifact);
      void queryClient.invalidateQueries({ queryKey: ["artifacts"] });
      toast.success("File created", {
        description: `${artifact.title} · ${formatBytes(artifact.size_bytes)}`,
      });
      if (notice) toast.info(notice);
    },
    onError: (error: Error) => {
      toast.error("Could not create the file", { description: error.message });
    },
  });

  const firstName =
    config.data?.profile_name?.trim().split(/\s+/)[0] || "there";
  const timezone = dashboard.data?.timezone ?? config.data?.timezone ?? "UTC";
  const today = dashboard.data?.today ?? [];
  const nextDays = dashboard.data?.next_days ?? [];
  const recentNotes = dashboard.data?.recent_notes ?? [];
  const counts = dashboard.data?.counts;
  const weekCount = nextDays.reduce((sum, day) => sum + day.items.length, 0) + today.length;
  const weekAssignments = [...today, ...nextDays.flatMap((day) => day.items)];
  const nextAssignment = weekAssignments[0];
  const nextDay = nextDays.find((day) => day.items.length > 0);
  const nextDeadlineLabel = today.length
    ? "Due today"
    : nextDay
      ? dayLabel(nextDay.date, timezone)
      : "No deadlines this week";

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Overview"
        title={`Good to see you, ${firstName}.`}
        description="Your courses, work, and next deadline."
        actions={
          <>
            <Link to="/assistant">
              <Button>
                <Sparkles className="h-3.5 w-3.5" />
                Chat with Kivora
              </Button>
            </Link>
          </>
        }
      />

      <UpdateNotice />

      <section className="relative isolate grid min-h-[208px] overflow-hidden rounded-[26px] bg-[#5547f5] p-6 text-white shadow-[var(--k-shadow)] sm:grid-cols-[minmax(0,1fr)_180px] sm:items-center sm:px-8">
        <div aria-hidden className="pointer-events-none absolute -right-12 -top-28 -z-10 h-64 w-64 rounded-[42%] border border-white/20 rotate-12" />
        <div aria-hidden className="pointer-events-none absolute -bottom-24 right-24 -z-10 h-48 w-48 rounded-full bg-pop/90" />
        <div className="relative z-10 max-w-2xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-lime px-2.5 py-1 text-[11px] font-bold text-[#282b18]">
            <Sparkles className="h-3.5 w-3.5" />
            {nextAssignment ? "Your next big thing" : "A fresh start"}
          </span>
          <h2 className="mt-4 max-w-xl text-2xl font-semibold leading-tight tracking-[-0.05em] sm:text-[32px]">
            {nextAssignment?.title ?? "Make room for good work."}
          </h2>
          <p className="mt-2 max-w-lg text-sm text-white">
            {nextAssignment
              ? `${nextAssignment.course_name} · ${nextDeadlineLabel}`
              : "Pick a workspace and turn your next idea into something real."}
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            {nextAssignment ? (
              <Link
                to={`/assignments/${nextAssignment.id}`}
                className="inline-flex h-9 items-center gap-2 rounded-xl bg-lime px-3.5 text-xs font-semibold text-[#282b18] transition-transform hover:-translate-y-0.5"
              >
                Open assignment <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <Link
                to="/workspaces/documents"
                className="inline-flex h-9 items-center gap-2 rounded-xl bg-lime px-3.5 text-xs font-semibold text-[#282b18] transition-transform hover:-translate-y-0.5"
              >
                Start a document <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            )}
            <Link
              to="/upcoming"
              className="inline-flex h-9 items-center gap-2 rounded-xl px-3 text-xs font-semibold text-white transition-colors hover:bg-white/10"
            >
              See your week <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
        <div className="relative z-10 mt-5 hidden h-36 w-36 rotate-[-8deg] place-items-center rounded-full bg-lime text-center text-[#282b18] sm:mt-0 sm:justify-self-center sm:grid">
          <div aria-hidden className="absolute inset-2.5 rounded-full border border-dashed border-[#282b18]/40" />
          <div>
            <strong className="block text-3xl font-bold tracking-[-0.06em]">{weekCount}</strong>
            <span className="text-[10px] font-bold uppercase tracking-[0.1em]">things this week</span>
          </div>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-3">
        {[
          {
            label: "Due this week",
            value: counts?.due_this_week ?? weekCount,
            icon: CalendarClock,
            to: "/upcoming",
          },
          {
            label: "Courses",
            value: counts?.courses ?? 0,
            icon: BookOpen,
            to: "/courses",
          },
          {
            label: "Assignments",
            value: counts?.assignments ?? 0,
            icon: ListChecks,
            to: "/assignments",
          },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.label}
              to={item.to}
              className="group flex min-w-0 items-center gap-3 rounded-2xl border border-border/70 bg-surface-1 px-4 py-3.5 shadow-[var(--k-shadow-soft)] transition-all hover:-translate-y-0.5 hover:border-accent/30 hover:shadow-[var(--k-shadow)]"
            >
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent-soft text-accent transition-transform group-hover:scale-105">
                <Icon className="h-4 w-4" />
              </span>
              <div className="min-w-0">
                <p className="text-[11px] font-medium text-ink-3">
                  {item.label}
                </p>
                <p className="mt-0.5 text-xl font-semibold tracking-tight text-ink-1">
                  {item.value}
                </p>
              </div>
            </Link>
          );
        })}
      </section>

      {dashboard.isError ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {dashboard.error.message}
        </p>
      ) : null}

      <section aria-label="Workspaces" className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {[
          { label: "Slides", to: "/workspaces/slides", icon: Presentation, tone: "text-pop" },
          { label: "Documents", to: "/workspaces/documents", icon: FileText, tone: "text-accent" },
          { label: "Data", to: "/workspaces/data", icon: Table2, tone: "text-success" },
          { label: "Code", to: "/workspaces/code", icon: Code2, tone: "text-ink-1" },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.label}
              to={item.to}
              className="group flex items-center gap-2.5 rounded-xl border border-border/70 bg-surface-1 px-3 py-2.5 text-xs font-semibold text-ink-2 transition-all hover:-translate-y-0.5 hover:border-accent/30 hover:text-ink-1"
            >
              <Icon className={`h-4 w-4 ${item.tone}`} />
              {item.label}
              <ArrowUpRight className="ml-auto h-3.5 w-3.5 text-ink-3 opacity-0 transition-opacity group-hover:opacity-100" />
            </Link>
          );
        })}
      </section>

      <section className="grid items-start gap-5 lg:grid-cols-[1.55fr_1fr]">
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle>Coming up</CardTitle>
              </div>
              <Link
                to="/upcoming"
                className="text-xs font-medium text-accent hover:underline"
              >
                Week view
              </Link>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {dashboard.isPending ? (
              <div className="flex items-center gap-2 py-4 text-sm text-ink-3">
                <Spinner /> Loading your week…
              </div>
            ) : today.length || weekCount ? (
              <>
                {today.length ? (
                  <div>
                    <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.1em] text-ink-3">
                      Today
                    </p>
                    <AssignmentList assignments={today} timezone={timezone} />
                  </div>
                ) : null}
                {nextDays.map((day) =>
                  day.items.length ? (
                    <div key={day.date}>
                      <div className="flex items-center justify-between gap-3 border-b border-border pb-1">
                        <p className="text-xs font-medium text-ink-2">
                          {dayLabel(day.date, timezone)}
                        </p>
                        <span className="text-[11px] text-ink-3">{day.date}</span>
                      </div>
                      <AssignmentList
                        assignments={day.items}
                        timezone={timezone}
                        className="pt-1"
                      />
                    </div>
                  ) : null,
                )}
              </>
            ) : (
              <p className="py-5 text-sm text-ink-3">
                The week is clear. Add a deadline when you are ready.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle>Recent notes</CardTitle>
              </div>
              <Link
                to="/notes"
                className="text-xs font-medium text-accent hover:underline"
              >
                All notes
              </Link>
            </div>
          </CardHeader>
          <CardContent>
            {recentNotes.length ? (
              <ul className="divide-y divide-border">
                {recentNotes.slice(0, 5).map((note) => (
                  <li key={note.id}>
                    <Link
                      to={`/notes/${note.id}`}
                      className="block rounded-lg px-2 py-2.5 hover:bg-surface-2"
                    >
                      <p className="truncate text-[13px] font-medium text-ink-1">
                        {note.title}
                      </p>
                      <p className="mt-0.5 text-xs text-ink-3">
                        {[note.course_name, formatNoteDate(note.updated_at, timezone)]
                          .filter(Boolean)
                          .join(" · ")}
                      </p>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="py-4 text-sm text-ink-3">
                No notes yet. Create your first note to see it here.
              </p>
            )}
          </CardContent>
        </Card>
      </section>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <FilePlus2 className="h-4 w-4 text-accent" />
                <CardTitle>Create a real file</CardTitle>
              </div>
              <CardDescription>
                Describe it once. Kivora creates and checks the file on this device.
              </CardDescription>
            </div>
            <Link
              to="/artifacts"
              className="text-xs font-medium text-accent hover:underline"
            >
              Browse files
            </Link>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Title" htmlFor="artifact-title">
              <Input
                id="artifact-title"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                maxLength={200}
                placeholder="Untitled"
              />
            </Field>
            <Field
              label="Source note (optional)"
              htmlFor="artifact-source-note"
              hint="Read only when you create the file."
            >
              <Select
                id="artifact-source-note"
                value={sourceNoteId}
                onChange={(event) => setSourceNoteId(event.target.value)}
              >
                <option value="">No source note</option>
                {notes.data?.map((note) => (
                  <option key={note.id} value={note.id}>
                    {note.course_name
                      ? `${note.course_name} · ${note.title}`
                      : note.title}
                  </option>
                ))}
              </Select>
            </Field>
          </div>

          {activeFormat === "mermaid" ? (
            <Field
              label="Mermaid source"
              htmlFor="artifact-mermaid"
              hint="Rendered locally in your browser before the SVG is saved."
            >
              <Textarea
                id="artifact-mermaid"
                value={mermaidSource}
                onChange={(event) => setMermaidSource(event.target.value)}
                rows={7}
                spellCheck={false}
                className="font-mono text-xs"
              />
            </Field>
          ) : (
            <Field
              label="What should it contain?"
              htmlFor="artifact-prompt"
              hint="With AI enabled, the provider plans the contents. Nothing is sent until you create."
            >
              <Textarea
                id="artifact-prompt"
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                rows={3}
                maxLength={20_000}
              />
            </Field>
          )}

          <Field
            label="File type"
            htmlFor="artifact-format"
            hint="Choose the format Kivora should build."
          >
            <Select
              id="artifact-format"
              value={activeFormat}
              onChange={(event) => setFormat(event.target.value)}
            >
              {formats.data?.map((item) => (
                <option key={item.format} value={item.format}>
                  {item.label} ({item.extension})
                </option>
              ))}
            </Select>
          </Field>

          {activeFormat !== "mermaid" ? (
            aiEnabled ? (
              <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border bg-surface-2/60 px-3 py-2.5 text-xs text-ink-2">
                <input
                  type="checkbox"
                  checked={useAi}
                  onChange={(event) => setUseAi(event.target.checked)}
                  className="mt-0.5 h-4 w-4 accent-[var(--k-accent)]"
                />
                <span>
                  <span className="flex items-center gap-1 font-medium text-ink-1">
                    <Sparkles className="h-3.5 w-3.5 text-accent" />
                    Use AI planning
                  </span>
                  <span className="mt-0.5 block text-ink-3">
                    Sent to {config.data?.ai.model || "your provider"} only when
                    you create. If it fails, the local planner is used.
                  </span>
                </span>
              </label>
            ) : (
              <p className="text-xs text-ink-3">
                AI is off. The local planner will build the file. Enable AI in
                Settings for a tailored plan.
              </p>
            )
          ) : null}

          {["docx", "pdf"].includes(activeFormat) ? (
            <section className="space-y-3 rounded-xl border border-border bg-surface-2/40 p-3.5">
              <label className="flex cursor-pointer items-start gap-2.5 text-sm text-ink-1">
                <input
                  type="checkbox"
                  checked={addTitlePage}
                  onChange={(event) => setAddTitlePage(event.target.checked)}
                  className="mt-0.5 h-4 w-4 accent-[var(--k-accent)]"
                />
                <span>
                  <span className="font-medium">Add a title page</span>
                  <span className="mt-0.5 block text-xs text-ink-3">
                    Optional for reports. Leave it off to start the document with its title and content.
                  </span>
                </span>
              </label>

              {addTitlePage ? (
                <div className="space-y-4 border-t border-border pt-3">
                  <Field label="How would you like to make the title page?" htmlFor="title-page-mode">
                    <Select
                      id="title-page-mode"
                      value={titlePageMode}
                      onChange={(event) => setTitlePageMode(event.target.value as "details" | "image")}
                    >
                      <option value="details">Build one from my details</option>
                      <option value="image">Use my own title-page image</option>
                    </Select>
                  </Field>

                  {titlePageMode === "details" ? (
                    <>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <Field label="University or institution" htmlFor="title-institution"><Input id="title-institution" value={titlePageDetails.institution} onChange={(event) => setTitlePageDetails((current) => ({ ...current, institution: event.target.value }))} maxLength={160} placeholder="University name" /></Field>
                        <Field label="School or department" htmlFor="title-department"><Input id="title-department" value={titlePageDetails.department} onChange={(event) => setTitlePageDetails((current) => ({ ...current, department: event.target.value }))} maxLength={160} placeholder="Department name" /></Field>
                        <Field label="Document type" htmlFor="title-document-type"><Input id="title-document-type" value={titlePageDetails.document_type} onChange={(event) => setTitlePageDetails((current) => ({ ...current, document_type: event.target.value }))} maxLength={100} placeholder="Project proposal, report, thesis…" /></Field>
                        <Field label="Subtitle (optional)" htmlFor="title-subtitle"><Input id="title-subtitle" value={titlePageDetails.subtitle} onChange={(event) => setTitlePageDetails((current) => ({ ...current, subtitle: event.target.value }))} maxLength={240} placeholder="A short descriptive subtitle" /></Field>
                        <Field label="Student name" htmlFor="title-student"><Input id="title-student" value={titlePageDetails.student_name} onChange={(event) => setTitlePageDetails((current) => ({ ...current, student_name: event.target.value }))} maxLength={160} /></Field>
                        <Field label="Degree or program" htmlFor="title-program"><Input id="title-program" value={titlePageDetails.degree_program} onChange={(event) => setTitlePageDetails((current) => ({ ...current, degree_program: event.target.value }))} maxLength={160} placeholder="e.g. BS Computer Science" /></Field>
                        <Field label="Registration number" htmlFor="title-registration"><Input id="title-registration" value={titlePageDetails.registration_number} onChange={(event) => setTitlePageDetails((current) => ({ ...current, registration_number: event.target.value }))} maxLength={100} /></Field>
                        <Field label="Course" htmlFor="title-course"><Input id="title-course" value={titlePageDetails.course} onChange={(event) => setTitlePageDetails((current) => ({ ...current, course: event.target.value }))} maxLength={160} /></Field>
                        <Field label="Supervisor or instructor" htmlFor="title-supervisor"><Input id="title-supervisor" value={titlePageDetails.supervisor} onChange={(event) => setTitlePageDetails((current) => ({ ...current, supervisor: event.target.value }))} maxLength={160} /></Field>
                        <Field label="Submission date" htmlFor="title-date"><Input id="title-date" value={titlePageDetails.submission_date} onChange={(event) => setTitlePageDetails((current) => ({ ...current, submission_date: event.target.value }))} maxLength={100} placeholder="Month and year" /></Field>
                      </div>
                      <Field label="Group members (optional)" htmlFor="title-members" hint="Enter one person per line. Add student IDs if you want them printed.">
                        <Textarea id="title-members" value={titlePageDetails.group_members} onChange={(event) => setTitlePageDetails((current) => ({ ...current, group_members: event.target.value }))} rows={3} maxLength={1200} placeholder={"Name (student ID)\nName (student ID)"} />
                      </Field>
                      <Field label="Title page layout" htmlFor="title-page-style">
                        <Select id="title-page-style" value={titlePageStyle} onChange={(event) => setTitlePageStyle(event.target.value as "classic" | "minimal")}>
                          <option value="classic">Classic centered</option>
                          <option value="minimal">Minimal left-aligned</option>
                        </Select>
                      </Field>
                    </>
                  ) : (
                    <Field label="Upload a title-page image" htmlFor="title-page-image" hint="PNG or JPEG, up to 2 MB. This image becomes the first page of the DOCX or PDF.">
                      <div className="flex flex-wrap items-center gap-3">
                      <Input ref={titlePageFileRef} id="title-page-image" type="file" accept="image/png,image/jpeg" className="h-auto min-h-9 max-w-xl py-1.5" onChange={(event) => {
                          const file = event.target.files?.[0];
                          if (!file) return;
                          if (!['image/png', 'image/jpeg'].includes(file.type) || file.size > 2_000_000) {
                            toast.error("Choose a PNG or JPEG image no larger than 2 MB.");
                            event.target.value = "";
                            return;
                          }
                          const reader = new FileReader();
                          reader.onload = () => {
                            if (typeof reader.result === "string") {
                              setCoverImage(reader.result);
                              setCoverImageName(file.name);
                            }
                          };
                          reader.onerror = () => toast.error("Could not read that image.");
                          reader.readAsDataURL(file);
                        }} />
                        {coverImage ? <button type="button" onClick={() => { setCoverImage(""); setCoverImageName(""); if (titlePageFileRef.current) titlePageFileRef.current.value = ""; }} className="text-xs font-medium text-danger hover:underline">Remove image</button> : null}
                      </div>
                      {coverImage ? <div className="flex items-center gap-3 rounded-lg bg-surface-1 p-2.5"><img src={coverImage} alt="Uploaded title page preview" className="h-20 w-16 rounded border border-border object-cover" /><span className="inline-flex items-center gap-1.5 text-xs text-ink-2"><ImagePlus className="h-3.5 w-3.5" />{coverImageName}</span></div> : null}
                    </Field>
                  )}
                </div>
              ) : null}
            </section>
          ) : null}

          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={() => create.mutate()} disabled={create.isPending || !activeFormat}>
              {create.isPending ? (
                <Spinner />
              ) : (
                <FilePlus2 className="h-4 w-4" />
              )}
              {create.isPending ? "Creating…" : "Create file"}
            </Button>
            <p className="text-xs text-ink-3">Nothing leaves this device.</p>
          </div>

          {create.isError ? (
            <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
              {create.error.message}
            </p>
          ) : null}

          {lastArtifact ? <ResultCard artifact={lastArtifact} /> : null}
        </CardContent>
      </Card>
    </div>
  );
}
