import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  BookOpen,
  CalendarClock,
  CalendarDays,
  CircleAlert,
  FileText,
  Presentation,
  Table2,
  Code2,
  Home,
  LifeBuoy,
  ListChecks,
  Menu,
  MessagesSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings,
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
    label: "Workspaces",
    items: [
      { to: "/workspaces/slides", label: "Slides", icon: Presentation },
      { to: "/workspaces/documents", label: "Documents", icon: FileText },
      { to: "/workspaces/data", label: "Data", icon: Table2 },
      { to: "/workspaces/code", label: "Code", icon: Code2 },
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
      { to: "/assistant", label: "Chat", icon: MessagesSquare },
      { to: "/activity", label: "Activity", icon: Activity },
    ],
  },
];

const SIDEBAR_KEY = "kivora:sidebar-collapsed";

function BrandMark() {
  return (
    <span
      aria-hidden="true"
      className="relative flex h-8 w-8 items-center justify-center rounded-[10px] bg-[#5547f5]"
    >
      <span className="font-display text-[17px] font-semibold leading-none text-white">
        K
      </span>
      <span
        aria-hidden
        className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-lime"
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

function Navigation({
  onNavigate,
  collapsed = false,
}: {
  onNavigate?: () => void;
  collapsed?: boolean;
}) {
  return (
    <nav
      className={cn(
        "flex-1 space-y-5 overflow-y-auto py-4",
        collapsed ? "px-2" : "px-3",
      )}
      aria-label="Main navigation"
    >
      {groups.map((group) => (
        <div key={group.label}>
          {collapsed ? (
            <div aria-hidden className="mx-auto mb-2 h-px w-6 bg-border" />
          ) : (
            <p className="label-caps px-2 pb-1.5">{group.label}</p>
          )}
          <div className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  onClick={onNavigate}
                  title={collapsed ? item.label : undefined}
                  aria-label={collapsed ? item.label : undefined}
                  className={({ isActive }) =>
                    cn(
        "relative flex h-9 items-center rounded-xl text-[13px] font-medium transition-colors duration-150",
                      collapsed ? "justify-center px-0" : "gap-2.5 px-2.5",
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
                          className={cn(
                            "absolute top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-accent",
                            collapsed ? "-left-2" : "-left-3",
                          )}
                        />
                      ) : null}
                      <Icon
                        className={cn(
                          "h-4 w-4 shrink-0",
                          isActive ? "text-accent" : "text-ink-3",
                        )}
                      />
                      {collapsed ? null : item.label}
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

function SidebarContents({
  collapsed,
  onNavigate,
  onToggle,
}: {
  collapsed: boolean;
  onNavigate?: () => void;
  onToggle?: () => void;
}) {
  return (
    <>
      <div
        className={cn(
          "flex h-16 items-center",
          collapsed ? "justify-center px-2" : "justify-between px-4",
        )}
      >
        <Link
          to="/"
          onClick={onNavigate}
          className="flex items-center gap-2.5 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <BrandMark />
          {collapsed ? (
            <span className="sr-only">Kivora study workspace</span>
          ) : (
            <span className="leading-none">
              <span className="font-display block text-[17px] font-semibold text-ink-1">
                Kivora
              </span>
              <span className="label-caps mt-1 block text-[8px] tracking-[0.22em]">
                study workspace
              </span>
            </span>
          )}
        </Link>
        <button
          type="button"
          onClick={onNavigate}
          aria-label="Close navigation"
          title="Close navigation"
          className="rounded-lg p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 md:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
      <Navigation onNavigate={onNavigate} collapsed={collapsed} />
      <div
        className={cn(
          "space-y-1.5 border-t border-border py-3",
          collapsed ? "px-2" : "px-3",
        )}
      >
        <NavLink
          to="/help"
          onClick={onNavigate}
          title={collapsed ? "Help & support" : undefined}
          aria-label={collapsed ? "Help & support" : undefined}
          className={({ isActive }) =>
            cn(
              "relative flex h-9 items-center rounded-xl text-[13px] font-medium transition-colors duration-150",
              collapsed ? "justify-center px-0" : "gap-2.5 px-2.5",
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
                  className={cn(
                    "absolute top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-accent",
                    collapsed ? "-left-2" : "-left-3",
                  )}
                />
              ) : null}
              <LifeBuoy
                className={cn(
                  "h-4 w-4 shrink-0",
                  isActive ? "text-accent" : "text-ink-3",
                )}
              />
              {collapsed ? null : "Help & support"}
            </>
          )}
        </NavLink>
        <NavLink
          to="/settings"
          onClick={onNavigate}
          title={collapsed ? "Settings" : undefined}
          aria-label={collapsed ? "Settings" : undefined}
          className={({ isActive }) =>
            cn(
              "relative flex h-9 items-center rounded-xl text-[13px] font-medium transition-colors duration-150",
              collapsed ? "justify-center px-0" : "gap-2.5 px-2.5",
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
                  className={cn(
                    "absolute top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-accent",
                    collapsed ? "-left-2" : "-left-3",
                  )}
                />
              ) : null}
              <Settings
                className={cn(
                  "h-4 w-4 shrink-0",
                  isActive ? "text-accent" : "text-ink-3",
                )}
              />
              {collapsed ? null : "Settings"}
            </>
          )}
        </NavLink>
        <div
          className={cn(
            "flex items-center gap-1 pt-1",
            collapsed ? "flex-col" : "justify-between px-2",
          )}
        >
          {collapsed ? <HealthStatus compact /> : <HealthStatus />}
          <ThemeToggle withLabel={!collapsed} className={collapsed ? "w-8" : ""} />
          {onToggle ? (
            <button
              type="button"
              onClick={onToggle}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              aria-expanded={!collapsed}
              aria-controls="app-sidebar"
              title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-ink-3 transition-colors hover:bg-surface-2 hover:text-ink-1 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              {collapsed ? (
                <PanelLeftOpen className="h-4 w-4" />
              ) : (
                <PanelLeftClose className="h-4 w-4" />
              )}
            </button>
          ) : null}
        </div>
      </div>
    </>
  );
}

export function AppShell() {
  const navigate = useNavigate();
  const location = useLocation();
  const isChatPage = location.pathname === "/assistant";
  const isSetupPage = location.pathname === "/setup";
  const configQuery = useQuery({ queryKey: ["config"], queryFn: api.config });
  const [search, setSearch] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem(SIDEBAR_KEY) === "1";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    const cfg = configQuery.data;
    if (
      !isSetupPage &&
      location.pathname === "/" &&
      cfg &&
      cfg.onboarding_completed === false &&
      !cfg.profile_name?.trim()
    ) {
      navigate("/setup", { replace: true });
    }
  }, [configQuery.data, isSetupPage, location.pathname, navigate]);

  useEffect(() => {
    try {
      localStorage.setItem(SIDEBAR_KEY, collapsed ? "1" : "0");
    } catch {
      // A blocked storage area only costs the preference, not the UI.
    }
  }, [collapsed]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setDrawerOpen(false);
        navigate("/search");
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [navigate]);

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

  if (isSetupPage) {
    return (
      <div className="min-h-screen bg-paper text-ink-1">
        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-[1200px] px-4 py-5 md:px-8 md:py-6"
        >
          <Outlet />
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-paper text-ink-1">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-surface-1 focus:px-3 focus:py-2 focus:text-sm focus:text-ink-1 focus:shadow-[var(--k-shadow)]"
      >
        Skip to content
      </a>

      <aside
        id="app-sidebar"
        className={cn(
          "app-sidebar fixed inset-y-0 left-0 z-20 hidden flex-col border-r border-border bg-paper transition-[width] duration-200 md:flex",
          collapsed ? "w-[68px]" : "w-[232px]",
        )}
      >
        <SidebarContents
          collapsed={collapsed}
          onToggle={() => setCollapsed((value) => !value)}
        />
      </aside>

      {drawerOpen ? (
        <div className="fixed inset-0 z-40 md:hidden">
          <button
            type="button"
            aria-label="Close navigation"
            className="absolute inset-0 bg-ink-1/30 backdrop-blur-[2px]"
            onClick={() => setDrawerOpen(false)}
          />
          <aside className="app-sidebar relative flex h-full w-72 max-w-[85vw] flex-col border-r border-border bg-paper shadow-xl">
            <SidebarContents
              collapsed={false}
              onNavigate={() => setDrawerOpen(false)}
            />
          </aside>
        </div>
      ) : null}

      <div
        className={cn(
          "transition-[padding] duration-200",
          collapsed ? "md:pl-[68px]" : "md:pl-[232px]",
        )}
      >
        <header className="sticky top-0 z-10 flex h-13 items-center justify-between gap-4 bg-paper/90 px-4 backdrop-blur md:px-8">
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
              className="h-9 w-full rounded-lg border border-border bg-surface-2 pl-9 pr-14 text-[12.5px] text-ink-1 transition-colors placeholder:text-ink-3 focus:outline-none focus:ring-2 focus:ring-accent/20"
            />
            <kbd className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 rounded border border-border bg-surface-1 px-1.5 py-0.5 text-[10px] font-medium text-ink-3">
              ⌘K
            </kbd>
          </form>

          <div className="flex items-center gap-1.5">
            <Link
              to="/search"
              aria-label="Search"
              title="Search (⌘K)"
              className="rounded-lg p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 md:hidden"
            >
              <Search className="h-4 w-4" />
            </Link>
            <Link
              to="/assistant"
              className="hidden h-8 items-center gap-1.5 rounded-lg bg-surface-2 px-2.5 text-[12px] font-medium text-ink-2 transition-colors hover:text-ink-1 sm:flex"
            >
              <MessagesSquare className="h-3.5 w-3.5 text-accent" />
              Chat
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
          className={cn(
            "mx-auto w-full",
            isChatPage
              ? "h-[calc(100dvh-3.5rem)] max-w-none overflow-hidden px-3 py-3 md:px-5 md:py-4"
              : "max-w-[1200px] px-4 py-5 md:px-8 md:py-6",
          )}
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
