import { useEffect, useMemo, useState } from "react";
import {
  ClerkLoaded,
  ClerkLoading,
  SignIn,
  SignUp,
  useClerk,
  useSession,
  useUser,
} from "@clerk/clerk-react";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ExternalLink,
  Loader2,
  Mail,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  MODE_STORAGE_KEY,
  authHashMode,
  resolveAuthMode,
  type AuthMode,
} from "./authMode";

const LOOPBACK_HOSTS = new Set(["127.0.0.1", "localhost", "[::1]", "::1"]);
export const CALLBACK_STORAGE_KEY = "kivora.auth.callback";

function readStoredMode(): string | null {
  try {
    return window.sessionStorage.getItem(MODE_STORAGE_KEY);
  } catch {
    return null;
  }
}

function rememberMode(mode: AuthMode) {
  try {
    window.sessionStorage.setItem(MODE_STORAGE_KEY, mode);
  } catch {
    // A blocked storage area only costs the choice on reload.
  }
}

function currentAuthMode(): AuthMode {
  return resolveAuthMode({
    hash: window.location.hash,
    requested: new URLSearchParams(window.location.search).get("mode"),
    stored: readStoredMode(),
  });
}

/** Only redirect back to the local Kivora app (or this site) with a token. */
export function safeCallbackTarget(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return "";
  let target: URL;
  try {
    target = new URL(trimmed, window.location.origin);
  } catch {
    return "";
  }
  if (target.protocol !== "http:" && target.protocol !== "https:") return "";
  const isLoopback = LOOPBACK_HOSTS.has(target.hostname.toLowerCase());
  const isSameOrigin = target.origin === window.location.origin;
  return isLoopback || isSameOrigin ? target.toString() : "";
}

/**
 * The local app hands us its return address in `?callback=`. Clerk rewrites the
 * URL during sign-in, so keep a copy outside the URL as well.
 */
function resolveCallback(): string {
  const fromUrl = safeCallbackTarget(
    new URLSearchParams(window.location.search).get("callback") || "",
  );
  if (fromUrl) {
    try {
      window.sessionStorage.setItem(CALLBACK_STORAGE_KEY, fromUrl);
    } catch {
      // A blocked storage area only costs resilience, not the flow.
    }
    return fromUrl;
  }
  try {
    return safeCallbackTarget(
      window.sessionStorage.getItem(CALLBACK_STORAGE_KEY) || "",
    );
  } catch {
    return "";
  }
}

export function AuthPage() {
  const { isLoaded, isSignedIn, user } = useUser();
  const { session } = useSession();
  const { signOut } = useClerk();

  // New accounts are the common case on a first install, so the wizard asks
  // for sign-up with `?mode=signup`; everyone else lands on sign-in.
  const [authMode, setAuthMode] = useState<AuthMode>(currentAuthMode);

  // Keep the choice for this tab so a reload lands on the same form.
  useEffect(() => {
    rememberMode(authMode);
  }, [authMode]);

  const [callbackParam] = useState<string>(resolveCallback);
  const [redirectUrl, setRedirectUrl] = useState<string | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);

  // Clerk's script comes from the production frontend API host. If a network
  // can't resolve it the prebuilt component renders nothing, so surface a
  // hint instead of leaving the panel blank.
  const [authSlow, setAuthSlow] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => setAuthSlow(true), 8000);
    return () => window.clearTimeout(timer);
  }, []);

  // Listen to hash changes for tabs. Clerk's own routes (#/verify-email-address
  // and friends) are ignored: switching components there would throw away the
  // sign-up attempt that is waiting for its code.
  useEffect(() => {
    const handleHash = () => {
      const next = authHashMode(window.location.hash);
      if (next) setAuthMode(next);
    };
    window.addEventListener("hashchange", handleHash);
    return () => window.removeEventListener("hashchange", handleHash);
  }, []);

  // Keep Clerk on this page after a successful sign-in instead of letting it
  // fall back to the marketing site (which would drop the callback).
  const selfUrl = useMemo(() => {
    const url = new URL("/auth", window.location.origin);
    if (callbackParam) url.searchParams.set("callback", callbackParam);
    url.searchParams.set("mode", authMode);
    return url.toString();
  }, [callbackParam, authMode]);

  // When signed in, verify email status and construct redirect URL back to Kivora
  useEffect(() => {
    if (!isLoaded || !isSignedIn || !user) return;

    const emailObj = user.primaryEmailAddress;
    // OAuth providers can hand back an already-verified address, whose Clerk
    // status can be "transferable" rather than "verified".
    const isVerified =
      user.hasVerifiedEmailAddress ||
      emailObj?.verification?.status === "verified";

    if (!emailObj || !isVerified) {
      // Do not redirect unverified users
      return;
    }
    if (!callbackParam) {
      window.location.replace("/");
      return;
    }

    let active = true;

    void (async () => {
      try {
        const token = await session?.getToken();
        if (!active) return;
        if (!token) {
          setAuthError(
            "Could not create a sign-in token. Reload this page and try again.",
          );
          return;
        }

        const next = new URL(callbackParam, window.location.origin);
        next.searchParams.set("clerk_uid", user.id);
        next.searchParams.set("clerk_email", emailObj.emailAddress);
        next.searchParams.set("clerk_token", token);
        const target = next.toString();

        if (!active) return;
        setRedirectUrl(target);
        try {
          window.sessionStorage.removeItem(CALLBACK_STORAGE_KEY);
        } catch {
          // Storage may be blocked; the URL still carries the callback.
        }
        window.location.replace(target);
      } catch (err) {
        console.error("Auth redirect preparation error:", err);
        if (active) {
          setAuthError("Could not prepare the redirect. Reload and try again.");
        }
      }
    })();

    return () => {
      active = false;
    };
  }, [isLoaded, isSignedIn, user, session, callbackParam]);

  const clerkAppearance = {
    elements: {
      card: "bg-[#120F24] border border-[#2E275E] text-white shadow-2xl rounded-2xl",
      headerTitle: "text-white text-lg font-semibold",
      headerSubtitle: "text-[#8D87B8] text-xs",
      formButtonPrimary:
        "bg-[#5547F5] hover:bg-[#6859F6] text-white text-xs font-semibold py-2.5 rounded-xl shadow-lg shadow-[#5547F5]/25 transition-all",
      formFieldInput:
        "bg-[#0A0817] border border-[#201D38] text-white text-xs rounded-xl focus:border-[#5547F5] focus:ring-1 focus:ring-[#5547F5]",
      formFieldLabel: "text-[#8D87B8] text-xs font-medium",
      footerActionLink: "text-[#8B7FF8] hover:text-white text-xs",
      identityPreviewText: "text-white text-xs",
      identityPreviewEditButton: "text-[#8B7FF8] hover:text-white text-xs",
      formResendCodeLink: "text-[#8B7FF8] hover:text-white text-xs font-semibold",
      dividerLine: "bg-[#201D38]",
      dividerText: "text-[#8D87B8] text-xs",
      socialButtonsBlockButtonText: "text-white text-xs font-medium",
      otpCodeFieldInput:
        "bg-[#0A0817] border border-[#201D38] text-white font-mono text-lg rounded-xl focus:border-[#5547F5]",
      formFieldWarningText: "text-amber-400 text-xs",
      formFieldErrorText: "text-rose-400 text-xs",
    },
    variables: {
      colorPrimary: "#5547F5",
      colorBackground: "#120F24",
      colorText: "#ffffff",
      colorInputBackground: "#0A0817",
      colorInputText: "#ffffff",
    },
  };

  const primaryEmail = user?.primaryEmailAddress;
  const isEmailVerified = Boolean(
    user?.hasVerifiedEmailAddress ||
      primaryEmail?.verification?.status === "verified",
  );
  const returnToAppHref = redirectUrl || callbackParam || null;

  return (
    <div className="min-h-screen bg-[#070512] text-white flex flex-col justify-between selection:bg-[#5547F5] selection:text-white">
      {/* Top Header */}
      <header className="border-b border-[#201D38] bg-[#0E0C1C]/90 backdrop-blur-md px-6 py-4">
        <div className="mx-auto flex max-w-5xl items-center justify-between">
          <a
            href="/"
            className="flex items-center gap-2.5 transition-opacity hover:opacity-90"
          >
            <div className="relative flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-tr from-[#5547F5] to-[#8B7FF8] shadow-md shadow-[#5547F5]/30">
              <span className="font-bold text-white text-base leading-none">K</span>
              <span className="absolute -top-0.5 -right-0.5 h-2 w-2 rounded-full bg-[#10B981] border-2 border-[#0E0C1C]" />
            </div>
            <span className="font-semibold text-lg tracking-tight text-white">
              Kivora
            </span>
          </a>

          <div className="flex items-center gap-3 text-xs text-[#8D87B8]">
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-emerald-400 font-medium">
              <ShieldCheck className="h-3.5 w-3.5" />
              Secure Email OTP Verification
            </span>
            {callbackParam ? (
              <a
                href={callbackParam}
                className="flex items-center gap-1 text-[#8B7FF8] hover:text-white transition-colors"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Back to App
              </a>
            ) : null}
          </div>
        </div>
      </header>

      {/* Main Body */}
      <main className="flex-1 flex items-center justify-center p-4 sm:p-6 my-6">
        <div className="w-full max-w-md">
          {/* Authenticated State */}
          {isLoaded && isSignedIn && user ? (
            <div className="rounded-2xl border border-[#2E275E] bg-[#120F24] p-6 sm:p-8 text-center shadow-2xl shadow-[#5547F5]/20">
              {isEmailVerified ? (
                <>
                  <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 mb-5 animate-pulse">
                    <CheckCircle2 className="h-8 w-8" />
                  </div>
                  <h1 className="text-xl font-bold text-white">
                    Email Verified & Signed In!
                  </h1>
                  <p className="mt-2 text-xs text-[#8D87B8]">
                    Welcome,{" "}
                    <strong className="text-white">
                      {primaryEmail?.emailAddress}
                    </strong>
                    . Your 7-day free starter AI access is activated.
                  </p>

                  <div className="mt-6 rounded-xl border border-[#201D38] bg-[#0A0817] p-4 text-left space-y-2">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-[#8D87B8]">Account Status:</span>
                      <span className="font-semibold text-emerald-400 flex items-center gap-1">
                        <CheckCircle2 className="h-3 w-3" /> Verified (OTP)
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-[#8D87B8]">Free Starter AI:</span>
                      <span className="font-semibold text-[#8B7FF8]">
                        7 Days Active
                      </span>
                    </div>
                  </div>

                  {authError ? (
                    <p className="mt-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
                      {authError}
                    </p>
                  ) : null}

                  {callbackParam ? (
                    <div className="mt-6 space-y-3">
                      <a
                        href={returnToAppHref ?? callbackParam}
                        className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#5547F5] hover:bg-[#6859F6] py-3 text-xs font-semibold text-white shadow-lg shadow-[#5547F5]/30 transition-all"
                      >
                        {redirectUrl ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" />
                            Redirecting to Kivora...
                          </>
                        ) : (
                          <>
                            Open Kivora App
                            <ExternalLink className="h-4 w-4" />
                          </>
                        )}
                      </a>

                      <button
                        type="button"
                        onClick={() => void signOut({ redirectUrl: selfUrl })}
                        className="text-xs text-[#8D87B8] hover:text-white transition-colors"
                      >
                        Sign out or use a different email
                      </button>
                    </div>
                  ) : (
                    <div className="mt-6 space-y-3">
                      <a
                        href="/"
                        className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#5547F5] hover:bg-[#6859F6] py-3 text-xs font-semibold text-white shadow-lg shadow-[#5547F5]/30 transition-all"
                      >
                        Back to Kivora
                        <ExternalLink className="h-4 w-4" />
                      </a>
                      <p className="text-[11px] text-[#8D87B8]">
                        Open the Kivora app on your computer and press “Verify
                        Email &amp; Sign In” to finish setup there.
                      </p>
                      <button
                        type="button"
                        onClick={() => void signOut({ redirectUrl: "/auth" })}
                        className="text-xs text-[#8D87B8] hover:text-white transition-colors"
                      >
                        Sign out or use a different email
                      </button>
                    </div>
                  )}
                </>
              ) : (
                <>
                  <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-amber-500/15 border border-amber-500/30 text-amber-400 mb-5">
                    <Mail className="h-8 w-8" />
                  </div>
                  <h1 className="text-xl font-bold text-white">
                    Please Verify Your Email
                  </h1>
                  <p className="mt-2 text-xs text-[#8D87B8]">
                    A 6-digit verification code was sent to{" "}
                    <strong className="text-white">
                      {primaryEmail?.emailAddress}
                    </strong>
                    . Please complete email verification to activate free starter AI.
                  </p>
                  <div className="mt-6">
                    <button
                      type="button"
                      onClick={() => void signOut({ redirectUrl: selfUrl })}
                      className="text-xs text-[#8B7FF8] hover:underline"
                    >
                      Sign out & try again
                    </button>
                  </div>
                </>
              )}
            </div>
          ) : (
            /* Unauthenticated State: Clerk Sign Up / Sign In */
            <div className="space-y-4">
              {/* Header banner */}
              <div className="text-center space-y-2 mb-2">
                <div className="inline-flex items-center gap-1.5 rounded-full border border-[#5547F5]/30 bg-[#5547F5]/10 px-3 py-1 text-xs font-medium text-[#8B7FF8]">
                  <Sparkles className="h-3 w-3" />
                  7-Day Free Starter AI
                </div>
                <h1 className="text-2xl font-bold tracking-tight text-white">
                  {authMode === "signup"
                    ? "Verify Email & Create Account"
                    : "Sign In to Kivora"}
                </h1>
                <p className="text-xs text-[#8D87B8] max-w-sm mx-auto">
                  Use your email and password to create or access your account.
                </p>
              </div>

              {/* Mode Toggle Tabs */}
              <div className="flex rounded-xl border border-[#201D38] bg-[#0A0817] p-1 text-xs">
                <button
                  type="button"
                  onClick={() => setAuthMode("signin")}
                  className={`flex-1 rounded-lg py-2 font-semibold transition-all ${
                    authMode === "signin"
                      ? "bg-[#5547F5] text-white shadow-md shadow-[#5547F5]/30"
                      : "text-[#8D87B8] hover:text-white"
                  }`}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => setAuthMode("signup")}
                  className={`flex-1 rounded-lg py-2 font-semibold transition-all ${
                    authMode === "signup"
                      ? "bg-[#5547F5] text-white shadow-md shadow-[#5547F5]/30"
                      : "text-[#8D87B8] hover:text-white"
                  }`}
                >
                  Create Account (Sign Up)
                </button>
              </div>

              {authError ? (
                <div className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-[11px] text-rose-300">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>{authError}</span>
                </div>
              ) : null}

              {/* Clerk Auth Component */}
              <div className="flex justify-center">
                <ClerkLoading>
                  <div className="flex w-full max-w-sm flex-col items-center gap-3 py-8 text-center">
                    <Loader2 className="h-5 w-5 animate-spin text-[#8B7FF8]" />
                    <p className="text-xs text-[#8D87B8]">
                      Connecting to secure sign-in…
                    </p>
                    {authSlow ? (
                      <div className="space-y-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-[11px] leading-relaxed text-amber-300">
                        <p>
                          This is taking longer than usual. Your network may be
                          unable to reach{" "}
                          <span className="font-mono">
                            clerk.ubaidullahsaeed.me
                          </span>
                          .
                        </p>
                        <button
                          type="button"
                          onClick={() => window.location.reload()}
                          className="font-semibold underline hover:text-amber-200"
                        >
                          Retry
                        </button>
                      </div>
                    ) : null}
                  </div>
                </ClerkLoading>
                <ClerkLoaded>
                  {authMode === "signup" ? (
                    <SignUp
                      routing="hash"
                      signInUrl="#signin"
                      forceRedirectUrl={selfUrl}
                      fallbackRedirectUrl={selfUrl}
                      appearance={clerkAppearance}
                    />
                  ) : (
                    <SignIn
                      routing="hash"
                      signUpUrl="#signup"
                      forceRedirectUrl={selfUrl}
                      fallbackRedirectUrl={selfUrl}
                      appearance={clerkAppearance}
                    />
                  )}
                </ClerkLoaded>
              </div>

              {/* Security info footer */}
              <div className="text-center space-y-2 pt-2">
                <p className="text-[11px] text-[#8D87B8]">
                  🔒 Secured by Clerk. Your account is protected by email
                  verification.
                </p>
                {callbackParam ? (
                  <a
                    href={callbackParam}
                    className="inline-flex items-center gap-1 text-xs text-[#8D87B8] hover:text-white transition-colors"
                  >
                    <ArrowLeft className="h-3 w-3" />
                    Skip and return to Kivora (offline manual mode)
                  </a>
                ) : null}
              </div>
            </div>
          )}
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-[#201D38] py-4 text-center text-xs text-[#8D87B8]">
        <p>© 2026 Kivora. Free & Open Source under MIT License.</p>
      </footer>
    </div>
  );
}
