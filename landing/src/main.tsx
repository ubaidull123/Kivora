import React, { useEffect } from "react";
import ReactDOM from "react-dom/client";
import { ClerkProvider } from "@clerk/clerk-react";
import { AuthPage, CALLBACK_STORAGE_KEY, safeCallbackTarget } from "./AuthPage";
import { AdminReports } from "./AdminReports";
import { LandingPage } from "./landing/LandingPage";
import "./index.css";

const CLERK_PUBLISHABLE_KEY =
  import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.trim() || "";

const CANONICAL_AUTH_ORIGIN = "https://kivora.ubaidullahsaeed.me";

export default function App() {
  const isAuthRoute =
    window.location.pathname.startsWith("/auth") ||
    window.location.pathname.startsWith("/auth.html");
  const isAdminRoute = window.location.pathname.startsWith("/admin");

  // Clerk production keys are bound to ubaidullahsaeed.me and its subdomains,
  // so the sign-in page has to be served from there. Everyone (including
  // older desktop builds that still open the *.vercel.app URL) is bounced to
  // the canonical origin with the callback parameters intact.
  const needsCanonicalAuth =
    (isAuthRoute || isAdminRoute) &&
    window.location.hostname.endsWith(".vercel.app");

  useEffect(() => {
    if (!needsCanonicalAuth) return;
    window.location.replace(
      `${CANONICAL_AUTH_ORIGIN}${window.location.pathname}${window.location.search}${window.location.hash}`,
    );
  }, [needsCanonicalAuth]);

  // Clerk can fall back to "/" after sign-in (for example when its configured
  // redirect URL is rejected). If a Kivora sign-in is still pending, go back
  // to /auth so the local app receives its hand-off instead of a dead end on
  // the marketing page. Any Clerk callback parameters are preserved.
  useEffect(() => {
    if (isAuthRoute || isAdminRoute) return;
    let stored = "";
    try {
      stored = window.sessionStorage.getItem(CALLBACK_STORAGE_KEY) || "";
    } catch {
      return;
    }
    const target = safeCallbackTarget(stored);
    if (!target) return;
    try {
      window.sessionStorage.removeItem(CALLBACK_STORAGE_KEY);
    } catch {
      // The URL below still carries the callback.
    }
    const params = new URLSearchParams(window.location.search);
    params.set("callback", target);
    window.location.replace(`/auth?${params.toString()}`);
  }, [isAuthRoute, isAdminRoute]);

  const content = needsCanonicalAuth ? (
    <div className="flex min-h-screen items-center justify-center bg-page text-sm text-ink-soft">
      Redirecting to secure sign-in…
    </div>
  ) : isAdminRoute ? (
    <AdminReports />
  ) : isAuthRoute ? (
    <AuthPage />
  ) : (
    <LandingPage />
  );

  if (CLERK_PUBLISHABLE_KEY) {
    return (
      <ClerkProvider publishableKey={CLERK_PUBLISHABLE_KEY}>
        {content}
      </ClerkProvider>
    );
  }
  return content;
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
