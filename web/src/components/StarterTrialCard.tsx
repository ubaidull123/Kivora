import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, type AIConfig, type ConfigResponse } from "../lib/api";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";
import { Spinner } from "./ui/Spinner";

const AUTH_POLL_MS = 2000;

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
  // Desktop sign-in runs in the system browser; this page waits for it.
  const [waitingForBrowser, setWaitingForBrowser] = useState(false);
  const [manualAuthUrl, setManualAuthUrl] = useState<string | null>(null);

  const signInMutation = useMutation({
    mutationFn: () => api.startSignIn(),
    onSuccess: (res) => {
      if (res.mode === "in_app") {
        window.location.href = res.url;
        return;
      }
      setWaitingForBrowser(true);
      setManualAuthUrl(res.browser_opened ? null : res.url);
    },
    onError: (err: Error) => {
      toast.error("Could not start sign-in", { description: err.message });
    },
  });

  useEffect(() => {
    if (!waitingForBrowser) return;
    let cancelled = false;
    const check = async () => {
      try {
        const latest = await queryClient.fetchQuery({
          queryKey: ["config"],
          queryFn: api.config,
          staleTime: 0,
        });
        if (cancelled || !latest.ai.trial_active) return;
        setWaitingForBrowser(false);
        toast.success("7-Day Free Starter AI activated", {
          description: `Signed in as ${latest.ai.clerk_user_email}. Free models enabled for 7 days.`,
        });
        onActivated?.(latest);
      } catch {
        // Keep waiting; the browser may still be open.
      }
    };
    void check();
    const timer = window.setInterval(() => void check(), AUTH_POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [waitingForBrowser, queryClient, onActivated]);

  const activateMutation = useMutation({
    mutationFn: (payload: {
      clerk_user_id: string;
      clerk_user_email: string;
      clerk_session_token?: string;
    }) => api.activateStarterTrial(payload),
    onSuccess: (res) => {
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
    mutationFn: async () => api.revokeStarterTrial(),
    onSuccess: (res) => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      toast.message("Signed out from starter AI");
      onRevoked?.(res);
    },
    onError: (err: Error) => {
      toast.error("Could not sign out", { description: err.message });
    },
  });

  // Handle redirect callback (?clerk_uid=...&clerk_email=...&clerk_token=...)
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const uid = params.get("clerk_uid")?.trim();
    const userEmail = params.get("clerk_email")?.trim();
    const token = params.get("clerk_token")?.trim() ?? "";

    if (uid && userEmail && uid.startsWith("user_") && userEmail.includes("@")) {
      params.delete("clerk_uid");
      params.delete("clerk_email");
      params.delete("clerk_token");
      const cleanQuery = params.toString();
      const nextUrl =
        window.location.pathname + (cleanQuery ? `?${cleanQuery}` : "");
      window.history.replaceState({}, "", nextUrl);
      if (!token) {
        toast.error("Sign-in expired", {
          description: "Please verify your email again.",
        });
        return;
      }
      activateMutation.mutate({
        clerk_user_id: uid,
        clerk_user_email: userEmail,
        clerk_session_token: token,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function handleSignInClick() {
    signInMutation.mutate();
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
            {revokeMutation.isPending ? <Spinner /> : null}
            Sign out
          </Button>
        </div>
        <p className="mt-1 text-ink-2">
          Signed in as{" "}
          <strong className="text-ink-1">
            {ai.clerk_user_email || "verified student"}
          </strong>
          . You have free access to preset models through our hosted proxy for 7
          days.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-border bg-surface-2 p-3.5 text-xs">
      <div className="flex items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="font-semibold text-ink-1">
              7-Day Free Starter AI
            </span>
            <Badge variant="accent">Free Models Only</Badge>
          </div>
          <p className="mt-1 text-ink-3">
            Verify your email to chat using free starter models for 7 days before
            adding your own API key.
          </p>
        </div>
        <Button
          size="sm"
          variant="secondary"
          onClick={handleSignInClick}
          disabled={activateMutation.isPending || signInMutation.isPending}
        >
          {activateMutation.isPending || signInMutation.isPending ? (
            <Spinner />
          ) : null}
          {waitingForBrowser ? "Waiting for browser…" : "Verify Email & Sign In"}
        </Button>
      </div>
      {waitingForBrowser ? (
        <div className="mt-3 space-y-2 rounded-lg border border-[#5547f5]/30 bg-[#5547f5]/5 p-3">
          <p className="leading-relaxed text-ink-2">
            Finish signing in in the browser window that just opened. This page
            continues automatically.
          </p>
          {manualAuthUrl ? (
            <div className="space-y-1.5">
              <p className="font-medium text-ink-2">
                No browser opened. Copy this link into one:
              </p>
              <code className="block break-all rounded-md bg-surface-1 px-2 py-1.5 text-[10px] text-ink-3">
                {manualAuthUrl}
              </code>
            </div>
          ) : null}
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => signInMutation.mutate()}
              disabled={signInMutation.isPending}
            >
              Open sign-in again
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setWaitingForBrowser(false)}
            >
              Cancel
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
