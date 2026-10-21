import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  BookOpen,
  CalendarClock,
  CalendarDays,
  CircleAlert,
  FileText,
  Home,
  ListChecks,
  Menu,
  Search,
  Settings,
  Sparkles,
  StickyNote,
  X,
} from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { cn } from "../lib/utils";
import { ThemeToggle } from "./ThemeToggle";

const groups = [
  {
    label: "Workspace",
    items: [
      { to: "/", label: "Home", icon: Home },
      { to: "/courses", label: "Courses", icon: BookOpen },
      { to: "/assignments", label: "Assignments", icon: ListChecks },
      { to: "/notes", label: "Notes", icon: StickyNote },
    ],
  },
  {
    label: "Plan",
    items: [
      { to: "/upcoming", label: "Upcoming", icon: CalendarClock },
      { to: "/calendar", label: "Calendar", icon: CalendarDays },
    ],
  },
  {
    label: "Library",
    items: [
      { to: "/artifacts", label: "Files", icon: FileText },
      { to: "/assistant", label: "Assistant", icon: Sparkles },
      { to: "/activity", label: "Activity", icon: Activity },
    ],
  },
];

function HealthStatus({ compact = false }: { compact?: boolean }) {
  const { data, isError, isPending } = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 15_000,
    retry: 1,
  });
  const status = isPending
    ? "checking"
    : isError || data?.status === "degraded"
      ? "offline"
      : "ok";
  if (compact) {
    return (
      <span
        role="status"
        title={status === "ok" ? "Local service healthy" : "Local service degraded"}
        aria-label={status === "ok" ? "Local service healthy" : "Local service degraded"}
        className={cn(
          "inline-block h-2 w-2 rounded-full",
          status === "ok"
            ? "bg-success"
            : status === "checking"
              ? "animate-pulse bg-ink-3"
              : "bg-warn",
        )}
      />
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 text-[11px] text-ink-3">
      {status === "ok" ? (
        <span className="h-1.5 w-1.5 rounded-full bg-success" />
      ) : status === "checking" ? (
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-ink-3" />
      ) : (
        <CircleAlert className="h-3 w-3 text-warn" />
      )}
      {status === "ok" ? "Local · healthy" : status === "checking" ? "Checking" : "Degraded"}
    </span>
  );
}

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4" aria-label="Main navigation">
      {groups.map((group) => (
        <div key={group.label}>
          <p className="px-2 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-3">
            {group.label}
          </p>
          <div className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    cn(
                      "flex h-8 items-center gap-2.5 rounded-md px-2.5 text-[13px] font-medium transition-colors",
                      isActive
                        ? "bg-accent-soft text-accent"
                        : "text-ink-2 hover:bg-surface-2 hover:text-ink-1",
                    )
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  {item.label}
                </NavLink>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );
}

export function AppShell() {
  const navigate = useNavigate();
  const location = useLocation();
  const [search, setSearch] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    if (!drawerOpen) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const handler = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDrawerOpen(false);
    };
    window.addEventListener("keydown", handler);
    return () => {
      document.body.style.overflow = previous;
      window.removeEventListener("keydown", handler);
    };
  }, [drawerOpen]);

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = search.trim();
    if (query) {
      navigate(`/search?q=${encodeURIComponent(query)}`);
      setSearch("");
      setDrawerOpen(false);
    }
  }

  const sidebar = (
    <>
      <div className="flex h-14 items-center justify-between border-b border-border px-4">
        <Link
          to="/"
          onClick={() => setDrawerOpen(false)}
          className="flex items-center gap-2.5 rounded-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-ink-1 text-[12px] font-bold text-paper">
            K
          </span>
          <span className="text-sm font-semibold tracking-tight text-ink-1">
            Kivora
          </span>
        </Link>
        <button
          type="button"
          onClick={() => setDrawerOpen(false)}
          aria-label="Close navigation"
          className="rounded-md p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 md:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
      <Navigation onNavigate={() => setDrawerOpen(false)} />
      <div className="space-y-1.5 border-t border-border px-3 py-3">
        <Link
          to="/settings"
          onClick={() => setDrawerOpen(false)}
          className={cn(
            "flex h-8 items-center gap-2.5 rounded-md px-2 text-[13px] font-medium",
            location.pathname === "/settings"
              ? "bg-accent-soft text-accent"
              : "text-ink-2 hover:bg-surface-2 hover:text-ink-1",
          )}
        >
          <Settings className="h-4 w-4" />
          Settings
        </Link>
        <div className="flex items-center justify-between px-2 pt-1">
          <HealthStatus />
          <div className="flex items-center gap-0.5">
            <ThemeToggle />
          </div>
        </div>
      </div>
    </>
  );

  return (
    <div className="min-h-screen bg-paper text-ink-1">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface-1 focus:px-3 focus:py-2 focus:text-sm focus:text-ink-1"
      >
        Skip to content
      </a>

      <aside className="fixed inset-y-0 left-0 z-20 hidden w-[228px] flex-col border-r border-border bg-surface-1 md:flex">
        {sidebar}
      </aside>

      {drawerOpen ? (
        <div className="fixed inset-0 z-40 md:hidden">
          <button
            type="button"
            aria-label="Close navigation"
            className="absolute inset-0 bg-ink-1/30 backdrop-blur-[2px]"
            onClick={() => setDrawerOpen(false)}
          />
          <aside className="relative flex h-full w-72 max-w-[85vw] flex-col border-r border-border bg-surface-1 shadow-xl">
            {sidebar}
          </aside>
        </div>
      ) : null}

      <div className="md:pl-[228px]">
        <header className="sticky top-0 z-10 flex h-14 items-center justify-between gap-4 border-b border-border bg-paper/90 px-4 backdrop-blur md:px-7">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open navigation"
              className="rounded-md p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 md:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="hidden whitespace-nowrap text-[12px] font-medium text-ink-3 lg:inline">
              Local workspace
            </span>
          </div>

          <form
            onSubmit={submitSearch}
            className="relative hidden w-full max-w-sm md:block"
            role="search"
          >
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-3" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search notes, assignments, courses"
              aria-label="Search"
              className="h-8 w-full rounded-lg border border-border bg-surface-1 pl-8 pr-3 text-[12px] text-ink-1 transition-colors placeholder:text-ink-3 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
            />
          </form>

          <div className="flex items-center gap-1.5">
            <Link
              to="/search"
              aria-label="Search"
              className="rounded-md p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 md:hidden"
            >
              <Search className="h-4 w-4" />
            </Link>
            <Link
              to="/assistant"
              className="hidden h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-2.5 text-[12px] font-medium text-ink-2 hover:bg-surface-2 sm:flex"
            >
              <Sparkles className="h-3.5 w-3.5 text-accent" />
              Assistant
            </Link>
            <ThemeToggle className="md:hidden" />
            <div className="hidden sm:block">
              <HealthStatus compact />
            </div>
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-[1120px] px-4 py-6 md:px-7 md:py-8"
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
