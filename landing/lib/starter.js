// Shared helpers for the 7-day free starter AI proxy.
//
// Environment variables used by the proxy functions:
//   CLERK_SECRET_KEY          Clerk backend secret (verifies the user's session)
//   KIVORA_STARTER_SECRET     HMAC key for minting/verifying starter tokens
//   OPENROUTER_FREE_API_KEY   Upstream OpenRouter key used for :free models
//   KV_REST_API_URL / KV_REST_API_TOKEN
//       or UPSTASH_REDIS_REST_URL / UPSTASH_REDIS_REST_TOKEN
//       Optional. When present, the trial start is recorded per Clerk user
//       (so reinstalling cannot reset it) and per-user rate limits are enforced.
//       Without it the trial counts from the Clerk account's creation date.
//   KIVORA_ALLOWED_ORIGINS    Optional comma-separated CORS origins.
//   KIVORA_FREE_PER_MINUTE    Optional per-user request limit (default 20).
//   KIVORA_FREE_PER_DAY       Optional per-user daily request limit (default 250).
//   KIVORA_FREE_GLOBAL_DAY    Optional global daily request limit (default 1000).

export const STARTER_TOKEN_PREFIX = "kivora_starter_v2.";
export const LEGACY_STARTER_TOKEN_PREFIX = "kivora_starter_v1:";
export const TRIAL_SECONDS = 7 * 86400;

const USER_ID_RE = /^user_[A-Za-z0-9_-]{4,120}$/;
const LOOPBACK_ORIGIN_RE = /^http:\/\/(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$/;

export const FREE_MODELS = [
  "openrouter/free",
  "google/gemma-4-31b-it:free",
  "google/gemma-4-26b-a4b-it:free",
  "nvidia/nemotron-3.5-lightning:free",
  "nvidia/nemotron-3-ultra-550b-a55b:free",
  "cohere/north-mini-code:free",
];

export function isAllowedFreeModel(model) {
  const value = String(model || "").trim();
  return (
    value === "openrouter/free" ||
    (value.endsWith(":free") && value.includes("/"))
  );
}

export function nowSeconds() {
  return Math.floor(Date.now() / 1000);
}

// ---------- base64url <-> bytes/string ----------

export function b64urlFromBytes(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function bytesFromB64url(value) {
  const normalized = String(value || "").replace(/-/g, "+").replace(/_/g, "/");
  const pad = (4 - (normalized.length % 4)) % 4;
  const binary = atob(normalized + "=".repeat(pad));
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

export function b64urlFromString(text) {
  return b64urlFromBytes(new TextEncoder().encode(text));
}

export function stringFromB64url(value) {
  return new TextDecoder().decode(bytesFromB64url(value));
}

// ---------- starter tokens (HMAC-signed) ----------

async function hmacKey(secret) {
  return crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
}

function timingSafeEqual(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) diff |= a[i] ^ b[i];
  return diff === 0;
}

export async function signStarterToken({ userId, startedAt, expiresAt }, secret) {
  const payload = b64urlFromString(
    JSON.stringify({ u: userId, s: startedAt, e: expiresAt })
  );
  const key = await hmacKey(secret);
  const signature = await crypto.subtle.sign(
    "HMAC",
    key,
    new TextEncoder().encode(payload)
  );
  return `${STARTER_TOKEN_PREFIX}${payload}.${b64urlFromBytes(
    new Uint8Array(signature)
  )}`;
}

export async function verifyStarterToken(token, secret) {
  if (!secret || !token || !token.startsWith(STARTER_TOKEN_PREFIX)) return null;
  const rest = token.slice(STARTER_TOKEN_PREFIX.length);
  const dot = rest.lastIndexOf(".");
  if (dot <= 0 || dot >= rest.length - 1) return null;
  const payload = rest.slice(0, dot);
  let provided;
  try {
    provided = bytesFromB64url(rest.slice(dot + 1));
  } catch {
    return null;
  }
  const key = await hmacKey(secret);
  const expected = new Uint8Array(
    await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(payload))
  );
  if (!timingSafeEqual(expected, provided)) return null;
  let parsed;
  try {
    parsed = JSON.parse(stringFromB64url(payload));
  } catch {
    return null;
  }
  if (!parsed || typeof parsed.u !== "string" || !USER_ID_RE.test(parsed.u)) {
    return null;
  }
  const startedAt = Number(parsed.s);
  const expiresAt = Number(parsed.e);
  if (
    !Number.isFinite(startedAt) ||
    !Number.isFinite(expiresAt) ||
    startedAt <= 0 ||
    expiresAt <= startedAt
  ) {
    return null;
  }
  return { userId: parsed.u, startedAt, expiresAt };
}

// ---------- optional Redis (Upstash / Vercel KV REST) ----------

export function kvConfig() {
  const url =
    process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL || "";
  const token =
    process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN || "";
  if (!url || !token) return null;
  return { url: url.replace(/\/+$/, ""), token };
}

export async function kvPipeline(commands) {
  const kv = kvConfig();
  if (!kv) return null;
  const response = await fetch(`${kv.url}/pipeline`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${kv.token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(commands),
  });
  if (!response.ok) throw new Error(`kv responded ${response.status}`);
  const results = await response.json();
  return Array.isArray(results) ? results : null;
}

function resultValue(results, index) {
  const entry = results && results[index];
  return entry && "result" in entry ? entry.result : null;
}

/**
 * Trial start is chosen by the server, never by the client.
 * With Redis configured the first activation is recorded and reused forever,
 * so wiping local data cannot restart the 7 days.
 */
export async function trialStartedAt(userId, fallbackStart) {
  if (!kvConfig()) return fallbackStart;
  const now = nowSeconds();
  try {
    const key = `kivora:trial:${userId}`;
    const results = await kvPipeline([
      ["SET", key, String(now), "NX"],
      ["GET", key],
    ]);
    const stored = parseInt(String(resultValue(results, 1) || ""), 10);
    if (Number.isFinite(stored) && stored > 0) return stored;
  } catch {
    // Fall through to the server-side account age.
  }
  return fallbackStart;
}

export async function checkRateLimit(userId, limits) {
  if (!kvConfig()) return { ok: true };
  const now = nowSeconds();
  const minuteKey = `kivora:rl:m:${userId}:${Math.floor(now / 60)}`;
  const dayKey = `kivora:rl:d:${userId}:${Math.floor(now / 86400)}`;
  const globalKey = `kivora:rl:g:${Math.floor(now / 86400)}`;
  try {
    const results = await kvPipeline([
      ["INCR", minuteKey],
      ["EXPIRE", minuteKey, 120],
      ["INCR", dayKey],
      ["EXPIRE", dayKey, 172800],
      ["INCR", globalKey],
      ["EXPIRE", globalKey, 172800],
    ]);
    const minute = Number(resultValue(results, 0) || 0);
    const day = Number(resultValue(results, 2) || 0);
    const global = Number(resultValue(results, 4) || 0);
    if (minute > limits.perMinute) return { ok: false, retryAfter: 60 };
    if (day > limits.perDay) return { ok: false, retryAfter: 3600 };
    if (global > limits.globalPerDay) return { ok: false, retryAfter: 3600 };
    return { ok: true };
  } catch {
    // A Redis outage must not take the free tier down entirely.
    return { ok: true };
  }
}

// ---------- HTTP helpers ----------

export function corsHeaders(req) {
  const origin = req.headers.get("origin") || "";
  if (!origin) return {};
  const allowList = (process.env.KIVORA_ALLOWED_ORIGINS || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  if (allowList.includes(origin) || LOOPBACK_ORIGIN_RE.test(origin)) {
    return {
      "Access-Control-Allow-Origin": origin,
      Vary: "Origin",
    };
  }
  return {};
}

export function corsPreflight(req) {
  const headers = corsHeaders(req);
  if (!headers["Access-Control-Allow-Origin"]) {
    return new Response(null, { status: 204 });
  }
  return new Response(null, {
    status: 204,
    headers: {
      ...headers,
      "Access-Control-Allow-Methods": "POST, OPTIONS",
      "Access-Control-Allow-Headers": "Authorization, Content-Type",
      "Access-Control-Max-Age": "600",
    },
  });
}

export function jsonError(
  req,
  status,
  message,
  type = "invalid_request_error",
  extraHeaders = {}
) {
  return new Response(
    JSON.stringify({ error: { message, type, code: status } }),
    {
      status,
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        ...corsHeaders(req),
        ...extraHeaders,
      },
    }
  );
}

export function jsonResponse(req, status, payload) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      ...corsHeaders(req),
    },
  });
}
