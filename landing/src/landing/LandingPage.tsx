import { useEffect, useState } from "react";
import { SignedIn, SignedOut, UserButton } from "@clerk/clerk-react";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  ChevronRight,
  FileText,
  FolderTree,
  Gauge,
  HardDrive,
  ListChecks,
  Menu,
  NotepadText,
  Play,
  Search,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { AppWindow, CommandCopy, Eyebrow, Reveal } from "./ui";

const CLI_INSTALL = "curl -fsSL https://kivora.ubaidullahsaeed.me/install.sh | bash";
const WINDOWS_INSTALL = "/download/Kivora-Setup.exe";

const NAV_LINKS = [
  { href: "#workspace", label: "Features" },
  { href: "#how-it-works", label: "How it works" },
  { href: "#faq", label: "FAQ" },
];

interface ReleaseInfo {
  version: string;
  installer: string | null;
}

function useReleaseInfo(): ReleaseInfo | null {
  const [info, setInfo] = useState<ReleaseInfo | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/download?format=json")
      .then((response) => (response.ok ? response.json() : null))
      .then((data) => {
        if (!active || !data) return;
        const tag = String(data.tag_name ?? "").replace(/^v/i, "");
        if (!tag) return;
        const assets: Array<{ name?: string }> = Array.isArray(data.assets)
          ? data.assets
          : [];
        const installer =
          assets.find((item) => /Kivora-Setup-.*\.exe$/i.test(item.name ?? ""))
            ?.name ?? null;
        setInfo({ version: tag, installer });
      })
      .catch(() => {
        // Version metadata is a nicety; the page is complete without it.
      });
    return () => {
      active = false;
    };
  }, []);

  return info;
}

function Logo() {
  return (
    <a
      href="#top"
      className="flex items-center gap-2.5 text-ink transition-opacity hover:opacity-90"
      aria-label="Kivora — back to top"
    >
      <span
        aria-hidden
        className="relative flex h-8 w-8 items-center justify-center rounded-[9px] bg-accent"
      >
        <span className="text-[16px] font-semibold leading-none text-[#0B0D11]">
          K
        </span>
        <span className="absolute -right-0.5 -top-0.5 h-1.5 w-1.5 rounded-full bg-[#3DDC97] ring-2 ring-page" />
      </span>
      <span className="text-[15px] font-semibold tracking-[-0.02em]">
        Kivora
      </span>
    </a>
  );
}

function DownloadButton({ className = "" }: { className?: string }) {
  return (
    <a
      href={WINDOWS_INSTALL}
      className={`inline-flex items-center gap-1.5 rounded-lg bg-accent px-3.5 py-2 text-[12.5px] font-semibold text-[#0B0D11] transition-colors hover:bg-accent-soft ${className}`}
    >
      Download
    </a>
  );
}

function Navigation() {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <header
      className={`sticky top-0 z-50 border-b transition-colors duration-200 ${
        scrolled
          ? "border-line bg-page/85 backdrop-blur-md"
          : "border-transparent bg-page"
      }`}
    >
      <div className="mx-auto flex h-16 max-w-[1200px] items-center justify-between px-5 sm:px-6">
        <Logo />

        <nav aria-label="Main" className="hidden items-center gap-7 md:flex">
          {NAV_LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="text-[13px] text-ink-soft transition-colors hover:text-ink"
            >
              {link.label}
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-2.5">
          <SignedOut>
            <a
              href="/auth"
              className="hidden rounded-lg px-2.5 py-2 text-[12.5px] font-medium text-ink-soft transition-colors hover:text-ink sm:inline-flex"
            >
              Sign in
            </a>
          </SignedOut>
          <SignedIn>
            <span className="hidden sm:inline-flex">
              <UserButton />
            </span>
          </SignedIn>
          <DownloadButton className="hidden sm:inline-flex" />
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-controls="mobile-menu"
            aria-label={open ? "Close menu" : "Open menu"}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line text-ink-soft transition-colors hover:text-ink md:hidden"
          >
            {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {open ? (
        <div
          id="mobile-menu"
          className="border-t border-line bg-page px-5 pb-4 pt-2 md:hidden"
        >
          <nav aria-label="Mobile" className="flex flex-col">
            {NAV_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={() => setOpen(false)}
                className="flex items-center justify-between border-b border-line/60 py-3 text-sm text-ink-soft"
              >
                {link.label}
                <ChevronRight className="h-3.5 w-3.5" />
              </a>
            ))}
            <a
              href="/auth"
              onClick={() => setOpen(false)}
              className="py-3 text-sm text-ink-soft"
            >
              Sign in
            </a>
            <a
              href={WINDOWS_INSTALL}
              className="mt-2 inline-flex items-center justify-center rounded-lg bg-accent px-4 py-2.5 text-sm font-semibold text-[#0B0D11]"
            >
              Download for Windows
            </a>
          </nav>
        </div>
      ) : null}


    </header>
  );
}

function Hero({ release }: { release: ReleaseInfo | null }) {
  return (
    <section id="top" className="relative overflow-hidden pb-16 pt-14 sm:pb-24 sm:pt-20">
      {/* A single, very faint light source behind the product frame. */}
      <div
        aria-hidden
        className="pointer-events-none absolute left-1/2 top-0 -z-10 h-[420px] w-[820px] -translate-x-1/2 rounded-full bg-accent/[0.07] blur-[110px]"
      />
      <div className="mx-auto max-w-[1200px] px-5 sm:px-6">
        <div className="mx-auto max-w-3xl text-center">
          <Reveal>
            <Eyebrow>The student workspace</Eyebrow>
          </Reveal>
          <Reveal delay={60}>
          <h1 className="mt-5 text-[clamp(2.5rem,7vw,4.75rem)] font-semibold leading-[1.02] text-ink">
            Your semester. <span className="text-accent">Under control.</span>
          </h1>
          </Reveal>
          <Reveal delay={110}>
          <p className="mx-auto mt-5 max-w-[36rem] text-[15px] leading-7 text-ink-soft sm:text-[17px]">
            Keep your courses, lecture materials, assignments and study tools
            together in one focused workspace.
          </p>
          </Reveal>

          <Reveal delay={160}>
          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <a
              href={WINDOWS_INSTALL}
              className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-accent px-5 text-[13.5px] font-semibold text-[#0B0D11] transition-colors hover:bg-accent-soft sm:w-auto"
            >
              Download for Windows
              <ArrowRight className="h-4 w-4" />
            </a>
            <a
              href="#demo"
              className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl border border-line bg-surface px-5 text-[13.5px] font-medium text-ink transition-colors hover:border-ink-muted sm:w-auto"
            >
              <Play className="h-4 w-4" aria-hidden />
              Watch demo · 1:21
            </a>
          </div>

          <p className="mt-4 text-[11.5px] text-ink-muted">
            {release
              ? `Version ${release.version} · Windows 10 & 11 · Free and open source`
              : "Windows 10 & 11 · Free and open source"}
          </p>
          </Reveal>
        </div>

        <Reveal className="mx-auto mt-12 max-w-[1120px] sm:mt-16">
          <AppWindow
            name="home"
            alt="Kivora's home screen showing the next assignment, the week's workload, and recent lecture notes."
            caption="The real Kivora app, shown with a sample semester."
            priority
          />
        </Reveal>
      </div>
    </section>
  );
}

function Demo() {
  useEffect(() => {
    // The README can link here before React has mounted the fragment target.
    if (window.location.hash === "#demo") {
      const section = document.getElementById("demo");
      section?.focus({ preventScroll: true });
      section?.scrollIntoView({ behavior: "instant", block: "start" });
    }
  }, []);

  return (
    <section
      id="demo"
      tabIndex={-1}
      aria-labelledby="demo-title"
      className="scroll-mt-16 border-t border-line bg-surface py-12 sm:py-20"
    >
      <div className="mx-auto grid max-w-[1200px] items-center gap-8 px-5 sm:px-6 lg:grid-cols-[0.8fr_1.6fr] lg:gap-14">
        <div>
          <Eyebrow>Product demo · 1:21</Eyebrow>
          <h2 id="demo-title" className="mt-4 text-[clamp(1.9rem,3.4vw,2.75rem)] font-semibold leading-[1.1] text-ink">
            From field notes to a study plan.
          </h2>
          <p id="demo-description" className="mt-4 text-[15px] leading-7 text-ink-soft">
            Watch a student set up River Ecology, attach a survey PDF and
            turn the assignment into a checklist. See what stays saved
            after restarting Kivora.
          </p>
          <p className="mt-4 text-sm text-ink-muted">Silent video with on-screen captions.</p>
          <a href="/Kivora-demo.mp4" download className="mt-5 inline-flex min-h-11 items-center gap-2 font-medium text-accent underline underline-offset-4 focus-visible:outline-2">
            Download demo (MP4, 1.3 MB)
          </a>
        </div>
        <div className="min-w-0">
          <video
            controls
            playsInline
            preload="none"
            width={1440}
            height={1000}
            poster="/shots/home-1600.webp"
            aria-label="Kivora course and assignment walkthrough"
            aria-describedby="demo-description"
            className="aspect-[36/25] w-full rounded-2xl border border-line bg-black object-contain shadow-xl focus-visible:outline-2 focus-visible:outline-accent"
          >
            <source src="/Kivora-demo.mp4" type="video/mp4" />
            <a href="/Kivora-demo.mp4">Open the Kivora walkthrough</a>
          </video>
          <details className="mt-4 text-sm leading-6 text-ink-soft">
            <summary className="cursor-pointer font-medium text-ink">Read the walkthrough</summary>
            <ol className="mt-3 space-y-2">
              <li>00:00 · Continue without signing in. Choose a local workspace and skip AI setup.</li>
              <li>00:22 · Create River Ecology and attach River survey.pdf under Course materials.</li>
              <li>00:42 · Add an assignment comparing two river sites. Enter each task on a separate line.</li>
              <li>00:56 · Reopen the assignment, check off another task and reload. Two of three tasks are complete.</li>
            </ol>
          </details>
        </div>
      </div>
    </section>
  );
}

function Workspace() {
  return (
    <section id="workspace" className="border-t border-line py-16 sm:py-24">
      <div className="mx-auto max-w-[1200px] px-5 sm:px-6">
        <div className="grid items-center gap-10 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:gap-14">
          <Reveal>
            <Eyebrow>Organized workspace</Eyebrow>
            <h2 className="mt-4 text-[clamp(1.9rem,3.4vw,2.75rem)] font-semibold leading-[1.1] text-ink">
              Everything, where it belongs.
            </h2>
            <p className="mt-4 max-w-[34rem] text-[15px] leading-7 text-ink-soft">
              Courses hold their own assignments and notes. Reading lives beside
              the lecture it came from. You stop hunting through folders and
              start from the work in front of you.
            </p>

            <ul className="mt-7 space-y-3.5">
              {[
                {
                  icon: BookOpen,
                  title: "Courses as the spine",
                  body: "Every assignment, note and document is attached to the course it belongs to.",
                },
                {
                  icon: ListChecks,
                  title: "Assignments with real context",
                  body: "Due dates, priority and progress sit next to the materials you need to finish them.",
                },
                {
                  icon: FolderTree,
                  title: "Workspaces for each output",
                  body: "Slides, documents, data and code each keep their own place in the app.",
                },
              ].map(({ icon: Icon, title, body }) => (
                <li key={title} className="flex gap-3">
                  <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-line bg-surface text-ink-soft">
                    <Icon className="h-3.5 w-3.5" aria-hidden />
                  </span>
                  <span>
                    <span className="block text-[13.5px] font-medium text-ink">
                      {title}
                    </span>
                    <span className="mt-0.5 block text-[13px] leading-6 text-ink-muted">
                      {body}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          </Reveal>

          <Reveal delay={80}>
            <AppWindow
              name="courses"
              alt="Kivora's courses list, each course showing its code, term and open assignment count."
            />
          </Reveal>
        </div>
      </div>
    </section>
  );
}

const STEPS = [
  {
    icon: NotepadText,
    title: "Add your material",
    body: "Write notes in the editor, or attach lecture slides, readings and documents to a course or assignment.",
  },
  {
    icon: Search,
    title: "Ask about it",
    body: "Ask questions against the notes and materials in your workspace, rather than a generic chat window.",
  },
  {
    icon: FileText,
    title: "Produce the work",
    body: "Turn what you have into plans, summaries and documents, then keep them with the course they came from.",
  },
];

function HowItWorks() {
  return (
    <section id="how-it-works" className="border-t border-line py-16 sm:py-24">
      <div className="mx-auto max-w-[1200px] px-5 sm:px-6">
        <div className="max-w-[42rem]">
          <Eyebrow>Lecture material workflow</Eyebrow>
          <h2 className="mt-4 text-[clamp(1.9rem,3.4vw,2.75rem)] font-semibold leading-[1.1] text-ink">
            Turn course material into progress.
          </h2>
          <p className="mt-4 text-[15px] leading-7 text-ink-soft">
            The path from a lecture to finished work stays in one place, so
            nothing gets lost between tools.
          </p>
        </div>

        <div className="mt-12 grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:gap-16">
          <ol className="relative">
            {/* The rail that ties the three steps together. */}
            <span
              aria-hidden
              className="absolute bottom-2 left-[15px] top-2 w-px bg-line"
            />
            {STEPS.map(({ icon: Icon, title, body }, index) => (
              <li key={title} className="relative flex gap-4 pb-9 last:pb-0">
                <span className="relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-line bg-surface text-ink-soft">
                  <Icon className="h-3.5 w-3.5" aria-hidden />
                </span>
                <span className="pt-0.5">
                  <span className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-ink-muted">
                    Step {index + 1}
                  </span>
                  <span className="mt-1 block text-[15px] font-medium text-ink">
                    {title}
                  </span>
                  <span className="mt-1 block max-w-[26rem] text-[13.5px] leading-6 text-ink-muted">
                    {body}
                  </span>
                </span>
              </li>
            ))}
          </ol>

          <Reveal delay={80}>
            <AppWindow
              name="notes"
              alt="A Kivora note for a lecture, grouped under its course with related notes nearby."
            />
          </Reveal>
        </div>
      </div>
    </section>
  );
}

function AiTools() {
  return (
    <section className="border-t border-line py-16 sm:py-24">
      <div className="mx-auto max-w-[1200px] px-5 sm:px-6">
        <div className="max-w-[42rem]">
          <Eyebrow>AI tools</Eyebrow>
          <h2 className="mt-4 text-[clamp(1.9rem,3.4vw,2.75rem)] font-semibold leading-[1.1] text-ink">
            A workspace that works with you.
          </h2>
          <p className="mt-4 text-[15px] leading-7 text-ink-soft">
            Kivora includes a study agent with two ways to work: ask it
            something, or hand it a task. It can read the note, assignment or
            course you point it at — and it stays inside your workspace.
          </p>
        </div>

        <div className="mt-12 grid gap-10 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] lg:items-start lg:gap-14">
          <Reveal>
            <AppWindow
              name="chat"
              alt="Kivora's agent workspace, with Ask and Work modes, attached workspace context, and starters for asking a concept, summarizing a note, planning an assignment or building an artifact."
            />
          </Reveal>

          <Reveal delay={80}>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
              <div className="rounded-xl border border-line bg-surface p-5">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-accent" aria-hidden />
                  <h3 className="text-[14px] font-medium text-ink">
                    Ask
                  </h3>
                </div>
                <p className="mt-2 text-[13px] leading-6 text-ink-muted">
                  Questions about a concept, a lecture or a note — answered with
                  the workspace material you attach.
                </p>
              </div>
              <div className="rounded-xl border border-line bg-surface p-5">
                <div className="flex items-center gap-2">
                  <Gauge className="h-4 w-4 text-accent" aria-hidden />
                  <h3 className="text-[14px] font-medium text-ink">Work</h3>
                </div>
                <p className="mt-2 text-[13px] leading-6 text-ink-muted">
                  Plan an assignment into steps, summarize a note, or build a
                  document, slide deck or revision doc from your material.
                </p>
              </div>
              <div className="rounded-xl border border-line bg-surface p-5 sm:col-span-2 lg:col-span-1">
                <h3 className="text-[14px] font-medium text-ink">
                  Built into the composer
                </h3>
                <ul className="mt-2.5 flex flex-wrap gap-1.5">
                  {["Attach", "Quiz", "Flashcards", "8 local tools"].map(
                    (item) => (
                      <li
                        key={item}
                        className="rounded-md border border-line bg-raised px-2 py-1 text-[11px] text-ink-soft"
                      >
                        {item}
                      </li>
                    ),
                  )}
                </ul>
                <p className="mt-2.5 text-[13px] leading-6 text-ink-muted">
                  Tools run against your own workspace. Which model answers is
                  up to you — connect a provider with your own key, or sign in
                  for the starter models.
                </p>
              </div>
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}

function LocalFirst() {
  return (
    <section className="border-t border-line py-16 sm:py-24">
      <div className="mx-auto max-w-[1200px] px-5 sm:px-6">
        <div className="grid gap-10 lg:grid-cols-2 lg:gap-16">
          <div>
            <Eyebrow>Local-first desktop design</Eyebrow>
            <h2 className="mt-4 text-[clamp(1.9rem,3.4vw,2.75rem)] font-semibold leading-[1.1] text-ink">
              Your workspace. Your control.
            </h2>
            <p className="mt-4 max-w-[32rem] text-[15px] leading-7 text-ink-soft">
              Kivora is a desktop application, not a web app with a marketing
              page attached. Your notes, files and the database that indexes
              them live in a folder on your own machine.
            </p>
            <p className="mt-4 max-w-[32rem] text-[13.5px] leading-7 text-ink-muted">
              To be precise about the boundary: your workspace data is stored
              locally. When you use the assistant, the text you send goes to the
              AI provider you configured. Signing in and email verification are
              handled by Clerk, our authentication provider. Kivora does not
              keep a copy of your notes in the cloud.
            </p>
          </div>

          <div className="grid gap-3 self-start sm:grid-cols-2">
            {[
              {
                icon: HardDrive,
                title: "Local database",
                body: "Notes, courses and assignments live in a single SQLite file in your workspace folder.",
              },
              {
                icon: FolderTree,
                title: "Files you can move",
                body: "Choose the folder Kivora uses. Move it, back it up, or keep it on another drive.",
              },
              {
                icon: ShieldCheck,
                title: "Your own provider",
                body: "Use your API key with the provider you trust, or run a local model with Ollama or LM Studio.",
              },
              {
                icon: CheckCircle2,
                title: "No account to read notes",
                body: "Signing in unlocks the starter AI trial. The workspace itself opens without it.",
              },
            ].map(({ icon: Icon, title, body }) => (
              <div
                key={title}
                className="rounded-xl border border-line bg-surface p-4"
              >
                <Icon className="h-4 w-4 text-ink-soft" aria-hidden />
                <h3 className="mt-2.5 text-[13px] font-medium text-ink">
                  {title}
                </h3>
                <p className="mt-1 text-[12.5px] leading-6 text-ink-muted">
                  {body}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

const FAQ_ITEMS = [
  {
    q: "Is Kivora free?",
    a: "Yes. Kivora is free and open source under the MIT license. You can bring your own AI provider key, or run a local model with Ollama or LM Studio.",
  },
  {
    q: "What does the starter AI trial include?",
    a: "Signing in with a verified email unlocks seven days of starter models through our hosted proxy. After that, Kivora keeps working — you add your own provider key or use a local model.",
  },
  {
    q: "Where is my data stored?",
    a: "In a folder on your machine, chosen during setup: a local SQLite database plus the files you attach. You can change or move that folder, and nothing is synced to Kivora's servers.",
  },
  {
    q: "Which platforms are supported?",
    a: "Windows 10 and 11 have a dedicated installer with in-app updates. macOS 12+ and Linux install from a single terminal command.",
  },
  {
    q: "Does it work offline?",
    a: "Your workspace does — notes, courses, assignments and files open without a connection. AI features need either a connection to your provider or a local model running on your machine.",
  },
];

function Faq() {
  return (
    <section id="faq" className="border-t border-line py-16 sm:py-24">
      <div className="mx-auto max-w-[1200px] px-5 sm:px-6">
        <div className="grid gap-10 lg:grid-cols-[minmax(0,0.7fr)_minmax(0,1.3fr)] lg:gap-16">
          <div>
            <Eyebrow>FAQ</Eyebrow>
            <h2 className="mt-4 text-[clamp(1.9rem,3.4vw,2.75rem)] font-semibold leading-[1.1] text-ink">
              Questions, answered.
            </h2>
          </div>
          <div className="divide-y divide-line border-y border-line">
            {FAQ_ITEMS.map((item) => (
              <details key={item.q} className="group py-4">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-[14px] font-medium text-ink marker:content-none">
                  {item.q}
                  <ChevronRight
                    aria-hidden
                    className="h-4 w-4 shrink-0 text-ink-muted transition-transform duration-200 group-open:rotate-90"
                  />
                </summary>
                <p className="mt-2.5 max-w-[48rem] text-[13.5px] leading-7 text-ink-muted">
                  {item.a}
                </p>
              </details>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

function FinalCta({ release }: { release: ReleaseInfo | null }) {
  return (
    <section className="border-t border-line py-16 sm:py-24">
      <div className="mx-auto max-w-[1200px] px-5 sm:px-6">
        <div className="overflow-hidden rounded-2xl border border-line bg-surface">
          <div className="grid gap-8 p-7 sm:p-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.8fr)] lg:items-center">
            <div>
              <h2 className="text-[clamp(1.75rem,3.2vw,2.5rem)] font-semibold leading-[1.12] text-ink">
                Make room for the work that matters.
              </h2>
              <p className="mt-3 max-w-[30rem] text-[14px] leading-7 text-ink-soft">
                Install Kivora, point it at a folder, and bring your semester
                into one workspace.
              </p>
              <div className="mt-6 flex flex-col gap-2.5 sm:flex-row">
                <a
                  href={WINDOWS_INSTALL}
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-accent px-5 text-[13.5px] font-semibold text-[#0B0D11] transition-colors hover:bg-accent-soft"
                >
                  Download for Windows
                  <ArrowRight className="h-4 w-4" />
                </a>
                <a
                  href="https://github.com/ubaidull123/Kivora/releases"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex h-11 items-center justify-center gap-1.5 rounded-xl border border-line px-5 text-[13.5px] font-medium text-ink transition-colors hover:border-ink-muted"
                >
                  All releases
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </a>
              </div>
            </div>

            <div className="space-y-3">
              <div className="rounded-xl border border-line bg-page/60 p-4">
                <p className="text-[12px] font-medium text-ink">Windows 10 & 11</p>
                <p className="mt-1 text-[11.5px] leading-5 text-ink-muted">
                  Installer with in-app updates.
                  {release?.installer ? (
                    <>
                      {" "}
                      <span className="font-mono text-[11px]">
                        {release.installer}
                      </span>
                    </>
                  ) : null}
                </p>
              </div>
              <div className="rounded-xl border border-line bg-page/60 p-4">
                <p className="text-[12px] font-medium text-ink">macOS & Linux</p>
                <p className="mb-2 mt-1 text-[11.5px] leading-5 text-ink-muted">
                  One command, no sudo required.
                </p>
                <CommandCopy command={CLI_INSTALL} />
              </div>
              {release ? (
                <p className="text-[11px] text-ink-muted">
                  Latest release: v{release.version}
                </p>
              ) : null}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function Footer() {
  return (
    <footer className="border-t border-line py-10">
      <div className="mx-auto flex max-w-[1200px] flex-col gap-6 px-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div className="flex items-center gap-3">
          <Logo />
          <span className="text-[11.5px] text-ink-muted">
            Local-first study workspace
          </span>
        </div>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-6 gap-y-2">
          {[
            { href: "https://github.com/ubaidull123/Kivora", label: "GitHub" },
            {
              href: "https://github.com/ubaidull123/Kivora/releases",
              label: "Releases",
            },
            { href: "/install.sh", label: "Install script" },
            { href: "#faq", label: "FAQ" },
          ].map((link) => (
            <a
              key={link.href}
              href={link.href}
              {...(link.href.startsWith("http")
                ? { target: "_blank", rel: "noreferrer" }
                : {})}
              className="text-[11.5px] text-ink-muted transition-colors hover:text-ink"
            >
              {link.label}
            </a>
          ))}
        </nav>
        <p className="text-[11px] text-ink-muted">
          © {new Date().getFullYear()} Kivora · MIT License
        </p>
      </div>
    </footer>
  );
}

export function LandingPage() {
  const release = useReleaseInfo();

  return (
    <div className="min-h-screen bg-page">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-accent focus:px-3 focus:py-2 focus:text-sm focus:font-semibold focus:text-[#0B0D11]"
      >
        Skip to content
      </a>
      <Navigation />
      <main id="main" tabIndex={-1}>
        <Hero release={release} />
        <Demo />
        <Workspace />
        <HowItWorks />
        <AiTools />
        <LocalFirst />
        <Faq />
        <FinalCta release={release} />
      </main>
      <Footer />
    </div>
  );
}
