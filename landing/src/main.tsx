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
} from "lucide-react";
import "./index.css";

const CLERK_PUBLISHABLE_KEY =
  import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.trim() || "";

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
            className="rounded-full border border-[#2E275E] bg-[#15122B] px-4 py-1.5 text-xs font-semibold text-white transition-colors hover:border-[#8B7FF8]"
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
              Download
            </a>
            <a href="#about" className="transition-colors hover:text-white">
              About
            </a>
          </nav>

          <div className="flex items-center gap-3">
            <ClerkNav />
            <a
              href="https://github.com/ubaidull123/Kivora/releases/latest"
              className="inline-flex items-center gap-2 rounded-xl bg-[#D9F65E] px-4 py-2 text-xs font-bold text-[#0C0A1D] shadow-md shadow-[#D9F65E]/15 transition-all hover:bg-[#e4fc76]"
            >
              <Download className="h-3.5 w-3.5" />
              Download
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

          {/* Clean Primary CTA Buttons */}
          <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
            <a
              href="https://github.com/ubaidull123/Kivora/releases/latest"
              className="inline-flex items-center gap-2.5 rounded-2xl bg-[#5547F5] px-7 py-3.5 text-sm font-bold text-white shadow-lg shadow-[#5547F5]/25 transition-all transform hover:-translate-y-0.5 hover:bg-[#6355f6]"
            >
              <Monitor className="h-4 w-4" />
              Download for Windows
            </a>

            <a
              href="#download"
              className="inline-flex items-center gap-2 rounded-2xl border border-[#2E275E] bg-[#120F24] px-6 py-3.5 text-sm font-semibold text-slate-200 transition-all hover:border-[#5547F5] hover:text-white"
            >
              macOS & Linux Setup
              <ChevronRight className="h-4 w-4 text-[#8D87B8]" />
            </a>
          </div>

          <div className="mt-6 flex items-center justify-center gap-6 text-xs text-[#8D87B8]">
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

      {/* Download & Installation */}
      <section id="download" className="border-t border-[#201D38]/60 py-20">
        <div className="mx-auto max-w-4xl px-4 sm:px-6">
          <div className="mx-auto mb-12 max-w-2xl text-center">
            <h2 className="font-display text-3xl font-bold text-white sm:text-4xl">
              Get Kivora
            </h2>
            <p className="mt-2 text-sm text-[#8D87B8]">
              Choose your operating system to get started.
            </p>
          </div>

          <div className="mb-8 flex justify-center">
            <div className="inline-flex rounded-2xl border border-[#201D38] bg-[#120F24] p-1 text-sm font-medium">
              <button
                type="button"
                onClick={() => setGuideOS("windows")}
                className={`rounded-xl px-5 py-2 font-semibold transition-all ${
                  guideOS === "windows"
                    ? "bg-[#5547F5] text-white"
                    : "text-[#8D87B8] hover:text-white"
                }`}
              >
                Windows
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
                Linux
              </button>
            </div>
          </div>

          {guideOS === "windows" && (
            <div className="rounded-2xl border border-[#201D38] bg-[#120F24] p-8 text-center">
              <h3 className="font-display text-xl font-bold text-white">
                Windows 10 / 11
              </h3>
              <p className="mt-2 text-sm text-[#8D87B8] max-w-md mx-auto">
                Download the official installer to get started.
              </p>
              <div className="mt-6">
                <a
                  href="https://github.com/ubaidull123/Kivora/releases/latest"
                  className="inline-flex items-center gap-2 rounded-xl bg-[#D9F65E] px-6 py-3 text-sm font-bold text-[#0C0A1D] shadow-md transition-all hover:bg-[#e4fc76]"
                >
                  <Download className="h-4 w-4" />
                  Download for Windows
                </a>
              </div>
            </div>
          )}

          {guideOS === "macos" && (
            <div className="rounded-2xl border border-[#201D38] bg-[#120F24] p-8">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-display text-base font-bold text-white">
                  1-Line macOS CLI Installer
                </h3>
                <span className="rounded-full bg-[#5547F5]/20 border border-[#5547F5]/40 px-2.5 py-0.5 text-[10px] font-semibold text-[#8B7FF8]">
                  Native CLI (Apple Silicon & Intel)
                </span>
              </div>
              <p className="text-xs text-[#8D87B8] mb-4">
                Run this single command in Terminal to install Kivora and add the command to your system PATH:
              </p>
              <div className="relative rounded-xl border border-[#201D38] bg-[#0A0817] p-3.5 font-mono text-xs text-[#D9F65E] flex items-center justify-between">
                <code>curl -fsSL https://dist-eight-rho-84.vercel.app/install.sh | bash</code>
                <button
                  type="button"
                  onClick={() => copyCommand("curl -fsSL https://dist-eight-rho-84.vercel.app/install.sh | bash")}
                  className="ml-3 inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-slate-200 bg-[#201D38] hover:bg-[#2E275E] hover:text-white transition-colors"
                >
                  <Copy className="h-3.5 w-3.5" />
                  <span>{copiedCmd ? "Copied!" : "Copy"}</span>
                </button>
              </div>
            </div>
          )}

          {guideOS === "linux" && (
            <div className="rounded-2xl border border-[#201D38] bg-[#120F24] p-8">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-display text-base font-bold text-white">
                  1-Line Linux & WSL CLI Installer
                </h3>
                <span className="rounded-full bg-[#5547F5]/20 border border-[#5547F5]/40 px-2.5 py-0.5 text-[10px] font-semibold text-[#8B7FF8]">
                  x86_64 & ARM64
                </span>
              </div>
              <p className="text-xs text-[#8D87B8] mb-4">
                Run this single command in your terminal to install Kivora with automatic environment setup:
              </p>
              <div className="relative rounded-xl border border-[#201D38] bg-[#0A0817] p-3.5 font-mono text-xs text-[#D9F65E] flex items-center justify-between">
                <code>curl -fsSL https://dist-eight-rho-84.vercel.app/install.sh | bash</code>
                <button
                  type="button"
                  onClick={() => copyCommand("curl -fsSL https://dist-eight-rho-84.vercel.app/install.sh | bash")}
                  className="ml-3 inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-slate-200 bg-[#201D38] hover:bg-[#2E275E] hover:text-white transition-colors"
                >
                  <Copy className="h-3.5 w-3.5" />
                  <span>{copiedCmd ? "Copied!" : "Copy"}</span>
                </button>
              </div>
            </div>
          )}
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