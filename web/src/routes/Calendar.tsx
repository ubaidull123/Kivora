import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  addDays,
  addMonths,
  eachDayOfInterval,
  endOfMonth,
  endOfWeek,
  format,
  isSameMonth,
  parseISO,
  startOfMonth,
  startOfWeek,
  subMonths,
} from "date-fns";
import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  GripVertical,
  Plus,
} from "lucide-react";
import { useState, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { AssignmentList } from "../components/AssignmentRow";
import { PageHeader } from "../components/PageHeader";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { api, type AssignmentSummary } from "../lib/api";
import {
  calendarMonthLabel,
  formatTime,
  localDateIso,
  monthIso,
  todayIso,
  toLocalInput,
  toUtcIso,
} from "../lib/time";
import { cn } from "../lib/utils";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

type View = "month" | "week";

export default function CalendarPage() {
  const config = useQuery({ queryKey: ["config"], queryFn: api.config });

  if (config.isPending) {
    return (
      <div className="flex items-center gap-2 py-10 text-sm text-ink-3">
        <Spinner /> Loading calendar…
      </div>
    );
  }

  if (config.isError) {
    return (
      <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
        {config.error.message}
      </p>
    );
  }

  return <CalendarView timezone={config.data.timezone} />;
}

function weekLabel(start: Date): string {
  const end = addDays(start, 6);
  if (start.getFullYear() !== end.getFullYear()) {
    return `${format(start, "MMM d, yyyy")} – ${format(end, "MMM d, yyyy")}`;
  }
  if (start.getMonth() !== end.getMonth()) {
    return `${format(start, "MMM d")} – ${format(end, "MMM d, yyyy")}`;
  }
  return `${format(start, "MMM d")} – ${format(end, "d, yyyy")}`;
}

function CalendarView({ timezone }: { timezone: string }) {
  const queryClient = useQueryClient();
  const [view, setView] = useState<View>("month");
  const [month, setMonth] = useState(() => monthIso(timezone));
  const [selected, setSelected] = useState(() => todayIso(timezone));
  const selectedDate = parseISO(selected);
  const weekStart = startOfWeek(selectedDate, { weekStartsOn: 1 });
  const weekStartIso = format(weekStart, "yyyy-MM-dd");
  const weekDays = eachDayOfInterval({
    start: weekStart,
    end: addDays(weekStart, 6),
  });

  const calendar = useQuery({
    queryKey: ["calendar", month],
    queryFn: () => api.calendar(month),
    enabled: view === "month",
  });
  const week = useQuery({
    queryKey: ["calendar-range", weekStartIso],
    queryFn: () => api.calendarRange(weekStartIso, 7),
    enabled: view === "week",
  });

  const reschedule = useMutation({
    mutationFn: ({
      assignmentId,
      dueAt,
    }: {
      assignmentId: string;
      dueAt: string;
    }) =>
      api.updateAssignment(assignmentId, {
        due_at: dueAt,
        timezone,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["calendar"] });
      void queryClient.invalidateQueries({ queryKey: ["calendar-range"] });
      void queryClient.invalidateQueries({ queryKey: ["assignments"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["upcoming"] });
      toast.success("Deadline moved");
    },
    onError: (error: Error) =>
      toast.error("Could not move the deadline", {
        description: error.message,
      }),
  });

  const monthStart = parseISO(`${month}-01`);
  const gridStart = startOfWeek(monthStart, { weekStartsOn: 1 });
  const gridEnd = endOfWeek(endOfMonth(monthStart), { weekStartsOn: 1 });
  const gridDays = eachDayOfInterval({ start: gridStart, end: gridEnd });
  const today = todayIso(timezone);
  const monthEntries = new Map(
    (calendar.data?.days ?? []).map((day) => [day.date, day]),
  );
  const weekEntries = new Map(
    (week.data?.days ?? []).map((day) => [day.date, day]),
  );
  const selectedEntry = monthEntries.get(selected);

  function goToMonth(next: Date) {
    setMonth(format(next, "yyyy-MM"));
    setSelected(format(startOfMonth(next), "yyyy-MM-dd"));
  }

  function goToWeek(next: Date) {
    setSelected(format(next, "yyyy-MM-dd"));
    setMonth(format(next, "yyyy-MM"));
  }

  function goToday() {
    setMonth(monthIso(timezone));
    setSelected(todayIso(timezone));
  }

  function goPrevious() {
    if (view === "week") {
      goToWeek(addDays(weekStart, -7));
    } else {
      goToMonth(subMonths(monthStart, 1));
    }
  }

  function goNext() {
    if (view === "week") {
      goToWeek(addDays(weekStart, 7));
    } else {
      goToMonth(addMonths(monthStart, 1));
    }
  }

  function moveToDate(assignment: AssignmentSummary, targetDate: string) {
    const local = toLocalInput(assignment.due_at, timezone);
    const time = local.slice(11);
    reschedule.mutate({
      assignmentId: assignment.id,
      dueAt: toUtcIso(`${targetDate}T${time}`, timezone),
    });
  }

  function moveByDay(assignment: AssignmentSummary, delta: number) {
    const target = format(
      addDays(parseISO(localDateIso(assignment.due_at, timezone)), delta),
      "yyyy-MM-dd",
    );
    moveToDate(assignment, target);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>, targetDate: string) {
    event.preventDefault();
    const assignmentId = event.dataTransfer.getData("text/plain");
    if (!assignmentId) return;
    const assignment = weekDays
      .flatMap((day) => weekEntries.get(format(day, "yyyy-MM-dd"))?.items ?? [])
      .find((item) => item.id === assignmentId);
    if (assignment) moveToDate(assignment, targetDate);
  }

  const title =
    view === "month" ? calendarMonthLabel(month) : weekLabel(weekStart);
  const movingId = reschedule.isPending
    ? reschedule.variables?.assignmentId
    : undefined;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Calendar"
        title={title}
        description={
          view === "month"
            ? `Days with deadlines show a count. Times are shown in ${timezone}.`
            : `Drag a deadline to another day, or use the arrow controls on each card. Times are shown in ${timezone}.`
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={goPrevious}
              aria-label={`Previous ${view === "week" ? "week" : "month"}`}
            >
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <Button variant="secondary" size="sm" onClick={goToday}>
              Today
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={goNext}
              aria-label={`Next ${view === "week" ? "week" : "month"}`}
            >
              <ChevronRight className="h-4 w-4" />
            </Button>
            <Link to="/assignments">
              <Button size="sm">
                <Plus className="h-4 w-4" />
                Add assignment
              </Button>
            </Link>
          </div>
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          className="inline-flex rounded-lg bg-surface-2 p-1"
          role="group"
          aria-label="Calendar view"
        >
          {(["month", "week"] as const).map((option) => (
            <button
              key={option}
              type="button"
              aria-pressed={view === option}
              onClick={() => setView(option)}
              className={cn(
                "h-8 rounded-md px-3 text-xs font-medium transition-colors",
                view === option
                  ? "bg-surface-1 text-ink-1 shadow-sm"
                  : "text-ink-3 hover:text-ink-1",
              )}
            >
              {option === "month" ? "Month" : "Week"}
            </button>
          ))}
        </div>
        {view === "week" ? (
          <p className="text-xs text-ink-3">
            {week.isFetching ? "Refreshing week…" : "Monday to Sunday"}
          </p>
        ) : null}
      </div>

      {view === "month" ? (
        <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
          <Card>
            <CardContent className="pt-4">
              <div className="grid grid-cols-7 gap-1 border-b border-border pb-2">
                {WEEKDAYS.map((day) => (
                  <div
                    key={day}
                    className="py-1 text-center text-xs font-medium text-ink-3"
                  >
                    {day}
                  </div>
                ))}
              </div>
              <div className="mt-1 grid grid-cols-7 gap-1">
                {gridDays.map((day) => {
                  const iso = format(day, "yyyy-MM-dd");
                  const entry = monthEntries.get(iso);
                  const count = entry?.count ?? 0;
                  const inMonth = isSameMonth(day, monthStart);
                  const isToday = iso === today;
                  const isSelected = iso === selected;

                  return (
                    <button
                      key={iso}
                      type="button"
                      onClick={() => setSelected(iso)}
                      aria-label={`${iso}${count ? `, ${count} due` : ""}`}
                      className={cn(
                        "flex min-h-16 flex-col items-start rounded-lg border p-1.5 text-left transition-colors",
                        inMonth
                          ? "border-transparent hover:bg-surface-2"
                          : "border-transparent text-ink-3/50",
                        isSelected
                          ? "border-accent bg-accent-soft"
                          : "bg-transparent",
                        isToday && !isSelected ? "border-accent/40" : "",
                      )}
                    >
                      <span
                        className={cn(
                          "text-xs font-medium",
                          isToday ? "text-accent" : "text-ink-2",
                        )}
                      >
                        {format(day, "d")}
                      </span>
                      {count > 0 ? (
                        <span className="mt-auto inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-semibold text-paper">
                          {count}
                        </span>
                      ) : null}
                    </button>
                  );
                })}
              </div>
              {calendar.isPending ? (
                <div className="mt-3 flex items-center gap-2 text-xs text-ink-3">
                  <Spinner /> Loading deadlines…
                </div>
              ) : null}
              {calendar.isError ? (
                <p className="mt-3 rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
                  {calendar.error.message}
                </p>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>{format(selectedDate, "EEEE, MMMM d")}</CardTitle>
              <p className="text-sm text-ink-3">
                {selectedEntry?.count
                  ? `${selectedEntry.count} deadline${selectedEntry.count === 1 ? "" : "s"}`
                  : "Nothing due."}
              </p>
            </CardHeader>
            <CardContent>
              {selectedEntry?.items.length ? (
                <AssignmentList
                  assignments={selectedEntry.items}
                  timezone={timezone}
                />
              ) : (
                <div className="py-6 text-center">
                  <CalendarDays className="mx-auto h-5 w-5 text-ink-3" />
                  <p className="mt-2 text-sm text-ink-3">
                    Your calendar is clear for this day.
                  </p>
                  <Link
                    to="/assignments"
                    className="mt-2 inline-block text-sm font-medium text-accent hover:underline"
                  >
                    Add an assignment
                  </Link>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      ) : (
        <Card>
          <CardContent className="pt-4">
            {week.isPending ? (
              <div className="flex items-center gap-2 py-8 text-sm text-ink-3">
                <Spinner /> Loading the week…
              </div>
            ) : week.isError ? (
              <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
                {week.error.message}
              </p>
            ) : (
              <div className="grid gap-2 lg:grid-cols-7">
                {weekDays.map((day) => {
                  const iso = format(day, "yyyy-MM-dd");
                  const entry = weekEntries.get(iso);
                  const isToday = iso === today;
                  return (
                    <div
                      key={iso}
                      data-date={iso}
                      onDragOver={(event) => event.preventDefault()}
                      onDrop={(event) => handleDrop(event, iso)}
                      className={cn(
                        "min-h-24 rounded-lg border p-2 lg:min-h-40",
                        isToday
                          ? "border-accent/50 bg-accent-soft/20"
                          : "border-border bg-surface-1",
                      )}
                    >
                      <div className="flex items-baseline justify-between gap-1">
                        <span className="text-[10px] font-semibold uppercase tracking-wide text-ink-3">
                          {format(day, "EEE")}
                        </span>
                        <span
                          className={cn(
                            "flex h-6 min-w-6 items-center justify-center rounded-full text-xs font-semibold",
                            isToday
                              ? "bg-accent text-paper"
                              : "text-ink-2",
                          )}
                        >
                          {format(day, "d")}
                        </span>
                      </div>
                      <div className="mt-2 space-y-1">
                        {entry?.items.length ? (
                          entry.items.map((assignment) => (
                            <WeekAssignment
                              key={assignment.id}
                              assignment={assignment}
                              timezone={timezone}
                              moving={movingId === assignment.id}
                              onMove={(delta) => moveByDay(assignment, delta)}
                            />
                          ))
                        ) : (
                          <p className="py-2 text-[11px] text-ink-3">
                            No deadlines
                          </p>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function WeekAssignment({
  assignment,
  timezone,
  moving,
  onMove,
}: {
  assignment: AssignmentSummary;
  timezone: string;
  moving: boolean;
  onMove: (delta: -1 | 1) => void;
}) {
  function handleDragStart(event: DragEvent<HTMLSpanElement>) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", assignment.id);
  }

  return (
    <div className="group flex items-start gap-1 rounded-md border border-border bg-surface-1 p-1.5">
      <span
        draggable
        onDragStart={handleDragStart}
        aria-hidden="true"
        title="Drag to another day"
        className="mt-0.5 cursor-grab text-ink-3 active:cursor-grabbing"
      >
        <GripVertical className="h-3 w-3" />
      </span>
      <span
        className="mt-1 h-6 w-1 shrink-0 rounded-full"
        style={{ backgroundColor: assignment.course_color }}
      />
      <div className="min-w-0 flex-1">
        <Link
          to={`/assignments/${assignment.id}`}
          className="line-clamp-2 text-[11px] font-medium leading-4 text-ink-1 hover:text-accent"
        >
          {assignment.title}
        </Link>
        <div className="mt-0.5 flex items-end justify-between gap-1">
          <span className="text-[10px] text-ink-3">
            {formatTime(assignment.due_at, timezone)}
          </span>
          <div className="flex shrink-0 gap-0.5 opacity-100 sm:opacity-0 sm:group-focus-within:opacity-100 sm:group-hover:opacity-100">
            <button
              type="button"
              aria-label={`Move ${assignment.title} one day earlier`}
              onClick={() => onMove(-1)}
              disabled={moving}
              className="rounded p-0.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 disabled:opacity-30"
            >
              <ChevronLeft className="h-3 w-3" />
            </button>
            <button
              type="button"
              aria-label={`Move ${assignment.title} one day later`}
              onClick={() => onMove(1)}
              disabled={moving}
              className="rounded p-0.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 disabled:opacity-30"
            >
              <ChevronRight className="h-3 w-3" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
