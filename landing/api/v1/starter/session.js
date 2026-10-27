import {
  TRIAL_SECONDS,
  corsPreflight,
  jsonError,
  jsonResponse,
  nowSeconds,
  signStarterToken,
  trialStartedAt,
} from "../../../lib/starter.js";

export const config = {
  runtime: "edge",
};

const CLERK_API = "https://api.clerk.com/v1";

function decodeJwtPayload(token) {
  const parts = String(token || "").split(".");
  if (parts.length !== 3) return null;
  try {
    const normalized = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const pad = (4 - (normalized.length % 4)) % 4;
    return JSON.parse(atob(normalized + "=".repeat(pad)));
  } catch {
    return null;
  }
}

async function clerkGet(path, secret) {
  const response = await fetch(`${CLERK_API}${path}`, {
    headers: {
      Authorization: `Bearer ${secret}`,
      Accept: "application/json",
    },
  });
  if (!response.ok) return null;
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function verifiedEmail(user) {
  const emails = Array.isArray(user?.email_addresses)
    ? user.email_addresses
    : [];
  const primary =
    emails.find((item) => item.id === user?.primary_email_address_id) ||
    emails[0];
  const address =
    primary && typeof primary.email_address === "string"
      ? primary.email_address.trim().toLowerCase()
      : "";
  const verified =
    primary && primary.verification && primary.verification.status === "verified";
  return { address, verified: Boolean(verified) };
}

export default async function handler(req) {
  if (req.method === "OPTIONS") return corsPreflight(req);
  if (req.method !== "POST") return jsonError(req, 405, "Method not allowed.");

  const starterSecret = process.env.KIVORA_STARTER_SECRET;
  const clerkSecret = process.env.CLERK_SECRET_KEY;
  if (!starterSecret || !clerkSecret) {
    return jsonError(
      req,
      503,
      "Starter sign-in is not configured.",
      "server_error"
    );
  }

  const auth = req.headers.get("authorization") || "";
  const sessionToken = auth.replace(/^Bearer\s+/i, "").trim();
  if (!sessionToken) {
    return jsonError(req, 401, "Sign in required.", "authentication_error");
  }

  const claims = decodeJwtPayload(sessionToken);
  if (!claims || typeof claims.sid !== "string" || typeof claims.sub !== "string") {
    return jsonError(
      req,
      401,
      "Your sign-in token is invalid. Sign in again.",
      "authentication_error"
    );
  }

  // The session id is resolved against Clerk itself, so a forged or stolen
  // client payload cannot claim somebody else's account.
  const session = await clerkGet(
    `/sessions/${encodeURIComponent(claims.sid)}`,
    clerkSecret
  );
  if (!session || session.user_id !== claims.sub || session.status !== "active") {
    return jsonError(
      req,
      401,
      "Your sign-in session is no longer valid. Sign in again.",
      "authentication_error"
    );
  }

  const user = await clerkGet(`/users/${encodeURIComponent(claims.sub)}`, clerkSecret);
  if (!user) {
    return jsonError(
      req,
      401,
      "Could not load your account. Sign in again.",
      "authentication_error"
    );
  }

  const email = verifiedEmail(user);
  if (!email.address || !email.verified) {
    return jsonError(
      req,
      403,
      "Verify your email address to activate the free starter AI.",
      "permission_error"
    );
  }

  const now = nowSeconds();
  const createdAt = Number(user.created_at);
  const accountStart = Number.isFinite(createdAt) && createdAt > 0
    ? Math.floor(createdAt / 1000)
    : now;

  // With Redis configured this is the first time this user activated; without
  // it, the trial runs from the Clerk account's creation date.
  const startedAt = await trialStartedAt(claims.sub, accountStart);
  const expiresAt = startedAt + TRIAL_SECONDS;
  if (now >= expiresAt) {
    return jsonError(
      req,
      403,
      "Your 7-day free starter access has ended. Add your personal API key in Settings to continue.",
      "permission_error"
    );
  }

  const token = await signStarterToken(
    { userId: claims.sub, startedAt, expiresAt },
    starterSecret
  );

  return jsonResponse(req, 200, {
    token,
    user_id: claims.sub,
    email: email.address,
    trial_started_at: startedAt,
    trial_expires_at: expiresAt,
    trial_days_remaining: Math.max(1, Math.ceil((expiresAt - now) / 86400)),
  });
}
