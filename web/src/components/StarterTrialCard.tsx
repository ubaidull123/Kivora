import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { toast } from "sonner";
import { api, type AIConfig, type ConfigResponse } from "../lib/api";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";
import { Spinner } from "./ui/Spinner";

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
    const callback = encodeURIComponent(
      window.location.origin + window.location.pathname
    );
    window.location.href = `https://dist-eight-rho-84.vercel.app/auth?callback=${callback}`;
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
          disabled={activateMutation.isPending}
        >
          {activateMutation.isPending ? <Spinner /> : null}
          Verify Email & Sign In
        </Button>
      </div>
    </div>
  );
}
