import { useQuery } from "@tanstack/react-query";
import { CalendarDays, Plus } from "lucide-react";
import { Link } from "react-router-dom";
import { AssignmentList } from "../components/AssignmentRow";
import { EmptyState } from "../components/EmptyState";
import { Button } from "../components/ui/Button";
import { Card, CardContent } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { api } from "../lib/api";
import { dayLabel } from "../lib/time";

export default function Upcoming() {
  const upcoming = useQuery({
    queryKey: ["upcoming", 8],
    queryFn: () => api.upcoming(8),
  });

  const days = upcoming.data?.days ?? [];
  const total = days.reduce((sum, day) => sum + day.items.length, 0);
  const timezone = upcoming.data?.timezone ?? "UTC";

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-accent">Upcoming</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-ink-1">
            Today and the next seven days.
          </h1>
          <p className="mt-2 text-sm text-ink-2">
            {total
              ? `${total} deadline${total === 1 ? "" : "s"} in this window.`
              : "Nothing due in this window."}{" "}
            Times are shown in {timezone}.
          </p>
        </div>
        <Link to="/assignments">
          <Button>
            <Plus className="h-4 w-4" />
            Add assignment
          </Button>
        </Link>
      </section>

      {upcoming.isPending ? (
        <div className="flex items-center gap-2 py-8 text-sm text-ink-3">
          <Spinner /> Loading upcoming deadlines…
        </div>
      ) : upcoming.isError ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {upcoming.error.message}
        </p>
      ) : total === 0 ? (
        <EmptyState
          icon={<CalendarDays className="h-5 w-5" />}
          title="Nothing due this week"
          description="The next seven days are clear. You can add an assignment or take a break."
          action={
            <Link to="/assignments">
              <Button>
                <Plus className="h-4 w-4" />
                Add an assignment
              </Button>
            </Link>
          }
        />
      ) : (
        <div className="space-y-4">
          {days.map((day) => (
            <Card key={day.date}>
              <CardContent className="pt-4">
                <div className="flex items-center justify-between gap-3 border-b border-border pb-2">
                  <div>
                    <p className="text-sm font-semibold text-ink-1">
                      {dayLabel(day.date, timezone)}
                    </p>
                    <p className="text-xs text-ink-3">{day.date}</p>
                  </div>
                  <span className="text-xs text-ink-3">
                    {day.items.length
                      ? `${day.items.length} due`
                      : "Nothing due"}
                  </span>
                </div>
                {day.items.length ? (
                  <AssignmentList
                    assignments={day.items}
                    timezone={timezone}
                    className="pt-1"
                  />
                ) : (
                  <p className="py-2 text-sm text-ink-3">Nothing due.</p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
