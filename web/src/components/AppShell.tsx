import { useQuery } from "@tanstack/react-query";
import {
  BookOpen,
  CalendarClock,
  CalendarDays,
  CircleAlert,
  FileText,
  HardDrive,
  History,
  Home,
  ListChecks,
  Search,
  Settings,
  ShieldCheck,
  StickyNote,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { cn } from "../lib/utils";
import { Badge } from "./ui/Badge";

const navigation = [
  { to: "/", label: "Home", icon: Home },
  { to: "/courses", label: "Courses", icon: BookOpen },
  { to: "/assignments", label: "Assignments", icon: ListChecks },
  { to: "/notes", label: "Notes", icon: StickyNote },
  { to: "/upcoming", label: "Upcoming", icon: CalendarClock },
  { to: "/calendar", label: "Calendar", icon: CalendarDays },
  { to: "/search", label: "Search", icon: Search },
  { to: "/artifacts", label: "Artifacts", icon: FileText },
  { to: "/activity", label: "Activity", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

function HealthBadge() {
  const { data, isError, isPending } = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 15_000,
    retry: 1,
  });

  if (isPending) {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-ink-3">
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-ink-3" />
        Checking local service
      </span>
    );
  }

  if (isError || data?.status === "degraded") {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-warn">
        <CircleAlert className="h-3.5 w-3.5" />
        {isError ? "Backend offline" : "Degraded"}
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-success">
      <span className="h-1.5 w-1.5 rounded-full bg-success" />
      Local · healthy
    </span>
  );
}

export function AppShell() {
  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 15_000,
    retry: 1,
  });
  const navigate = useNavigate();
  const [search, setSearch] = useState("");

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = search.trim();
    if (query) {
      navigate(`/search?q=${encodeURIComponent(query)}`);
      setSearch("");
    }
  }

  return (
    <div className="min-h-screen bg-paper text-ink-1">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-60 flex-col border-r border-border bg-surface-1 md:flex">
        <div className="flex h-16 items-center gap-2.5 border-b border-border px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-sm font-bold text-paper">
            K
          </div>
          <div className="min-w-0">
            <div className="text-sm font-semibold tracking-tight">Kivora</div>
            <div className="truncate text-[11px] text-ink-3">
              Local student workspace
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4">
          {navigation.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-accent-soft text-accent"
                      : "text-ink-2 hover:bg-surface-2 hover:text-ink-1",
                  )
                }
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <div className="space-y-2 border-t border-border p-4">
          <Badge variant="accent">Phase 5</Badge>
          <HealthBadge />
          <div className="flex items-center gap-1.5 text-[11px] text-ink-3">
            <ShieldCheck className="h-3 w-3" />
            Local only · no cloud
          </div>
          <div className="flex items-center gap-1.5 text-[11px] text-ink-3">
            <HardDrive className="h-3 w-3" />
            {health ? `v${health.version}` : "Connecting…"}
          </div>
        </div>
      </aside>

      <div className="md:pl-60">
        <header className="sticky top-0 z-10 flex h-16 items-center justify-between gap-4 border-b border-border bg-paper/90 px-4 backdrop-blur md:px-8">
          <div className="flex items-center gap-3 md:hidden">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-sm font-bold text-paper">
              K
            </div>
            <span className="text-sm font-semibold">Kivora</span>
          </div>
          <form
            onSubmit={submitSearch}
            className="relative hidden max-w-md flex-1 md:block"
          >
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search notes, assignments, courses"
              aria-label="Search"
              className="h-9 w-full rounded-lg border border-border bg-surface-1 pl-9 pr-3 text-sm text-ink-1 transition-colors placeholder:text-ink-3 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            />
          </form>
          <div className="flex items-center gap-2">
            <Link
              to="/search"
              aria-label="Search"
              className="rounded-lg p-2 text-ink-3 hover:bg-surface-2 hover:text-ink-1 md:hidden"
            >
              <Search className="h-4 w-4" />
            </Link>
            <HealthBadge />
          </div>
        </header>

        <nav className="flex gap-1 overflow-x-auto border-b border-border bg-surface-1 px-3 py-2 md:hidden">
          {navigation.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-medium",
                    isActive
                      ? "bg-accent-soft text-accent"
                      : "text-ink-2 hover:bg-surface-2",
                  )
                }
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <main className="mx-auto max-w-6xl px-4 py-8 md:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
