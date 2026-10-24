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
      { to: "/assistant", label: "Agent", icon: Sparkles },
      { to: "/activity", label: "Activity", icon: Activity },
    ],
  },
];

function BrandMark() {
  return (
    <span className="relative flex h-8 w-8 items-center justify-center rounded-[10px] bg-ink-1">
      <span className="font-display text-[17px] font-semibold leading-none text-paper">
        K
      </span>
      <span
        aria-hidden
        className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-accent"
      />
    </span>
  );
}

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
    <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4" aria-label="Main navigation">
      {groups.map((group) => (
        <div key={group.label}>
          <p className="label-caps px-2 pb-1.5">{group.label}</p>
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
                      "relative flex h-8 items-center gap-2.5 rounded-lg px-2.5 text-[13px] font-medium transition-colors duration-150",
                      isActive
                        ? "bg-surface-2 text-ink-1"
                        : "text-ink-2 hover:bg-surface-2/60 hover:text-ink-1",
                    )
                  }
                >
                  {({ isActive }) => (
                    <>
                      {isActive ? (
                        <span
                          aria-hidden
                          className="absolute -left-3 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-accent"
                        />
                      ) : null}
                      <Icon
                        className={cn(
                          "h-4 w-4 shrink-0",
                          isActive ? "text-accent" : "text-ink-3",
                        )}
                      />
                      {item.label}
                    </>
                  )}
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
      <div className="flex h-16 items-center justify-between px-4">
        <Link
          to="/"
          onClick={() => setDrawerOpen(false)}
          className="flex items-center gap-2.5 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <BrandMark />
          <span className="leading-none">
            <span className="font-display block text-[17px] font-semibold text-ink-1">
              Kivora
            </span>
            <span className="label-caps mt-1 block text-[8px] tracking-[0.22em]">
              study workspace
            </span>
          </span>
        </Link>
        <button
          type="button"
          onClick={() => setDrawerOpen(false)}
          aria-label="Close navigation"
          className="rounded-lg p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 md:hidden"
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
            "relative flex h-8 items-center gap-2.5 rounded-lg px-2.5 text-[13px] font-medium transition-colors duration-150",
            location.pathname === "/settings"
              ? "bg-surface-2 text-ink-1"
              : "text-ink-2 hover:bg-surface-2/60 hover:text-ink-1",
          )}
        >
          {location.pathname === "/settings" ? (
            <span
              aria-hidden
              className="absolute -left-3 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-accent"
            />
          ) : null}
          <Settings
            className={cn(
              "h-4 w-4",
              location.pathname === "/settings" ? "text-accent" : "text-ink-3",
            )}
          />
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
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-surface-1 focus:px-3 focus:py-2 focus:text-sm focus:text-ink-1 focus:shadow-[var(--k-shadow)]"
      >
        Skip to content
      </a>

      <aside className="fixed inset-y-0 left-0 z-20 hidden w-[232px] flex-col border-r border-border bg-paper md:flex">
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
          <aside className="relative flex h-full w-72 max-w-[85vw] flex-col border-r border-border bg-paper shadow-xl">
            {sidebar}
          </aside>
        </div>
      ) : null}

      <div className="md:pl-[232px]">
        <header className="sticky top-0 z-10 flex h-14 items-center justify-between gap-4 bg-paper/90 px-4 backdrop-blur md:px-8">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open navigation"
              className="rounded-lg p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 md:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
          </div>

          <form
            onSubmit={submitSearch}
            className="relative hidden w-full max-w-sm md:block"
            role="search"
          >
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-3" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search notes, assignments, courses"
              aria-label="Search"
              className="h-9 w-full rounded-lg bg-surface-2 pl-9 pr-3 text-[12.5px] text-ink-1 transition-colors placeholder:text-ink-3 focus:outline-none focus:ring-2 focus:ring-accent/20"
            />
          </form>

          <div className="flex items-center gap-1.5">
            <Link
              to="/search"
              aria-label="Search"
              className="rounded-lg p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 md:hidden"
            >
              <Search className="h-4 w-4" />
            </Link>
            <Link
              to="/assistant"
              className="hidden h-8 items-center gap-1.5 rounded-lg bg-surface-2 px-2.5 text-[12px] font-medium text-ink-2 transition-colors hover:text-ink-1 sm:flex"
            >
              <Sparkles className="h-3.5 w-3.5 text-accent" />
              Agent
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
          className="mx-auto w-full max-w-[1080px] px-4 py-7 md:px-8 md:py-10"
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
