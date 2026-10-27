import {
  checkRateLimit,
  corsHeaders,
  corsPreflight,
  isAllowedFreeModel,
  jsonError,
  nowSeconds,
  verifyStarterToken,
} from "../../../lib/starter.js";

export const config = {
  runtime: "edge",
};

const MAX_BODY_BYTES = 256 * 1024;
const MAX_OUTPUT_TOKENS = 4096;
const DEFAULT_MAX_TOKENS = 2048;

// Only forward the fields a chat completion actually needs. Everything else
// (provider routing, fallback model lists, plugins, transforms) could be used
// to steer the shared upstream key somewhere we did not intend.
const ALLOWED_FIELDS = new Set([
  "messages",
  "model",
  "temperature",
  "top_p",
  "max_tokens",
  "max_completion_tokens",
  "stream",
  "stop",
  "tools",
  "tool_choice",
  "response_format",
  "seed",
  "frequency_penalty",
  "presence_penalty",
]);

function decoratorHeaders(req) {
  return { ...corsHeaders(req) };
}

function buildUpstreamBody(body) {
  const payload = {};
  for (const [key, value] of Object.entries(body)) {
    if (ALLOWED_FIELDS.has(key)) payload[key] = value;
  }
  payload.model = String(body.model).trim();

  const requested = Number(
    payload.max_completion_tokens ?? payload.max_tokens ?? DEFAULT_MAX_TOKENS
  );
  const capped = Number.isFinite(requested) && requested > 0
    ? Math.min(Math.floor(requested), MAX_OUTPUT_TOKENS)
    : DEFAULT_MAX_TOKENS;
  delete payload.max_completion_tokens;
  payload.max_tokens = capped;

  return payload;
}

function envInt(name, fallback) {
  const parsed = Number(process.env[name]);
  return Number.isFinite(parsed) && parsed > 0 ? Math.floor(parsed) : fallback;
}

export default async function handler(req) {
  if (req.method === "OPTIONS") return corsPreflight(req);
  if (req.method !== "POST") {
    return jsonError(req, 405, "Method not allowed.");
  }

  const secret = process.env.KIVORA_STARTER_SECRET;
  if (!secret) {
    return jsonError(
      req,
      503,
      "Starter AI proxy is not configured.",
      "server_error"
    );
  }

  const auth = req.headers.get("authorization") || "";
  const token = auth.replace(/^Bearer\s+/i, "").trim();
  const claims = await verifyStarterToken(token, secret);
  if (!claims) {
    return jsonError(
      req,
      401,
      "Your free starter sign-in is invalid or expired. Sign in again in Settings.",
      "authentication_error"
    );
  }
  if (nowSeconds() >= claims.expiresAt) {
    return jsonError(
      req,
      403,
      "Your 7-day free starter access has ended. Add your personal API key in Settings to continue.",
      "permission_error"
    );
  }

  const raw = await req.text();
  if (raw.length > MAX_BODY_BYTES) {
    return jsonError(req, 413, "Request is too large.");
  }

  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    return jsonError(req, 400, "Invalid JSON payload.");
  }
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return jsonError(req, 400, "Invalid JSON payload.");
  }

  if (!isAllowedFreeModel(body.model)) {
    return jsonError(
      req,
      403,
      `Model '${body.model || ""}' requires a personal API key. Only :free models are allowed on the 7-day starter tier.`,
      "permission_error"
    );
  }

  const limited = await checkRateLimit(claims.userId, {
    perMinute: envInt("KIVORA_FREE_PER_MINUTE", 20),
    perDay: envInt("KIVORA_FREE_PER_DAY", 250),
    globalPerDay: envInt("KIVORA_FREE_GLOBAL_DAY", 1000),
  });
  if (!limited.ok) {
    return jsonError(
      req,
      429,
      "Free starter rate limit reached. Wait a moment and retry, or add your personal API key in Settings for unlimited access.",
      "rate_limit_error",
      { "Retry-After": String(limited.retryAfter || 60) }
    );
  }

  const upstreamKey = process.env.OPENROUTER_FREE_API_KEY;
  if (!upstreamKey) {
    return jsonError(req, 503, "Starter AI proxy is not configured.", "server_error");
  }

  const upstream = await fetch("https://openrouter.ai/api/v1/chat/completions", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${upstreamKey}`,
      "Content-Type": "application/json",
      "HTTP-Referer": "https://dist-eight-rho-84.vercel.app",
      "X-Title": "Kivora Study Workspace",
    },
    body: JSON.stringify(buildUpstreamBody(body)),
  });

  if (upstream.status === 429 || upstream.status === 402) {
    return jsonError(
      req,
      429,
      "Free starter rate limit reached. Wait a moment and retry, or add your personal API key in Settings for unlimited access.",
      "rate_limit_error",
      { "Retry-After": "60" }
    );
  }

  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "Content-Type": upstream.headers.get("content-type") || "application/json",
      "Cache-Control": "no-store",
      ...decoratorHeaders(req),
    },
  });
}
