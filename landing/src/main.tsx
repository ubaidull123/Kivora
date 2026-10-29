import React, { useEffect, useState } from "react";
import ReactDOM from "react-dom/client";
import {
  ClerkProvider,
  SignedIn,
  SignedOut,
  UserButton,
} from "@clerk/clerk-react";
import { AuthPage, CALLBACK_STORAGE_KEY, safeCallbackTarget } from "./AuthPage";
import { AdminReports } from "./AdminReports";
import {
  Apple,
  BookOpen,
  CheckCircle2,
  ChevronRight,
  Circle,
  Copy,
  Download,
  FileCheck2,
  FileText,
  GraduationCap,
  Lock,
  MessageSquare,
  Monitor,
  Sparkles,
  Terminal,
} from "lucide-react";
import "./index.css";

const CLERK_PUBLISHABLE_KEY =
  import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.trim() || "";

const WINDOWS_EXE_URL = "/download/windows";
const CLI_INSTALL_CMD = "curl -fsSL https://kivora.ubaidullahsaeed.me/install.sh | bash";
const WIN_CLI_INSTALL_CMD = 'powershell -c "irm https://kivora.ubaidullahsaeed.me/install.ps1 | iex"';
const CANONICAL_AUTH_ORIGIN = "https://kivora.ubaidullahsaeed.me";
const IS_VERCEL_HOST = window.location.hostname.endsWith(".vercel.app");

function ClerkNav() {
  if (!CLERK_PUBLISHABLE_KEY) {
    return null;
  }
  // Always land on the real /auth page: it keeps the callback alive and can
  // hand the session back to the desktop app, which a modal cannot.
  const authHref = IS_VERCEL_HOST
    ? `${CANONICAL_AUTH_ORIGIN}/auth`
    : "/auth";
  return (
    <div className="flex items-center gap-2">
      <SignedOut>
        <a
          href={authHref}
          className="rounded-full border border-[#2E275E] bg-[#15122B] px-4 py-1.5 text-xs font-semibold text-white transition-colors hover:border-[#8B7FF8]"
        >
          Sign in
        </a>
      </SignedOut>
      <SignedIn>
        <UserButton />
      </SignedIn>
    </div>
  );
}

interface CourseItem {
  id: string;
  code: string;
  name: string;
  term: string;
  filesCount: number;
}

const COURSES: CourseItem[] = [
  {
    id: "cs224n",
    code: "CS 224N",
    name: "Natural Language Processing",
    term: "Spring 2026",
    filesCount: 4,
  },
  {
    id: "cog108",
    code: "COG 108",
    name: "Neural Data Modeling",
    term: "Spring 2026",
    filesCount: 2,
  },
];

function SimulatedAppWindow() {
  const [selectedCourse, setSelectedCourse] = useState(COURSES[0].id);
  const [activeTab, setActiveTab] = useState<"agent" | "rubric" | "files">("agent");

  const activeCourse = COURSES.find((c) => c.id === selectedCourse) || COURSES[0];

  return (
    <div className="mx-auto w-full max-w-5xl rounded-2xl border border-[#2E275E]/90 bg-[#0E0C1C] text-left shadow-2xl shadow-[#5547F5]/10 overflow-hidden ring-1 ring-white/5">
      {/* Titlebar */}
      <div className="flex h-11 items-center justify-between border-b border-[#201D38] bg-[#120F24] px-4 select-none">
        <div className="flex items-center gap-2">
          <span className="h-3 w-3 rounded-full bg-[#FF5F56]/90 border border-[#E0443E]" />
          <span className="h-3 w-3 rounded-full bg-[#FFBD2E]/90 border border-[#DEA123]" />
          <span className="h-3 w-3 rounded-full bg-[#27C93F]/90 border border-[#1AAB29]" />
          <span className="ml-3 font-mono text-xs text-[#8D87B8]">
            Kivora — {activeCourse.code}: {activeCourse.name}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-400">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
            Local SQLite · Ready
          </span>
        </div>
      </div>

      {/* App Body */}
      <div className="grid grid-cols-1 md:grid-cols-12 min-h-[460px]">
        {/* Left Sidebar */}
        <div className="border-b md:border-b-0 md:border-r border-[#201D38] bg-[#0A0817] p-4 md:col-span-4 flex flex-col justify-between">
          <div>
            {/* Student Profile Card */}
            <div className="flex items-center gap-3 rounded-xl border border-[#201D38] bg-[#120F24]/80 p-3 mb-5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-tr from-[#5547F5] to-[#8B7FF8] font-bold text-white text-xs">
                SV
              </div>
              <div className="overflow-hidden">
                <div className="font-semibold text-xs text-white truncate">
                  Sophia Vance
                </div>
                <div className="text-[11px] text-[#8D87B8] truncate">
                  Computer Science & Cognition
                </div>
              </div>
            </div>

            {/* Courses Navigation */}
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#6B6590] mb-2 px-1">
              Active Courses
            </div>
            <div className="space-y-1.5 mb-6">
              {COURSES.map((course) => {
                const isActive = course.id === selectedCourse;
                return (
                  <button
                    key={course.id}
                    type="button"
                    onClick={() => setSelectedCourse(course.id)}
                    className={`w-full flex items-center justify-between rounded-xl px-3 py-2 text-xs font-medium transition-all text-left ${
                      isActive
                        ? "bg-[#5547F5]/20 border border-[#5547F5]/60 text-white"
                        : "border border-transparent text-[#8D87B8] hover:bg-[#15122B] hover:text-white"
                    }`}
                  >
                    <div>
                      <div className="font-semibold">{course.code}</div>
                      <div className="text-[10px] text-[#6B6590] truncate max-w-[140px]">
                        {course.name}
                      </div>
                    </div>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-mono ${
                        isActive
                          ? "bg-[#5547F5] text-white"
                          : "bg-[#201D38] text-[#8D87B8]"
                      }`}
                    >
                      {course.filesCount} files
                    </span>
                  </button>
                );
              })}
            </div>

            {/* View Switchers */}
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#6B6590] mb-2 px-1">
              Workspace
            </div>
            <div className="space-y-1">
              <button
                type="button"
                onClick={() => setActiveTab("agent")}
                className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                  activeTab === "agent"
                    ? "bg-[#1D183B] text-[#D9F65E]"
                    : "text-[#8D87B8] hover:text-white hover:bg-[#15122B]"
                }`}
              >
                <Sparkles className="h-4 w-4" />
                <span>Agent Assistant</span>
                <span className="ml-auto h-1.5 w-1.5 rounded-full bg-[#D9F65E]" />
              </button>

              <button
                type="button"
                onClick={() => setActiveTab("rubric")}
                className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                  activeTab === "rubric"
                    ? "bg-[#1D183B] text-[#D9F65E]"
                    : "text-[#8D87B8] hover:text-white hover:bg-[#15122B]"
                }`}
              >
                <FileCheck2 className="h-4 w-4" />
                <span>Rubric Checklist</span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab("files")}
                className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                  activeTab === "files"
                    ? "bg-[#1D183B] text-[#D9F65E]"
                    : "text-[#8D87B8] hover:text-white hover:bg-[#15122B]"
                }`}
              >
                <BookOpen className="h-4 w-4" />
                <span>Course Library</span>
              </button>
            </div>
          </div>

          <div className="pt-4 border-t border-[#201D38]/60 text-[11px] text-[#6B6590] flex items-center justify-between">
            <span>Model: Claude 3.5 Sonnet</span>
            <span className="font-mono text-[#D9F65E]">BYOK</span>
          </div>
        </div>

        {/* Right Main Content */}
        <div className="bg-[#0E0C1C] p-5 md:col-span-8 flex flex-col justify-between">
          {activeTab === "agent" && (
            <div className="space-y-4">
              {/* Header Context */}
              <div className="flex items-center justify-between border-b border-[#201D38] pb-3">
                <div>
                  <h4 className="font-semibold text-sm text-white flex items-center gap-2">
                    <MessageSquare className="h-4 w-4 text-[#8B7FF8]" />
                    Homework 3: Scaled Attention Derivation
                  </h4>
                  <p className="text-xs text-[#8D87B8] mt-0.5">
                    Grounded in <span className="text-slate-300 font-mono">Lecture_07_Attention.pdf</span> & rubric criteria
                  </p>
                </div>
                <span className="rounded-full bg-[#5547F5]/20 border border-[#5547F5]/40 px-2.5 py-0.5 text-[10px] font-semibold text-[#8B7FF8]">
                  Verified Rubric Match
                </span>
              </div>

              {/* Student Question */}
              <div className="flex items-start gap-3 justify-end">
                <div className="rounded-2xl rounded-tr-sm bg-[#5547F5] px-4 py-2.5 text-xs text-white max-w-[85%] shadow-sm">
                  "Does my scaling factor of 1/√d_k satisfy Section 2 of Professor Manning's rubric, and what slide references the variance proof?"
                </div>
                <div className="h-7 w-7 rounded-full bg-[#5547F5]/40 border border-[#5547F5] flex items-center justify-center text-[10px] font-bold text-white shrink-0">
                  SV
                </div>
              </div>

              {/* AI Agent Response */}
              <div className="flex items-start gap-3">
                <div className="h-7 w-7 rounded-full bg-[#15122B] border border-[#5547F5]/60 flex items-center justify-center text-[#D9F65E] shrink-0">
                  <Sparkles className="h-3.5 w-3.5" />
                </div>
                <div className="space-y-2.5 max-w-[90%]">
                  {/* Reasoning Step Card */}
                  <div className="rounded-xl border border-[#2E275E]/80 bg-[#15122B]/70 p-3 text-xs">
                    <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#8B7FF8] mb-1.5">
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                      <span>Audited against Course Rubric & Slides</span>
                    </div>
                    <ul className="space-y-1 text-[11px] text-[#A5A0CE]">
                      <li>• Checked <span className="font-mono text-slate-200">Lecture 7, Slide 18</span>: "Why scale? As d_k grows, dot products grow large, pushing softmax into tiny gradients."</li>
                      <li>• Local Python verification: Confirmed variance of dot products equals d_k for independent Gaussian keys/queries.</li>
                    </ul>
                  </div>

                  {/* Formatted Answer */}
                  <div className="rounded-2xl rounded-tl-sm border border-[#201D38] bg-[#120F24] p-4 text-xs text-slate-200 leading-relaxed shadow-sm">
                    <p className="font-semibold text-white mb-1.5">
                      Yes — you will receive full points (10/10) for Section 2.
                    </p>
                    <p className="text-[#A5A0CE] mb-2.5">
                      Your scaling factor <span className="font-mono text-[#D9F65E]">1 / √d_k</span> counteracts the variance growth. In your final writeup, be sure to cite <span className="italic text-slate-300">Vaswani et al. (2017) §3.2.1</span> as requested on the assignment sheet.
                    </p>
                    <div className="inline-flex items-center gap-2 rounded-lg bg-[#1E1940] px-2.5 py-1 text-[11px] font-medium text-[#D9F65E]">
                      <FileCheck2 className="h-3.5 w-3.5" />
                      Criteria 2.1: Mathematical Proof verified
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === "rubric" && (
            <div className="space-y-4">
              <div className="border-b border-[#201D38] pb-3">
                <h4 className="font-semibold text-sm text-white">
                  Homework 3: Academic Rubric Breakdown
                </h4>
                <div className="mt-2 flex items-center justify-between text-xs text-[#8D87B8]">
                  <span>Progress: 3 of 4 criteria complete</span>
                  <span className="font-bold text-[#D9F65E]">75% / 35 pts earned</span>
                </div>
                <div className="mt-1.5 h-2 w-full rounded-full bg-[#15122B] overflow-hidden">
                  <div className="h-full bg-gradient-to-r from-[#5547F5] to-[#D9F65E] w-3/4 rounded-full" />
                </div>
              </div>

              <div className="space-y-2 text-xs">
                <div className="flex items-start gap-3 rounded-xl border border-[#2E275E]/60 bg-[#15122B]/60 p-3">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-white">
                      Part 1: Scaled Dot-Product Attention Implementation (10 pts)
                    </div>
                    <div className="text-[11px] text-[#8D87B8]">
                      Verified via built-in Python WASM test suite.
                    </div>
                  </div>
                </div>

                <div className="flex items-start gap-3 rounded-xl border border-[#2E275E]/60 bg-[#15122B]/60 p-3">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-white">
                      Part 2: Softmax Gradient & Variance Derivation (15 pts)
                    </div>
                    <div className="text-[11px] text-[#8D87B8]">
                      Mathematical proof matches Lecture 7, Slide 18.
                    </div>
                  </div>
                </div>

                <div className="flex items-start gap-3 rounded-xl border border-[#2E275E]/60 bg-[#15122B]/60 p-3">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-white">
                      Part 3: Multi-Head Projection Dimensions (10 pts)
                    </div>
                    <div className="text-[11px] text-[#8D87B8]">
                      Linear projections (h=8, d_k=64) confirmed against specs.
                    </div>
                  </div>
                </div>

                <div className="flex items-start gap-3 rounded-xl border border-[#201D38] bg-[#0A0817] p-3 opacity-80">
                  <Circle className="h-4 w-4 text-[#8D87B8] shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-slate-300">
                      Part 4: Ablation Study on BLEU Score vs Head Count
                    </div>
                    <div className="text-[11px] text-[#8D87B8]">
                      Pending test set run. Due Friday 11:59 PM.
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === "files" && (
            <div className="space-y-4">
              <div className="border-b border-[#201D38] pb-3">
                <h4 className="font-semibold text-sm text-white">
                  Course Reference Materials & Textbooks
                </h4>
                <p className="text-xs text-[#8D87B8] mt-0.5">
                  Indexed locally in your private SQLite database. Zero cloud sync.
                </p>
              </div>

              <div className="space-y-2 text-xs">
                <div className="flex items-center justify-between rounded-xl border border-[#201D38] bg-[#15122B]/70 p-3">
                  <div className="flex items-center gap-3">
                    <FileText className="h-5 w-5 text-[#8B7FF8]" />
                    <div>
                      <div className="font-medium text-white">
                        Lecture_07_MultiHead_Attention.pdf
                      </div>
                      <div className="text-[11px] text-[#8D87B8]">
                        42 Slides · Indexed & Grounded
                      </div>
                    </div>
                  </div>
                  <span className="rounded bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 text-[10px] text-emerald-400">
                    Active Grounding
                  </span>
                </div>

                <div className="flex items-center justify-between rounded-xl border border-[#201D38] bg-[#15122B]/70 p-3">
                  <div className="flex items-center gap-3">
                    <FileText className="h-5 w-5 text-[#8B7FF8]" />
                    <div>
                      <div className="font-medium text-white">
                        CS224N_Assignment_3_Brief.pdf
                      </div>
                      <div className="text-[11px] text-[#8D87B8]">
                        Grading Rubric Extracted
                      </div>
                    </div>
                  </div>
                  <span className="rounded bg-[#5547F5]/20 border border-[#5547F5]/40 px-2 py-0.5 text-[10px] text-[#8B7FF8]">
                    Rubric Parsed
                  </span>
                </div>

                <div className="flex items-center justify-between rounded-xl border border-[#201D38] bg-[#15122B]/70 p-3">
                  <div className="flex items-center gap-3">
                    <FileText className="h-5 w-5 text-[#8B7FF8]" />
                    <div>
                      <div className="font-medium text-white">
                        Jurafsky_Martin_Speech_and_Language_Ch10.pdf
                      </div>
                      <div className="text-[11px] text-[#8D87B8]">
                        Primary Textbook Reference
                      </div>
                    </div>
                  </div>
                  <span className="rounded bg-[#201D38] px-2 py-0.5 text-[10px] text-[#8D87B8]">
                    Reference
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* Interactive Footer Controls */}
          <div className="mt-5 pt-3 border-t border-[#201D38] flex items-center justify-between text-xs text-[#8D87B8]">
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              <span>Offline Encrypted Storage</span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setActiveTab(activeTab === "agent" ? "rubric" : activeTab === "rubric" ? "files" : "agent")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#2E275E] bg-[#15122B] px-3 py-1 font-semibold text-slate-200 hover:border-[#8B7FF8] transition-colors"
              >
                <span>Next Tab</span>
                <ChevronRight className="h-3 w-3" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function LandingContent() {
  const [heroOS, setHeroOS] = useState<"windows" | "macos" | "linux">("windows");
  const [guideOS, setGuideOS] = useState<"windows" | "macos" | "linux">("windows");
  const [copiedCmd, setCopiedCmd] = useState(false);

  const copyCommand = (cmd: string) => {
    navigator.clipboard.writeText(cmd);
    setCopiedCmd(true);
    setTimeout(() => setCopiedCmd(false), 2000);
  };

  return (
    <div className="min-h-screen bg-[#0C0A1D] text-slate-100 selection:bg-[#5547F5] selection:text-white">
      {/* Navigation */}
      <header className="sticky top-0 z-40 border-b border-[#201D38]/80 bg-[#0C0A1D]/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <a href="#" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-tr from-[#5547F5] to-[#7B6DF9] shadow-md shadow-[#5547F5]/20">
              <GraduationCap className="h-5 w-5 text-[#D9F65E]" />
            </div>
            <span className="font-display text-xl font-bold tracking-tight text-white">
              Kivora
            </span>
          </a>

          <nav className="hidden items-center gap-8 text-sm font-medium text-[#8D87B8] md:flex">
            <a href="#preview" className="transition-colors hover:text-white">
              Live Preview
            </a>
            <a href="#features" className="transition-colors hover:text-white">
              Features
            </a>
            <a href="#download" className="transition-colors hover:text-white">
              Install & Setup
            </a>
            <a href="#about" className="transition-colors hover:text-white">
              About
            </a>
          </nav>

          <div className="flex items-center gap-3">
            <ClerkNav />
            <a
              href={WINDOWS_EXE_URL}
              download="Kivora-Setup.exe"
              className="inline-flex items-center gap-2 rounded-xl bg-[#D9F65E] px-4 py-2 text-xs font-bold text-[#0C0A1D] shadow-md shadow-[#D9F65E]/15 transition-all hover:bg-[#e4fc76]"
            >
              <Download className="h-3.5 w-3.5" />
              Download .exe
            </a>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden pt-16 pb-20 sm:pt-24 sm:pb-28">
        <div className="mx-auto max-w-5xl px-4 text-center sm:px-6">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-[#2E275E] bg-[#120F24] px-4 py-1.5 text-xs font-medium text-[#8B7FF8]">
            <Sparkles className="h-3.5 w-3.5 text-[#D9F65E]" />
            <span>The Local-First AI Study Copilot</span>
          </div>

          <h1 className="font-display text-4xl font-extrabold tracking-tight text-white sm:text-6xl sm:leading-tight">
            Study with AI that actually knows
            <span className="mt-2 block bg-gradient-to-r from-[#D9F65E] via-[#8B7FF8] to-[#60A5FA] bg-clip-text text-transparent">
              your course syllabus and rubrics.
            </span>
          </h1>

          <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-[#8D87B8] sm:text-lg">
            Grounded directly in your textbooks, lecture slides, and professor
            grading criteria. Runs privately on your machine with 100% local storage.
          </p>

          {/* Clean OS Selector in Hero */}
          <div className="mt-8 flex justify-center">
            <div className="inline-flex rounded-2xl border border-[#201D38] bg-[#120F24] p-1 text-xs font-semibold">
              <button
                type="button"
                onClick={() => {
                  setHeroOS("windows");
                  setGuideOS("windows");
                }}
                className={`flex items-center gap-1.5 rounded-xl px-4 py-2 transition-all ${
                  heroOS === "windows"
                    ? "bg-[#5547F5] text-white shadow-sm"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                <Monitor className="h-3.5 w-3.5" />
                Windows
              </button>
              <button
                type="button"
                onClick={() => {
                  setHeroOS("macos");
                  setGuideOS("macos");
                }}
                className={`flex items-center gap-1.5 rounded-xl px-4 py-2 transition-all ${
                  heroOS === "macos"
                    ? "bg-[#5547F5] text-white shadow-sm"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                <Apple className="h-3.5 w-3.5" />
                macOS
              </button>
              <button
                type="button"
                onClick={() => {
                  setHeroOS("linux");
                  setGuideOS("linux");
                }}
                className={`flex items-center gap-1.5 rounded-xl px-4 py-2 transition-all ${
                  heroOS === "linux"
                    ? "bg-[#5547F5] text-white shadow-sm"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                <Terminal className="h-3.5 w-3.5" />
                Linux
              </button>
            </div>
          </div>

          {/* OS-Specific Hero Action Card */}
          <div className="mt-6 flex flex-col items-center justify-center">
            {heroOS === "windows" && (
              <div className="flex flex-col items-center gap-4 w-full max-w-xl">
                <div className="flex flex-col items-center gap-2">
                  <a
                    href={WINDOWS_EXE_URL}
                    download="Kivora-Setup.exe"
                    className="inline-flex items-center gap-2.5 rounded-2xl bg-[#5547F5] px-8 py-4 text-sm font-bold text-white shadow-lg shadow-[#5547F5]/25 transition-all transform hover:-translate-y-0.5 hover:bg-[#6355f6]"
                  >
                    <Download className="h-4 w-4" />
                    Download for Windows (.exe)
                  </a>
                  <span className="text-xs text-[#8D87B8]">
                    Direct installer · Adds to Start Menu & PATH · Windows 10 & 11
                  </span>
                </div>

                <div className="w-full pt-1">
                  <div className="relative rounded-2xl border border-[#2E275E] bg-[#120F24] p-3 text-left shadow-lg font-mono text-xs text-[#D9F65E] flex items-center justify-between">
                    <div className="truncate pr-3 flex items-center gap-2">
                      <span className="text-[#8D87B8] font-sans text-xs">Terminal:</span>
                      <code className="truncate">{WIN_CLI_INSTALL_CMD}</code>
                    </div>
                    <button
                      type="button"
                      onClick={() => copyCommand(WIN_CLI_INSTALL_CMD)}
                      className="shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl font-semibold text-xs text-white bg-[#5547F5] hover:bg-[#6355f6] transition-colors"
                    >
                      <Copy className="h-3.5 w-3.5" />
                      <span>{copiedCmd ? "Copied!" : "Copy"}</span>
                    </button>
                  </div>
                  <p className="mt-2 text-center text-xs text-[#8D87B8]">
                    If the .exe installer doesn&apos;t run on your PC, paste this into Command Prompt. It automatically creates a Desktop icon so you can open Kivora anytime without the terminal.
                  </p>
                </div>
              </div>
            )}

            {heroOS === "macos" && (
              <div className="w-full max-w-xl">
                <div className="relative rounded-2xl border border-[#2E275E] bg-[#120F24] p-3 text-left shadow-lg font-mono text-xs text-[#D9F65E] flex items-center justify-between">
                  <div className="truncate pr-3">
                    <code>{CLI_INSTALL_CMD}</code>
                  </div>
                  <button
                    type="button"
                    onClick={() => copyCommand(CLI_INSTALL_CMD)}
                    className="shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl font-semibold text-xs text-white bg-[#5547F5] hover:bg-[#6355f6] transition-colors"
                  >
                    <Copy className="h-3.5 w-3.5" />
                    <span>{copiedCmd ? "Copied!" : "Copy"}</span>
                  </button>
                </div>
                <div className="mt-2.5 flex items-center justify-center gap-3 text-xs text-[#8D87B8]">
                  <span>Apple Silicon & Intel</span>
                  <span>·</span>
                  <span>macOS 12+</span>
                  <span>·</span>
                  <a href="#download" className="text-[#8B7FF8] hover:underline">
                    View Setup Guide &darr;
                  </a>
                </div>
              </div>
            )}

            {heroOS === "linux" && (
              <div className="w-full max-w-xl">
                <div className="relative rounded-2xl border border-[#2E275E] bg-[#120F24] p-3 text-left shadow-lg font-mono text-xs text-[#D9F65E] flex items-center justify-between">
                  <div className="truncate pr-3">
                    <code>{CLI_INSTALL_CMD}</code>
                  </div>
                  <button
                    type="button"
                    onClick={() => copyCommand(CLI_INSTALL_CMD)}
                    className="shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl font-semibold text-xs text-white bg-[#5547F5] hover:bg-[#6355f6] transition-colors"
                  >
                    <Copy className="h-3.5 w-3.5" />
                    <span>{copiedCmd ? "Copied!" : "Copy"}</span>
                  </button>
                </div>
                <div className="mt-2.5 flex items-center justify-center gap-3 text-xs text-[#8D87B8]">
                  <span>Ubuntu, Debian, Fedora, Arch, WSL</span>
                  <span>·</span>
                  <a href="#download" className="text-[#8B7FF8] hover:underline">
                    View Setup Guide &darr;
                  </a>
                </div>
              </div>
            )}
          </div>

          <div className="mt-7 flex items-center justify-center gap-6 text-xs text-[#8D87B8]">
            <span>Free & Open Source</span>
            <span>·</span>
            <span>Zero Cloud Subscriptions</span>
            <span>·</span>
            <span>100% Private SQLite</span>
          </div>
        </div>

        {/* Live Interactive App Window */}
        <div id="preview" className="mx-auto mt-14 max-w-5xl px-4 sm:px-6">
          <SimulatedAppWindow />
        </div>
      </section>

      {/* Core Features */}
      <section id="features" className="border-t border-[#201D38]/60 py-20 bg-[#0A0817]/60">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mx-auto mb-14 max-w-2xl text-center">
            <h2 className="font-display text-3xl font-bold text-white sm:text-4xl">
              Built for real academic rigor
            </h2>
            <p className="mt-3 text-sm text-[#8D87B8] sm:text-base">
              Say goodbye to generic chatbot hallucinations and monthly subscription paywalls.
            </p>
          </div>

          <div className="grid gap-6 md:grid-cols-3">
            <div className="rounded-2xl border border-[#201D38] bg-[#120F24]/80 p-6 transition-all hover:border-[#5547F5]/50">
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-[#5547F5]/20 text-[#D9F65E]">
                <BookOpen className="h-5 w-5" />
              </div>
              <h3 className="font-display text-lg font-bold text-white">
                Course Syllabus Grounding
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#8D87B8]">
                Attach textbooks, slide decks, and readings. The assistant answers
                from your actual materials with specific slide and page citations.
              </p>
            </div>

            <div className="rounded-2xl border border-[#201D38] bg-[#120F24]/80 p-6 transition-all hover:border-[#5547F5]/50">
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-[#5547F5]/20 text-[#D9F65E]">
                <FileCheck2 className="h-5 w-5" />
              </div>
              <h3 className="font-display text-lg font-bold text-white">
                Rubric Verification
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#8D87B8]">
                Break complex assignment briefs into actionable checkpoints. Evaluates
                your work against your professor's criteria before submission.
              </p>
            </div>

            <div className="rounded-2xl border border-[#201D38] bg-[#120F24]/80 p-6 transition-all hover:border-[#5547F5]/50">
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-[#5547F5]/20 text-[#D9F65E]">
                <Lock className="h-5 w-5" />
              </div>
              <h3 className="font-display text-lg font-bold text-white">
                100% Local & Private
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#8D87B8]">
                Your coursework and notes stay on your machine in an SQLite database.
                Bring your own API key or run free offline with Ollama.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Comprehensive Installation & Setup Guide */}
      <section id="download" className="border-t border-[#201D38]/60 py-20">
        <div className="mx-auto max-w-4xl px-4 sm:px-6">
          <div className="mx-auto mb-12 max-w-2xl text-center">
            <h2 className="font-display text-3xl font-bold text-white sm:text-4xl">
              Install & Setup Guide
            </h2>
            <p className="mt-2 text-sm text-[#8D87B8]">
              Step-by-step instructions to get Kivora running on your machine.
            </p>
          </div>

          {/* OS Switcher */}
          <div className="mb-8 flex justify-center">
            <div className="inline-flex rounded-2xl border border-[#201D38] bg-[#120F24] p-1 text-sm font-medium">
              <button
                type="button"
                onClick={() => setGuideOS("windows")}
                className={`flex items-center gap-2 rounded-xl px-5 py-2.5 font-semibold transition-all ${
                  guideOS === "windows"
                    ? "bg-[#5547F5] text-white shadow-sm"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                <Monitor className="h-4 w-4" />
                Windows
              </button>
              <button
                type="button"
                onClick={() => setGuideOS("macos")}
                className={`flex items-center gap-2 rounded-xl px-5 py-2.5 font-semibold transition-all ${
                  guideOS === "macos"
                    ? "bg-[#5547F5] text-white shadow-sm"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                <Apple className="h-4 w-4" />
                macOS
              </button>
              <button
                type="button"
                onClick={() => setGuideOS("linux")}
                className={`flex items-center gap-2 rounded-xl px-5 py-2.5 font-semibold transition-all ${
                  guideOS === "linux"
                    ? "bg-[#5547F5] text-white shadow-sm"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                <Terminal className="h-4 w-4" />
                Linux / WSL
              </button>
            </div>
          </div>

          {/* Windows Setup Walkthrough */}
          {guideOS === "windows" && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-[#201D38] bg-[#120F24] p-6 sm:p-8">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-[#201D38] pb-6 mb-6">
                  <div>
                    <h3 className="font-display text-xl font-bold text-white">
                      Windows 10 / 11 Installer
                    </h3>
                    <p className="text-xs text-[#8D87B8] mt-1">
                      Direct single executable setup · No zip file extraction required
                    </p>
                  </div>
                  <a
                    href={WINDOWS_EXE_URL}
                    download="Kivora-Setup.exe"
                    className="inline-flex items-center gap-2 rounded-xl bg-[#D9F65E] px-6 py-3 text-sm font-bold text-[#0C0A1D] shadow-md transition-all hover:bg-[#e4fc76] shrink-0"
                  >
                    <Download className="h-4 w-4" />
                    Download Installer (.exe)
                  </a>
                </div>

                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5547F5]/20 text-[#D9F65E] font-bold text-sm mb-3">
                      1
                    </div>
                    <h4 className="font-semibold text-sm text-white">Download the .exe</h4>
                    <p className="text-xs text-[#8D87B8] mt-1.5 leading-relaxed">
                      Click the download button above to get <span className="text-slate-300 font-mono">Kivora-Setup.exe</span> directly onto your computer.
                    </p>
                  </div>

                  <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5547F5]/20 text-[#D9F65E] font-bold text-sm mb-3">
                      2
                    </div>
                    <h4 className="font-semibold text-sm text-white">Run Setup Wizard</h4>
                    <p className="text-xs text-[#8D87B8] mt-1.5 leading-relaxed">
                      Double-click the installer. It installs Kivora into your local profile and automatically registers <span className="text-slate-300 font-mono">kivora</span> on your system PATH.
                    </p>
                  </div>

                  <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5547F5]/20 text-[#D9F65E] font-bold text-sm mb-3">
                      3
                    </div>
                    <h4 className="font-semibold text-sm text-white">Sign In & Study</h4>
                    <p className="text-xs text-[#8D87B8] mt-1.5 leading-relaxed">
                      Launch Kivora from your Start Menu or type <span className="text-slate-300 font-mono">kivora</span> in PowerShell/CMD. Sign in during setup to unlock 7 days of free starter AI models.
                    </p>
                  </div>
                </div>
              </div>

              {/* Terminal CLI Fallback Card for Windows */}
              <div className="rounded-2xl border border-[#2E275E] bg-[#120F24] p-6 text-left">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-4">
                  <div>
                    <h4 className="font-semibold text-sm text-white flex items-center gap-2">
                      <Terminal className="h-4 w-4 text-[#D9F65E]" />
                      Alternative: Terminal Install (Command Prompt / PowerShell)
                    </h4>
                    <p className="text-xs text-[#8D87B8] mt-1">
                      If the <span className="font-mono text-slate-300">.exe</span> installer is blocked or fails on your machine, paste this command into Command Prompt or PowerShell:
                    </p>
                  </div>
                </div>

                <div className="relative rounded-xl border border-[#201D38] bg-[#0A0817] p-3 font-mono text-xs text-[#D9F65E] flex items-center justify-between">
                  <div className="truncate pr-3">
                    <code>{WIN_CLI_INSTALL_CMD}</code>
                  </div>
                  <button
                    type="button"
                    onClick={() => copyCommand(WIN_CLI_INSTALL_CMD)}
                    className="shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-semibold text-xs text-white bg-[#5547F5] hover:bg-[#6355f6] transition-colors"
                  >
                    <Copy className="h-3.5 w-3.5" />
                    <span>{copiedCmd ? "Copied!" : "Copy"}</span>
                  </button>
                </div>

                <p className="mt-3 text-xs text-[#8D87B8] flex items-center gap-1.5">
                  <Sparkles className="h-3.5 w-3.5 text-[#D9F65E] shrink-0" />
                  <span>
                    <strong>Only needed for installation:</strong> This command automatically creates a <strong>Desktop icon</strong> and <strong>Start Menu shortcut</strong> so you can open Kivora with a double-click anytime without using the terminal again!
                  </span>
                </p>
              </div>
            </div>
          )}

          {/* macOS Setup Walkthrough */}
          {guideOS === "macos" && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-[#201D38] bg-[#120F24] p-6 sm:p-8">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-[#201D38] pb-6 mb-6">
                  <div>
                    <h3 className="font-display text-xl font-bold text-white flex items-center gap-2">
                      <Apple className="h-5 w-5 text-white" />
                      macOS CLI Installation & Setup
                    </h3>
                    <p className="text-xs text-[#8D87B8] mt-1">
                      Works on Apple Silicon (M1/M2/M3/M4) & Intel Macs · macOS 12+
                    </p>
                  </div>
                  <span className="rounded-full bg-emerald-500/10 border border-emerald-500/30 px-3 py-1 text-xs font-semibold text-emerald-400 shrink-0">
                    One-Line Install
                  </span>
                </div>

                <div className="mb-6">
                  <div className="text-xs font-semibold text-slate-300 mb-2">
                    Terminal Installation Command:
                  </div>
                  <div className="relative rounded-xl border border-[#2E275E] bg-[#0A0817] p-4 font-mono text-xs text-[#D9F65E] flex items-center justify-between">
                    <code className="truncate pr-4">{CLI_INSTALL_CMD}</code>
                    <button
                      type="button"
                      onClick={() => copyCommand(CLI_INSTALL_CMD)}
                      className="shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-white bg-[#5547F5] hover:bg-[#6355f6] transition-colors"
                    >
                      <Copy className="h-3.5 w-3.5" />
                      <span>{copiedCmd ? "Copied!" : "Copy"}</span>
                    </button>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5547F5]/20 text-[#D9F65E] font-bold text-sm mb-3">
                      1
                    </div>
                    <h4 className="font-semibold text-sm text-white">Run Installer</h4>
                    <p className="text-xs text-[#8D87B8] mt-1.5 leading-relaxed">
                      Open Terminal, paste the command above, and press Return. It installs Kivora into <span className="text-slate-300 font-mono">~/.local/bin</span> with Python 3.12 automatically.
                    </p>
                  </div>

                  <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5547F5]/20 text-[#D9F65E] font-bold text-sm mb-3">
                      2
                    </div>
                    <h4 className="font-semibold text-sm text-white">Launch App</h4>
                    <p className="text-xs text-[#8D87B8] mt-1.5 leading-relaxed">
                      In Terminal, type <span className="text-slate-300 font-mono">kivora</span> for the native desktop window, or <span className="text-slate-300 font-mono">kivora --web</span> to open in Safari/Chrome.
                    </p>
                  </div>

                  <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5547F5]/20 text-[#D9F65E] font-bold text-sm mb-3">
                      3
                    </div>
                    <h4 className="font-semibold text-sm text-white">Sign In & Configure</h4>
                    <p className="text-xs text-[#8D87B8] mt-1.5 leading-relaxed">
                      Complete the three-step setup wizard: choose your folders, sign in to unlock 7-day free starter AI models, or add your own API key.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Linux Setup Walkthrough */}
          {guideOS === "linux" && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-[#201D38] bg-[#120F24] p-6 sm:p-8">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-[#201D38] pb-6 mb-6">
                  <div>
                    <h3 className="font-display text-xl font-bold text-white flex items-center gap-2">
                      <Terminal className="h-5 w-5 text-white" />
                      Linux & WSL Installation & Setup
                    </h3>
                    <p className="text-xs text-[#8D87B8] mt-1">
                      Compatible with Ubuntu, Debian, Fedora, Arch, and Windows Subsystem for Linux (WSL)
                    </p>
                  </div>
                  <span className="rounded-full bg-emerald-500/10 border border-emerald-500/30 px-3 py-1 text-xs font-semibold text-emerald-400 shrink-0">
                    No Sudo Required
                  </span>
                </div>

                <div className="mb-6">
                  <div className="text-xs font-semibold text-slate-300 mb-2">
                    Terminal Installation Command:
                  </div>
                  <div className="relative rounded-xl border border-[#2E275E] bg-[#0A0817] p-4 font-mono text-xs text-[#D9F65E] flex items-center justify-between">
                    <code className="truncate pr-4">{CLI_INSTALL_CMD}</code>
                    <button
                      type="button"
                      onClick={() => copyCommand(CLI_INSTALL_CMD)}
                      className="shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-white bg-[#5547F5] hover:bg-[#6355f6] transition-colors"
                    >
                      <Copy className="h-3.5 w-3.5" />
                      <span>{copiedCmd ? "Copied!" : "Copy"}</span>
                    </button>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5547F5]/20 text-[#D9F65E] font-bold text-sm mb-3">
                      1
                    </div>
                    <h4 className="font-semibold text-sm text-white">Execute Command</h4>
                    <p className="text-xs text-[#8D87B8] mt-1.5 leading-relaxed">
                      Run the installer command in your shell. It installs into <span className="text-slate-300 font-mono">~/.local/bin</span> without modifying system directories.
                    </p>
                  </div>

                  <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5547F5]/20 text-[#D9F65E] font-bold text-sm mb-3">
                      2
                    </div>
                    <h4 className="font-semibold text-sm text-white">Run Kivora</h4>
                    <p className="text-xs text-[#8D87B8] mt-1.5 leading-relaxed">
                      Launch with <span className="text-slate-300 font-mono">kivora</span> or <span className="text-slate-300 font-mono">kivora --web</span>. First launch opens <span className="text-slate-300 font-mono">/setup</span> automatically.
                    </p>
                  </div>

                  <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5547F5]/20 text-[#D9F65E] font-bold text-sm mb-3">
                      3
                    </div>
                    <h4 className="font-semibold text-sm text-white">Sign In & Study</h4>
                    <p className="text-xs text-[#8D87B8] mt-1.5 leading-relaxed">
                      Sign in during the three-step setup wizard to unlock 7 days of free starter AI models, or add your own API key.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Unified CLI Commands Reference (Windows, macOS, Linux) */}
          <div className="mt-6 rounded-2xl border border-[#201D38] bg-[#120F24] p-6">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
              <div>
                <h4 className="font-display text-base font-bold text-white">
                  CLI Launch Commands (Windows · macOS · Linux)
                </h4>
                <p className="text-xs text-[#8D87B8]">
                  Identical commands across PowerShell, Command Prompt, macOS Terminal, and Linux shells
                </p>
              </div>
              <span className="text-[11px] font-mono text-[#D9F65E]">
                1. Sign In → 2. Profile → 3. AI Setup
              </span>
            </div>
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3 text-xs">
              <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-3">
                <code className="font-mono font-bold text-[#D9F65E]">kivora</code>
                <p className="mt-1 text-[#8D87B8]">Interactive launch (prompts for Desktop window or Browser; opens <span className="font-mono text-slate-300">/setup</span> on first run)</p>
              </div>
              <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-3">
                <code className="font-mono font-bold text-[#D9F65E]">kivora --web</code>
                <p className="mt-1 text-[#8D87B8]">Launch Kivora directly in your default web browser (<span className="font-mono text-slate-300">http://127.0.0.1:4317</span>)</p>
              </div>
              <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-3">
                <code className="font-mono font-bold text-[#D9F65E]">kivora --desktop</code>
                <p className="mt-1 text-[#8D87B8]">Launch directly in the native desktop window (falls back to browser if WebKit is absent)</p>
              </div>
              <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-3">
                <code className="font-mono font-bold text-[#D9F65E]">kivora setup</code>
                <p className="mt-1 text-[#8D87B8]">Re-open the three-step sign-in and AI setup wizard anytime</p>
              </div>
              <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-3">
                <code className="font-mono font-bold text-[#D9F65E]">kivora --headless</code>
                <p className="mt-1 text-[#8D87B8]">Run the local API server in the background without opening a window</p>
              </div>
              <div className="rounded-xl border border-[#201D38] bg-[#0A0817] p-3">
                <code className="font-mono font-bold text-[#D9F65E]">kivora --help</code>
                <p className="mt-1 text-[#8D87B8]">View all CLI flags (<span className="font-mono text-slate-300">--port</span>, <span className="font-mono text-slate-300">--data-dir</span>, <span className="font-mono text-slate-300">--completions</span>)</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Author Story */}
      <section id="about" className="border-t border-[#201D38]/60 py-20">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          <div className="rounded-3xl border border-[#2E275E] bg-[#120F24] p-8 sm:p-10">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#D9F65E]/10 border border-[#D9F65E]/30 px-3 py-1 text-xs font-semibold text-[#D9F65E]">
              From the Creator
            </span>

            <h3 className="mt-4 font-display text-2xl font-bold text-white">
              "Hi, I'm Ubaidi — this is my application-ish — mostly vibe coded 🙂"
            </h3>

            <p className="mt-4 text-sm leading-relaxed text-[#A5A0CE]">
              I built Kivora because generic chatbots hallucinate citations and
              demand $20/month subscriptions just to lock your notes in the cloud.
              Kivora is local-first, free, and built for real academic work with
              coursework grounding and rubric evaluation.
            </p>

            <div className="mt-6 flex items-center justify-between border-t border-[#201D38] pt-4">
              <span className="text-xs text-[#8D87B8] font-medium">
                — Ubaidi, Creator of Kivora
              </span>
              <a
                href="https://github.com/ubaidull123/Kivora"
                target="_blank"
                rel="noreferrer"
                className="text-xs font-semibold text-[#8B7FF8] hover:underline"
              >
                GitHub Repository &rarr;
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[#201D38] py-8 text-xs text-[#8D87B8]">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 sm:flex-row sm:px-6">
          <p>© 2026 Kivora. Free & Open Source under MIT License.</p>
          <div className="flex items-center gap-6">
            <a
              href="https://github.com/ubaidull123/Kivora"
              className="hover:text-white transition-colors"
            >
              GitHub
            </a>
            <a
              href="https://github.com/ubaidull123/Kivora/releases"
              className="hover:text-white transition-colors"
            >
              Releases
            </a>
            <a
              href="https://github.com/ubaidull123/Kivora/issues"
              className="hover:text-white transition-colors"
            >
              Issues
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default function App() {
  const isAuthRoute =
    window.location.pathname.startsWith("/auth") ||
    window.location.pathname.startsWith("/auth.html");
  const isAdminRoute = window.location.pathname.startsWith("/admin");

  // Clerk production keys are bound to ubaidullahsaeed.me and its subdomains,
  // so the sign-in page has to be served from there. Everyone (including
  // older desktop builds that still open the *.vercel.app URL) is bounced to
  // the canonical origin with the callback parameters intact.
  const needsCanonicalAuth =
    (isAuthRoute || isAdminRoute) &&
    window.location.hostname.endsWith(".vercel.app");

  useEffect(() => {
    if (!needsCanonicalAuth) return;
    window.location.replace(
      `${CANONICAL_AUTH_ORIGIN}${window.location.pathname}${window.location.search}${window.location.hash}`
    );
  }, [needsCanonicalAuth]);

  // Clerk can fall back to "/" after sign-in (for example when its configured
  // redirect URL is rejected). If a Kivora sign-in is still pending, go back
  // to /auth so the local app receives its hand-off instead of a dead end on
  // the marketing page. Any Clerk callback parameters are preserved.
  useEffect(() => {
    if (isAuthRoute || isAdminRoute) return;
    let stored = "";
    try {
      stored = window.sessionStorage.getItem(CALLBACK_STORAGE_KEY) || "";
    } catch {
      return;
    }
    const target = safeCallbackTarget(stored);
    if (!target) return;
    try {
      window.sessionStorage.removeItem(CALLBACK_STORAGE_KEY);
    } catch {
      // The URL below still carries the callback.
    }
    const params = new URLSearchParams(window.location.search);
    params.set("callback", target);
    window.location.replace(`/auth?${params.toString()}`);
  }, [isAuthRoute, isAdminRoute]);

  const content = needsCanonicalAuth ? (
    <div className="flex min-h-screen items-center justify-center bg-[#070512] text-sm text-[#8D87B8]">
      Redirecting to secure sign-in…
    </div>
  ) : isAdminRoute ? (
    <AdminReports />
  ) : isAuthRoute ? (
    <AuthPage />
  ) : (
    <LandingContent />
  );

  if (CLERK_PUBLISHABLE_KEY) {
    return (
      <ClerkProvider publishableKey={CLERK_PUBLISHABLE_KEY}>
        {content}
      </ClerkProvider>
    );
  }
  return content;
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);