import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, type AIConfig, type ConfigResponse } from "../lib/api";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";
import { Input } from "./ui/Input";
import { Spinner } from "./ui/Spinner";

declare global {
  interface Window {
    Clerk?: {
      load: () => Promise<void>;
      user?: {
        id: string;
        primaryEmailAddress?: { emailAddress: string } | null;
        emailAddresses?: Array<{ emailAddress: string }>;
      } | null;
      session?: {
        getToken: () => Promise<string | null>;
      } | null;
      openSignIn: (opts?: Record<string, unknown>) => void;
      signOut: () => Promise<void>;
    };
  }
}

const CLERK_PUBLISHABLE_KEY =
  (import.meta.env.VITE_CLERK_PUBLISHABLE_KEY as string | undefined) || "";

interface StarterTrialCardProps {
  ai?: AIConfig;
  onActivated?: (res: ConfigResponse) => void;
  onRevoked?: (res: ConfigResponse) => void;
}

export function StarterTrialCard({
  ai,
  onActivated,
  onRevoked,
}: StarterTrialCardProps) {
  const queryClient = useQueryClient();
  const [showSignIn, setShowSignIn] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const activateMutation = useMutation({
    mutationFn: (payload: {
      clerk_user_id: string;
      clerk_user_email: string;
      clerk_session_token?: string;
    }) => api.activateStarterTrial(payload),
    onSuccess: (res) => {
      setShowSignIn(false);
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      toast.success("7-Day Free Starter AI activated", {
        description: `Signed in as ${res.ai.clerk_user_email}. Free models enabled for 7 days.`,
      });
      onActivated?.(res);
    },
    onError: (err: Error) => {
      toast.error("Could not activate starter access", {
        description: err.message,
      });
    },
  });

  const revokeMutation = useMutation({
    mutationFn: async () => {
      if (window.Clerk?.user) {
        await window.Clerk.signOut().catch(() => undefined);
      }
      return api.revokeStarterTrial();
    },
    onSuccess: (res) => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      toast.message("Signed out");
      onRevoked?.(res);
    },
    onError: (err: Error) => {
      toast.error("Could not sign out", { description: err.message });
    },
  });

  // Load Clerk JS SDK dynamically when publishable key is configured
  useEffect(() => {
    if (!CLERK_PUBLISHABLE_KEY || window.Clerk) return;
    const script = document.createElement("script");
    script.src =
      "https://cdn.jsdelivr.net/npm/@clerk/clerk-js@5/dist/clerk.browser.js";
    script.async = true;
    script.crossOrigin = "anonymous";
    script.setAttribute("data-clerk-publishable-key", CLERK_PUBLISHABLE_KEY);
    script.onload = () => {
      void window.Clerk?.load().then(async () => {
        const u = window.Clerk?.user;
        const primaryEmail =
          u?.primaryEmailAddress?.emailAddress ||
          u?.emailAddresses?.[0]?.emailAddress;
        if (u && primaryEmail && !ai?.trial_active && !ai?.trial_expired) {
          const tok =
            (await window.Clerk?.session?.getToken().catch(() => null)) ||
            "clerk_session";
          activateMutation.mutate({
            clerk_user_id: u.id,
            clerk_user_email: primaryEmail,
            clerk_session_token: tok,
          });
        }
      });
    };
    document.head.appendChild(script);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Handle OAuth redirect callback (?clerk_uid=...&clerk_email=...)
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const uid = params.get("clerk_uid");
    const userEmail = params.get("clerk_email");
    const token = params.get("clerk_token") ?? "oauth_verified";
    if (uid && userEmail) {
      params.delete("clerk_uid");
      params.delete("clerk_email");
      params.delete("clerk_token");
      const cleanQuery = params.toString();
      const nextUrl =
        window.location.pathname + (cleanQuery ? `?${cleanQuery}` : "");
      window.history.replaceState({}, "", nextUrl);
      activateMutation.mutate({
        clerk_user_id: uid,
        clerk_user_email: userEmail,
        clerk_session_token: token,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function handleSignInClick() {
    if (window.Clerk) {
      window.Clerk.openSignIn({
        afterSignInUrl: window.location.href,
        afterSignUpUrl: window.location.href,
      });
      return;
    }
    setShowSignIn(true);
  }

  function handleSignInSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = email.trim().toLowerCase();
    if (!trimmed || !trimmed.includes("@")) {
      toast.error("Enter a valid email address.");
      return;
    }
    const slug = trimmed.replace(/[^a-z0-9]/g, "_").slice(0, 32);
    activateMutation.mutate({
      clerk_user_id: `user_${slug}`,
      clerk_user_email: trimmed,
      clerk_session_token: `sess_${Date.now()}`,
    });
  }

  if (ai?.trial_expired) {
    return (
      <div className="rounded-xl border border-warn/40 bg-warn-soft/60 p-3.5 text-xs">
        <div className="flex items-center justify-between gap-2">
          <span className="font-semibold text-warn">
            7-day free starter access ended
          </span>
          <Badge variant="warn">Expired</Badge>
        </div>
        <p className="mt-1 text-ink-2">
          Your 7-day free starter period has ended. Paste your personal API key
          below to continue using AI with no model limits.
        </p>
      </div>
    );
  }

  if (ai?.trial_active) {
    return (
      <div className="rounded-xl border border-[#5547f5]/50 bg-accent-soft/40 p-3.5 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-ink-1">Starter AI Active</span>
            <Badge variant="success" dot>
              {ai.trial_days_remaining ?? 7}d left · Free models only
            </Badge>
          </div>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => revokeMutation.mutate()}
            disabled={revokeMutation.isPending}
          >
            Sign out
          </Button>
        </div>
        <p className="mt-1 text-ink-2">
          Signed in as{" "}
          <span className="font-medium text-ink-1">{ai.clerk_user_email}</span>.
          Preset <code className="font-mono">:free</code> models are enabled for
          7 days. Add your personal API key below anytime to unlock paid models.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-border bg-surface-2/60 p-3.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <span className="font-semibold text-ink-1">
              7-Day Free Starter AI
            </span>
            <Badge variant="accent">Free Models Only</Badge>
          </div>
          <p className="mt-1 text-ink-3">
            Sign in to chat using preset free models for 7 days before adding
            your own API key.
          </p>
        </div>
        {!showSignIn ? (
          <Button size="sm" variant="secondary" onClick={handleSignInClick}>
            Sign in
          </Button>
        ) : null}
      </div>

      {showSignIn ? (
        <form
          onSubmit={handleSignInSubmit}
          className="mt-3 space-y-2.5 border-t border-border pt-3"
        >
          <div className="grid gap-2 sm:grid-cols-2">
            <Input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Email address"
              aria-label="Email address"
              required
              className="text-xs"
            />
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Password"
              aria-label="Password"
              required
              className="text-xs"
            />
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] text-ink-3">
              Unlocks free starter models for 7 days.
            </span>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => setShowSignIn(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                size="sm"
                disabled={activateMutation.isPending}
              >
                {activateMutation.isPending ? <Spinner /> : null}
                Continue
              </Button>
            </div>
          </div>
        </form>
      ) : null}
    </div>
  );
}
