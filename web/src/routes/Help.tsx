import {
  ArrowRight,
  BookOpen,
  Bot,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Layers3,
  ListChecks,
  MessageSquarePlus,
  MessagesSquare,
  StickyNote,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { PageHeader } from "../components/PageHeader";
import { SupportReportDialog } from "../components/SupportReportDialog";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "../components/ui/Card";
import type { SupportReportKind } from "../lib/supportReport";

const tour = [
  {
    title: "Your study home",
    detail:
      "See what is due soon and jump back into your courses and study work.",
    to: "/",
    label: "Open Home",
    icon: Layers3,
  },
  {
    title: "Bring course context",
    detail:
      "Add textbooks, lecture slides, and course details so the Agent can answer from your materials.",
    to: "/courses",
    label: "Open Courses",
    icon: BookOpen,
  },
  {
    title: "Ask the Agent",
    detail:
      "Chat with your course context, attach files, create study materials, or start a quiz and flashcards.",
    to: "/assistant",
    label: "Open Chat",
    icon: MessagesSquare,
  },
  {
    title: "Keep assignments moving",
    detail:
      "Track due dates, instructor briefs, checklists, and work in progress.",
    to: "/assignments",
    label: "Open Assignments",
    icon: ListChecks,
  },
  {
    title: "Save connected notes",
    detail:
      "Group your notes by course, lecture, and assignment so they stay easy to find.",
    to: "/notes",
    label: "Open Notes",
    icon: StickyNote,
  },
];

export default function Help() {
  const [tourIndex, setTourIndex] = useState<number | null>(null);
  const [reportModalKind, setReportModalKind] =
    useState<SupportReportKind | null>(null);
  const current = tourIndex === null ? null : tour[tourIndex];
  const TourIcon = current?.icon;

  return (
    <div className="space-y-7">
      <PageHeader
        title="Help & support"
        actions={
          <Button onClick={() => setReportModalKind("issue")}>
            <MessageSquarePlus className="h-4 w-4" />
            Report issue or suggestion
          </Button>
        }
      />

      {tourIndex !== null && current && TourIcon ? (
        <Card aria-live="polite" className="overflow-hidden">
          <div
            className="h-1 bg-accent"
            style={{ width: `${((tourIndex + 1) / tour.length) * 100}%` }}
          />
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-accent-soft text-accent">
                <TourIcon className="h-5 w-5" />
              </span>
              <div>
                <p className="label-caps">
                  Quick tour · {tourIndex + 1} of {tour.length}
                </p>
                <CardTitle className="mt-1 text-lg">{current.title}</CardTitle>
                <p className="mt-1 max-w-2xl text-sm leading-6 text-ink-2">
                  {current.detail}
                </p>
              </div>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setTourIndex(null)}
            >
              End tour
            </Button>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-3">
            <Link
              to={current.to}
              className="inline-flex items-center gap-1.5 text-sm font-medium text-accent hover:underline"
            >
              {current.label}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={tourIndex === 0}
                onClick={() =>
                  setTourIndex((value) =>
                    value === null ? null : Math.max(0, value - 1),
                  )
                }
              >
                <ChevronLeft className="h-4 w-4" /> Back
              </Button>
              {tourIndex === tour.length - 1 ? (
                <Button size="sm" onClick={() => setTourIndex(null)}>
                  Finish tour
                </Button>
              ) : (
                <Button
                  size="sm"
                  onClick={() =>
                    setTourIndex((value) => (value === null ? null : value + 1))
                  }
                >
                  Next <ChevronRight className="h-4 w-4" />
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      ) : (
        <Card className="overflow-hidden">
          <CardContent className="flex flex-col items-start justify-between gap-5 py-6 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-accent-soft text-accent">
                <CircleHelp className="h-5 w-5" />
              </span>
              <div>
                <h2 className="text-base font-semibold text-ink-1">
                  Find your way around Kivora
                </h2>
                <p className="mt-1 max-w-xl text-sm leading-6 text-ink-2">
                  Take a short tour of courses, chat, assignments, and notes.
                </p>
              </div>
            </div>
            <Button onClick={() => setTourIndex(0)}>
              Start quick tour <ArrowRight className="h-4 w-4" />
            </Button>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2 text-accent">
              <MessageSquarePlus className="h-4 w-4" />
              <CardTitle>Report an issue or suggestion</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <p className="text-sm leading-6 text-ink-2">
              Found a bug, hit an unexpected error, or have an idea that would
              make Kivora better? Send a report or feature suggestion directly
              from here.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button size="sm" onClick={() => setReportModalKind("issue")}>
                Report an issue
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => setReportModalKind("suggestion")}
              >
                Send a suggestion
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2 text-accent">
              <Bot className="h-4 w-4" />
              <CardTitle>Agent setup</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <p className="text-sm leading-6 text-ink-2">
              Check your AI provider, model, and connection settings if the
              Agent is unavailable.
            </p>
            <Link
              to="/settings"
              className="mt-4 inline-flex h-8 items-center gap-1.5 rounded-xl bg-surface-2 px-3 text-xs font-medium text-ink-1 hover:bg-border"
            >
              Open settings <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </CardContent>
        </Card>
      </div>

      {reportModalKind !== null ? (
        <SupportReportDialog
          page="/help"
          errorType={
            reportModalKind === "suggestion" ? "Suggestion" : "UserReport"
          }
          initialKind={reportModalKind}
          onClose={() => setReportModalKind(null)}
        />
      ) : null}
    </div>
  );
}
