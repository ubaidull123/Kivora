import { useQuery } from "@tanstack/react-query";
import {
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
import { CalendarDays, ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { AssignmentList } from "../components/AssignmentRow";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { api } from "../lib/api";
import { calendarMonthLabel, monthIso, todayIso } from "../lib/time";
import { cn } from "../lib/utils";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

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

function CalendarView({ timezone }: { timezone: string }) {
  const [month, setMonth] = useState(() => monthIso(timezone));
  const [selected, setSelected] = useState(() => todayIso(timezone));

  const calendar = useQuery({
    queryKey: ["calendar", month],
    queryFn: () => api.calendar(month),
  });

  const monthStart = parseISO(`${month}-01`);
  const gridStart = startOfWeek(monthStart, { weekStartsOn: 1 });
  const gridEnd = endOfWeek(endOfMonth(monthStart), { weekStartsOn: 1 });
  const gridDays = eachDayOfInterval({ start: gridStart, end: gridEnd });
  const today = todayIso(timezone);
  const entries = new Map(
    (calendar.data?.days ?? []).map((day) => [day.date, day]),
  );
  const selectedEntry = entries.get(selected);
  const selectedDate = parseISO(selected);

  function goToMonth(next: Date) {
    setMonth(format(next, "yyyy-MM"));
    setSelected(format(startOfMonth(next), "yyyy-MM-dd"));
  }

  function goToday() {
    setMonth(monthIso(timezone));
    setSelected(todayIso(timezone));
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-accent">Calendar</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-ink-1">
            {calendarMonthLabel(month)}
          </h1>
          <p className="mt-2 text-sm text-ink-2">
            Days with deadlines show a count. Times are shown in {timezone}.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => goToMonth(subMonths(monthStart, 1))}
            aria-label="Previous month"
          >
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <Button variant="secondary" size="sm" onClick={goToday}>
            Today
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => goToMonth(addMonths(monthStart, 1))}
            aria-label="Next month"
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
      </section>

      {calendar.isError ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {calendar.error.message}
        </p>
      ) : null}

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
                const entry = entries.get(iso);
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
    </div>
  );
}
