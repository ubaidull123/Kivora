export const config = {
  runtime: "edge",
};

const STARTER_PREFIX = "kivora_starter_v1:";
const TRIAL_SECONDS = 7 * 86400;

function isAllowedFreeModel(model) {
  const m = String(model || "").trim();
  return m === "openrouter/free" || (m.endsWith(":free") && m.includes("/"));
}

function jsonError(status, message, type = "invalid_request_error") {
  return new Response(
    JSON.stringify({
      error: {
        message,
        type,
        code: status,
      },
    }),
    {
      status,
      headers: {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*",
      },
    }
  );
}

export default async function handler(req) {
  if (req.method === "OPTIONS") {
    return new Response(null, {
      status: 204,
      headers: {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Authorization, Content-Type",
      },
    });
  }

  if (req.method !== "POST") {
    return jsonError(405, "Method not allowed.");
  }

  const auth = req.headers.get("authorization") || "";
  const token = auth.replace(/^Bearer\s+/i, "").trim();
  if (!token.startsWith(STARTER_PREFIX)) {
    return jsonError(
      401,
      "Sign in first to use the 7-day free starter AI.",
      "authentication_error"
    );
  }

  const parts = token.slice(STARTER_PREFIX.length).split(":");
  const userId = (parts[0] || "").trim();
  const startedAt = parseInt(parts[1] || "0", 10);
  if (!userId || !Number.isFinite(startedAt) || startedAt <= 0) {
    return jsonError(
      401,
      "Invalid starter session. Sign in again in Settings.",
      "authentication_error"
    );
  }

  const nowSec = Math.floor(Date.now() / 1000);
  if (nowSec >= startedAt + TRIAL_SECONDS) {
    return jsonError(
      403,
      "Your 7-day free starter access has ended. Add your personal API key in Settings to continue.",
      "permission_error"
    );
  }

  let body;
  try {
    body = await req.json();
  } catch {
    return jsonError(400, "Invalid JSON payload.");
  }

  if (!isAllowedFreeModel(body?.model)) {
    return jsonError(
      403,
      `Model '${body?.model || ""}' requires a personal API key. Only :free models are allowed on the 7-day starter tier.`,
      "permission_error"
    );
  }

  const upstreamKey = process.env.OPENROUTER_FREE_API_KEY;
  if (!upstreamKey) {
    return jsonError(
      503,
      "Starter AI proxy is not configured.",
      "server_error"
    );
  }

  const upstream = await fetch("https://openrouter.ai/api/v1/chat/completions", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${upstreamKey}`,
      "Content-Type": "application/json",
      "HTTP-Referer": "https://kivora-study.vercel.app",
      "X-Title": "Kivora Study Workspace",
    },
    body: JSON.stringify(body),
  });

  if (upstream.status === 429 || upstream.status === 402) {
    return jsonError(
      429,
      "Free starter rate limit reached. Wait a moment and retry, or add your personal API key in Settings for unlimited access.",
      "rate_limit_error"
    );
  }

  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "Content-Type":
        upstream.headers.get("content-type") || "application/json",
      "Cache-Control": "no-cache",
      "Access-Control-Allow-Origin": "*",
    },
  });
}
