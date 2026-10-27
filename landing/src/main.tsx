import React, { useState } from "react";
import ReactDOM from "react-dom/client";
import {
  ClerkProvider,
  SignInButton,
  SignedIn,
  SignedOut,
  UserButton,
} from "@clerk/clerk-react";
import {
  Check,
  ChevronRight,
  Cpu,
  Download,
  ExternalLink,
  FileCheck2,
  GraduationCap,
  Lock,
  Monitor,
  Sparkles,
} from "lucide-react";
import "./index.css";

const CLERK_PUBLISHABLE_KEY =
  import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.trim() || "";

const screenshots = [
  {
    id: "home",
    title: "Dashboard",
    src: "/screenshots/app_home.png",
    caption:
      "Home study hub: active courses, upcoming deadlines, and study artifacts.",
  },
  {
    id: "assistant",
    title: "Course Assistant",
    src: "/screenshots/app_assistant.png",
    caption:
      "Ask questions grounded in your course materials, slides, and syllabus with step-by-step reasoning.",
  },
  {
    id: "assignments",
    title: "Rubrics & Breakdowns",
    src: "/screenshots/app_assignments.png",
    caption:
      "Automated task checklists and academic rubric criteria matching your professor's instructions.",
  },
  {
    id: "setup",
    title: "Setup Wizard",
    src: "/screenshots/app_setup.png",
    caption:
      "30-second first-run setup: choose your workspace and optionally plug in your preferred AI model.",
  },
  {
    id: "help",
    title: "Help & Author Note",
    src: "/screenshots/app_help.png",
    caption:
      "In-app check for updates and personal note from creator Ubaidi — direct issue reporting included.",
  },
];

function ClerkNav() {
  if (!CLERK_PUBLISHABLE_KEY) {
    return null;
  }
  return (
    <div className="flex items-center gap-2">
      <SignedOut>
        <SignInButton mode="modal">
          <button
            type="button"
            className="rounded-xl border border-[#2E275E] bg-[#15122B] px-3.5 py-1.5 text-xs font-semibold text-white transition-colors hover:border-[#8B7FF8]"
          >
            Sign in
          </button>
        </SignInButton>
      </SignedOut>
      <SignedIn>
        <UserButton />
      </SignedIn>
    </div>
  );
}

function LandingContent() {
  const [activeTab, setActiveTab] = useState(0);
  const [guideOS, setGuideOS] = useState<"windows" | "macos" | "linux">(
    "windows",
  );

  return (
    <div className="min-h-screen bg-[#0C0A1D] text-slate-100">
      {/* Top Banner */}
      <div className="border-b border-[#2E275E]/60 bg-[#15122B]/80 px-4 py-2 text-center text-xs text-[#8D87B8] backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full bg-[#D9F65E] px-2 py-0.5 text-[10px] font-bold text-[#0C0A1D]">
            v1.0.0 RELEASE
          </span>
          <span>Direct Windows installer (.exe) is now live on GitHub. No zip files.</span>
          <a
            href="https://github.com/ubaidull123/Kivora/releases/latest"
            target="_blank"
            rel="noreferrer"
            className="font-semibold text-[#D9F65E] hover:underline"
          >
            Download installer &rarr;
          </a>
        </div>
      </div>

      {/* Navigation */}
      <header className="sticky top-0 z-40 border-b border-[#2E275E]/50 bg-[#0C0A1D]/80 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <a href="#" className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-tr from-[#5547F5] to-[#7B6DF9] shadow-lg shadow-[#5547F5]/25">
              <GraduationCap className="h-5 w-5 text-[#D9F65E]" />
            </div>
            <div className="flex items-baseline gap-1.5">
              <span className="font-display text-xl font-bold tracking-tight text-white">
                Kivora
              </span>
              <span className="rounded border border-[#D9F65E]/20 bg-[#D9F65E]/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#D9F65E]">
                Desktop
              </span>
            </div>
          </a>

          <nav className="hidden items-center gap-6 text-sm font-medium text-[#8D87B8] md:flex">
            <a href="#showcase" className="transition-colors hover:text-white">
              App Showcase
            </a>
            <a href="#usp" className="transition-colors hover:text-white">
              Why Kivora
            </a>
            <a href="#guide" className="transition-colors hover:text-white">
              Install Guide
            </a>
            <a href="#story" className="transition-colors hover:text-white">
              Author Story
            </a>
          </nav>

          <div className="flex items-center gap-3">
            <ClerkNav />
            <a
              href="https://github.com/ubaidull123/Kivora"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#2E275E] bg-[#15122B] px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:border-[#8B7FF8]"
            >
              <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 24 24">
                <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0024 12c0-6.63-5.37-12-12-12z" />
              </svg>
              GitHub
            </a>
            <a
              href="https://github.com/ubaidull123/Kivora/releases/latest"
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#D9F65E] px-4 py-2 text-xs font-bold text-[#0C0A1D] shadow-md shadow-[#D9F65E]/20 transition-all hover:bg-[#ebffa3]"
            >
              <Download className="h-3.5 w-3.5" />
              Download .exe
            </a>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden pt-16 pb-20">
        <div className="mx-auto max-w-5xl px-4 text-center sm:px-6">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-[#5547F5]/40 bg-[#15122B] px-3.5 py-1 text-xs font-medium text-[#8B7FF8] shadow-sm">
            <span className="flex h-2 w-2 rounded-full bg-[#D9F65E] animate-pulse" />
            <span>Local-first · Offline SQLite · Zero cloud subscriptions</span>
          </div>

          <h1 className="font-display text-4xl font-extrabold tracking-tight text-white sm:text-6xl sm:leading-tight">
            Your Private AI Study Copilot.
            <span className="mt-2 block bg-gradient-to-r from-[#D9F65E] via-[#9aff87] to-[#8B7FF8] bg-clip-text text-transparent">
              Grounded in Your Textbooks & Slides.
            </span>
          </h1>

          <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-[#8D87B8] sm:text-lg">
            Kivora organizes your courses, attaches your lecture slides and
            readings, and builds verified study deliverables against academic
            rubrics. Runs natively on your machine with direct installer setup.
          </p>

          {/* Primary CTA */}
          <div id="downloads" className="mt-10 flex flex-wrap items-center justify-center gap-4">
            <a
              href="https://github.com/ubaidull123/Kivora/releases/latest"
              className="inline-flex items-center gap-3 rounded-2xl bg-[#D9F65E] px-6 py-3.5 text-sm font-bold text-[#0C0A1D] shadow-xl shadow-[#D9F65E]/20 transition-all transform hover:-translate-y-1 hover:bg-[#ebffa3]"
            >
              <Monitor className="h-5 w-5" />
              <div className="text-left">
                <span className="block text-[11px] font-semibold uppercase tracking-wider text-[#0C0A1D]/70">
                  Download for Windows
                </span>
                <span className="block text-base font-extrabold">
                  Kivora-Setup-1.0.0.exe
                </span>
              </div>
              <span className="ml-2 rounded-lg bg-[#0C0A1D]/15 px-2 py-0.5 font-mono text-[11px] font-bold">
                45 MB
              </span>
            </a>

            <a
              href="#guide"
              className="inline-flex items-center gap-2 rounded-2xl border border-[#2E275E] bg-[#15122B] px-5 py-3.5 text-xs font-semibold text-white transition-all hover:border-[#5547F5] hover:bg-[#1D183B]"
            >
              macOS & Linux Setup
              <ChevronRight className="h-4 w-4" />
            </a>
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-center gap-6 text-xs text-[#8D87B8]">
            <span className="inline-flex items-center gap-1.5">
              <Check className="h-4 w-4 text-[#D9F65E]" /> Direct .exe (No Zip)
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Check className="h-4 w-4 text-[#D9F65E]" /> Auto-Adds to PATH
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Check className="h-4 w-4 text-[#D9F65E]" /> 100% Offline SQLite
            </span>
          </div>
        </div>

        {/* Live App Showcase */}
        <div id="showcase" className="mx-auto mt-14 max-w-6xl px-4 sm:px-6">
          <div className="rounded-3xl border border-[#2E275E] bg-[#15122B]/70 p-3 shadow-2xl backdrop-blur-md sm:p-4">
            {/* Tabs */}
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3 border-b border-[#2E275E]/60 px-2 pb-3">
              <div className="flex items-center gap-2">
                <span className="h-3 w-3 rounded-full bg-red-500/80" />
                <span className="h-3 w-3 rounded-full bg-amber-500/80" />
                <span className="h-3 w-3 rounded-full bg-emerald-500/80" />
                <span className="ml-2 hidden font-mono text-xs text-[#8D87B8] sm:inline-block">
                  Kivora Desktop App Preview
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-1 sm:gap-2">
                {screenshots.map((s, idx) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setActiveTab(idx)}
                    className={`rounded-xl px-3 py-1 text-xs font-semibold transition-all ${
                      activeTab === idx
                        ? "bg-[#5547F5] text-white shadow-sm"
                        : "bg-[#1D183B] text-[#8D87B8] hover:text-white"
                    }`}
                  >
                    {s.title}
                  </button>
                ))}
              </div>
            </div>

            {/* Screen Image with Caption */}
            <div className="relative overflow-hidden rounded-2xl border border-[#2E275E] bg-[#0C0A1D]">
              <img
                src={screenshots[activeTab].src}
                alt={screenshots[activeTab].title}
                className="w-full object-cover object-top transition-all duration-300"
              />
              <div className="border-t border-[#2E275E] bg-[#15122B]/95 p-3 text-xs text-white sm:px-4">
                <span className="font-bold text-[#D9F65E]">
                  {screenshots[activeTab].title}:
                </span>{" "}
                <span className="text-[#8D87B8]">
                  {screenshots[activeTab].caption}
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* USP Section */}
      <section id="usp" className="border-t border-[#2E275E]/40 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mx-auto mb-14 max-w-2xl text-center">
            <span className="font-mono text-xs font-semibold uppercase tracking-widest text-[#D9F65E]">
              Core Differentiators
            </span>
            <h2 className="mt-2 font-display text-3xl font-bold text-white sm:text-4xl">
              Why students pick Kivora over generic chatbots
            </h2>
            <p className="mt-3 text-sm text-[#8D87B8] sm:text-base">
              Built for real academic rigor, verified deliverables, and total
              data privacy.
            </p>
          </div>

          <div className="grid gap-6 md:grid-cols-3">
            <div className="rounded-3xl border border-[#2E275E] bg-[#15122B]/70 p-6 transition-all hover:border-[#D9F65E]/40 hover:-translate-y-1">
              <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-2xl border border-[#5547F5]/40 bg-[#5547F5]/20 text-[#D9F65E]">
                <Lock className="h-6 w-6" />
              </div>
              <h3 className="font-display text-lg font-bold text-white">
                100% Local & Private
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#8D87B8]">
                Your coursework, notes, and chats stay on your computer in an
                encrypted OS keyring and local SQLite database. Never scraped or
                re-trained on.
              </p>
            </div>

            <div className="rounded-3xl border border-[#2E275E] bg-[#15122B]/70 p-6 transition-all hover:border-[#D9F65E]/40 hover:-translate-y-1">
              <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-2xl border border-[#5547F5]/40 bg-[#5547F5]/20 text-[#D9F65E]">
                <FileCheck2 className="h-6 w-6" />
              </div>
              <h3 className="font-display text-lg font-bold text-white">
                Rubric Verification
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#8D87B8]">
                The agent doesn't just guess; it breaks assignment briefs into
                steps, runs Python code sandboxes, and verifies criteria against
                your grading rubric.
              </p>
            </div>

            <div className="rounded-3xl border border-[#2E275E] bg-[#15122B]/70 p-6 transition-all hover:border-[#D9F65E]/40 hover:-translate-y-1">
              <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-2xl border border-[#5547F5]/40 bg-[#5547F5]/20 text-[#D9F65E]">
                <Cpu className="h-6 w-6" />
              </div>
              <h3 className="font-display text-lg font-bold text-white">
                Bring Your Own Key or Ollama
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#8D87B8]">
                No $20/month subscription. Connect OpenAI, OpenRouter, Groq, or
                run 100% offline with a local Ollama model for zero cost.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Installation Guide */}
      <section id="guide" className="border-t border-[#2E275E]/40 py-20">
        <div className="mx-auto max-w-5xl px-4 sm:px-6">
          <div className="mx-auto mb-14 max-w-2xl text-center">
            <span className="font-mono text-xs font-semibold uppercase tracking-widest text-[#D9F65E]">
              Setup Instructions
            </span>
            <h2 className="mt-2 font-display text-3xl font-bold text-white sm:text-4xl">
              Installation in 3 Simple Steps
            </h2>
          </div>

          <div className="mb-8 flex justify-center">
            <div className="inline-flex rounded-2xl border border-[#2E275E] bg-[#15122B] p-1 text-sm font-medium">
              <button
                type="button"
                onClick={() => setGuideOS("windows")}
                className={`rounded-xl px-5 py-2 font-semibold transition-all ${
                  guideOS === "windows"
                    ? "bg-[#5547F5] text-white"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                Windows (Recommended)
              </button>
              <button
                type="button"
                onClick={() => setGuideOS("macos")}
                className={`rounded-xl px-5 py-2 font-semibold transition-all ${
                  guideOS === "macos"
                    ? "bg-[#5547F5] text-white"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                macOS
              </button>
              <button
                type="button"
                onClick={() => setGuideOS("linux")}
                className={`rounded-xl px-5 py-2 font-semibold transition-all ${
                  guideOS === "linux"
                    ? "bg-[#5547F5] text-white"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                Linux / CLI
              </button>
            </div>
          </div>

          {guideOS === "windows" ? (
            <div className="space-y-4">
              <div className="flex flex-col items-start gap-5 rounded-2xl border border-[#2E275E] bg-[#15122B]/70 p-6 sm:flex-row">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#D9F65E] font-display text-lg font-extrabold text-[#0C0A1D]">
                  1
                </div>
                <div className="flex-1">
                  <h3 className="font-display text-base font-bold text-white">
                    Download the Windows Setup Installer (.exe)
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#8D87B8]">
                    Click below to get the official installer directly from
                    GitHub. No zip extraction needed.
                  </p>
                  <a
                    href="https://github.com/ubaidull123/Kivora/releases/latest"
                    className="mt-3 inline-flex items-center gap-2 rounded-xl border border-[#D9F65E]/30 bg-[#D9F65E]/10 px-3.5 py-1.5 text-xs font-bold text-[#D9F65E] hover:bg-[#D9F65E] hover:text-[#0C0A1D]"
                  >
                    Download Kivora-Setup-1.0.0.exe &rarr;
                  </a>
                </div>
              </div>

              <div className="flex flex-col items-start gap-5 rounded-2xl border border-[#2E275E] bg-[#15122B]/70 p-6 sm:flex-row">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#D9F65E] font-display text-lg font-extrabold text-[#0C0A1D]">
                  2
                </div>
                <div className="flex-1">
                  <h3 className="font-display text-base font-bold text-white">
                    Run the Installer
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#8D87B8]">
                    Double-click the .exe file. It installs Kivora into your
                    user profile and registers the command on your system PATH
                    automatically.
                  </p>
                </div>
              </div>

              <div className="flex flex-col items-start gap-5 rounded-2xl border border-[#2E275E] bg-[#15122B]/70 p-6 sm:flex-row">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#D9F65E] font-display text-lg font-extrabold text-[#0C0A1D]">
                  3
                </div>
                <div className="flex-1">
                  <h3 className="font-display text-base font-bold text-white">
                    First-Run Setup & Start Studying
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#8D87B8]">
                    Enter your name and pick your preferred AI model (or click
                    "Set up later") to jump right into your study dashboard.
                  </p>
                </div>
              </div>
            </div>
          ) : null}

          {guideOS === "macos" ? (
            <div className="rounded-2xl border border-[#2E275E] bg-[#15122B]/70 p-6">
              <span className="inline-block rounded-full border border-[#D9F65E]/20 bg-[#D9F65E]/10 px-2.5 py-0.5 text-xs font-bold text-[#D9F65E]">
                Coming soon to native .dmg
              </span>
              <h3 className="mt-3 font-display text-base font-bold text-white">
                Run on Mac via Terminal
              </h3>
              <p className="mt-1 text-sm text-[#8D87B8]">
                While the standalone macOS bundle completes notarization, you can
                run Kivora on Mac with one command:
              </p>
              <div className="mt-3 rounded-xl border border-[#2E275E] bg-[#0C0A1D] p-3 font-mono text-xs text-[#D9F65E]">
                <code>git clone https://github.com/ubaidull123/Kivora.git &amp;&amp; cd Kivora &amp;&amp; ./scripts/dev.py</code>
              </div>
            </div>
          ) : null}

          {guideOS === "linux" ? (
            <div className="rounded-2xl border border-[#2E275E] bg-[#15122B]/70 p-6">
              <h3 className="font-display text-base font-bold text-white">
                Install on Linux / WSL via UV
              </h3>
              <p className="mt-1 text-sm text-[#8D87B8]">
                Install globally into isolated user tools with Astral's uv:
              </p>
              <div className="mt-3 rounded-xl border border-[#2E275E] bg-[#0C0A1D] p-3 font-mono text-xs text-[#D9F65E]">
                <code>uv tool install --from git+https://github.com/ubaidull123/Kivora.git kivora</code>
              </div>
            </div>
          ) : null}
        </div>
      </section>

      {/* Author & Story Section */}
      <section id="story" className="border-t border-[#2E275E]/40 py-20">
        <div className="mx-auto max-w-4xl px-4 sm:px-6">
          <div className="rounded-3xl border border-[#5547F5]/40 bg-[#15122B]/80 p-8 sm:p-10">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#D9F65E] px-3 py-1 text-xs font-bold text-[#0C0A1D]">
              <Sparkles className="h-3 w-3" />
              The Kivora Story
            </span>

            <h2 className="mt-4 font-display text-2xl font-bold text-white sm:text-3xl">
              "This is my application-ish — mostly vibe coded 🙂"
            </h2>

            <p className="mt-4 text-sm leading-7 text-[#F5F4FD]/90 sm:text-base">
              I built Kivora because I was tired of generic chatbots that
              hallucinate textbook quotes and demand $20 every month just to keep
              your notes trapped in the cloud. Kivora is local-first, free, and
              built from the ground up for real academic coursework.
            </p>

            <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-t border-[#2E275E]/60 pt-6">
              <div>
                <p className="font-display text-sm font-semibold text-[#8B7FF8]">
                  — Ubaidi, Creator of Kivora
                </p>
                <p className="text-xs text-[#8D87B8]">
                  Built for students worldwide
                </p>
              </div>

              <a
                href="https://github.com/ubaidull123/Kivora"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#2E275E] bg-[#1D183B] px-4 py-2 text-xs font-semibold text-white hover:border-[#8B7FF8]"
              >
                View on GitHub
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[#2E275E]/60 bg-[#0C0A1D] py-10 text-xs text-[#8D87B8]">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 sm:flex-row sm:px-6">
          <p>© 2026 Kivora. Free & Open Source under the MIT License.</p>
          <div className="flex items-center gap-6">
            <a
              href="https://github.com/ubaidull123/Kivora"
              className="hover:text-white"
            >
              GitHub
            </a>
            <a
              href="https://github.com/ubaidull123/Kivora/releases"
              className="hover:text-white"
            >
              Releases
            </a>
            <a
              href="https://github.com/ubaidull123/Kivora/issues"
              className="hover:text-white"
            >
              Support & Bugs
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default function App() {
  if (CLERK_PUBLISHABLE_KEY) {
    return (
      <ClerkProvider publishableKey={CLERK_PUBLISHABLE_KEY}>
        <LandingContent />
      </ClerkProvider>
    );
  }
  return <LandingContent />;
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
