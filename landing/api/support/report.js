// In-app support reports -> GitHub issues.
//
// The packaged app cannot create issues itself: the repository is private, so
// it has no token. This endpoint holds the token server-side, so a report
// filed from Help & support becomes an issue without the user leaving Kivora.
//
// Abuse control, in order of strength:
//   - only loopback origins may call it (the app runs on 127.0.0.1)
//   - the body is capped well below anything an issue body needs
//   - Caller identity is never trusted for authorisation
// Turnstile is honoured when TURNSTILE_SECRET is configured; without it the
// endpoint still works, which is what a local-first app needs when offline
// protections are not set up.

export const config = { runtime: "edge" };

const MAX_BODY_BYTES = 8_192;
const MAX_TITLE_CHARS = 120;
const MAX_DESCRIPTION_CHARS = 3_000;
const MAX_NAME_CHARS = 80;
const MAX_EMAIL_CHARS = 254;
const LOOPBACK_ORIGIN = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d{1,5})?$/i;
const TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify";

// Best-effort throttle. Serverless instances are recycled, so this stops a
// burst rather than a determined attacker; the origin and size checks are the
// durable part.
const RECENT = new Map();
const WINDOW_MS = 60_000;
const MAX_PER_WINDOW = 5;

function json(body, status, origin) {
  const headers = new Headers({
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
  });
  if (origin && LOOPBACK_ORIGIN.test(origin)) {
    headers.set("Access-Control-Allow-Origin", origin);
    headers.set("Vary", "Origin");
  }
  return new Response(JSON.stringify(body), { status, headers });
}

function tooMany(ip) {
  const now = Date.now();
  const seen = (RECENT.get(ip) ?? []).filter((at) => now - at < WINDOW_MS);
  seen.push(now);
  RECENT.set(ip, seen);
  if (RECENT.size > 5_000) RECENT.clear();
  return seen.length > MAX_PER_WINDOW;
}

function clean(value, max) {
  return typeof value === "string" ? value.replace(/[\r\n]+/g, " ").trim().slice(0, max) : "";
}

/**
 * The open report with this exact title, if there is one. Used so a second
 * person hitting the same bug adds a comment instead of opening a twin issue.
 */
async function findOpenReport(title, repo, headers) {
  const query = [
    `repo:${repo}`,
    "is:issue",
    "is:open",
    "label:report",
    `in:title "${title.replace(/"/g, "")}"`,
  ].join(" ");
  try {
    const response = await fetch(
      `https://api.github.com/search/issues?q=${encodeURIComponent(query)}&per_page=5`,
      { headers },
    );
    if (!response.ok) return null;
    const data = await response.json();
    const items = Array.isArray(data?.items) ? data.items : [];
    const wanted = title.trim().toLowerCase();
    const match = items.find((item) => {
      const text = String(item.title ?? "")
        .replace(/^\[(App bug|Suggestion)\]\s*/i, "")
        .split("\n")[0]
        .trim()
        .toLowerCase();
      return text === wanted;
    });
    return match && Number.isInteger(match.number) ? match.number : null;
  } catch {
    return null;
  }
}

export default async function handler(request) {
  const origin = request.headers.get("origin") ?? "";
  if (!LOOPBACK_ORIGIN.test(origin)) {
    return json({ message: "This app origin is not allowed." }, 403, origin);
  }

  if (request.method === "OPTIONS") {
    const response = new Response(null, { status: 204 });
    response.headers.set("Access-Control-Allow-Origin", origin);
    response.headers.set("Access-Control-Allow-Methods", "POST, OPTIONS");
    response.headers.set("Access-Control-Allow-Headers", "Content-Type");
    response.headers.set("Access-Control-Max-Age", "600");
    response.headers.set("Vary", "Origin");
    return response;
  }

  if (request.method !== "POST") {
    return json({ message: "Not found." }, 404, origin);
  }

  const ip =
    request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ||
    request.headers.get("x-real-ip") ||
    "unknown";
  if (tooMany(ip)) {
    return json({ message: "Please wait a moment before sending another report." }, 429, origin);
  }

  const declared = Number(request.headers.get("content-length") ?? 0);
  if (declared > MAX_BODY_BYTES) {
    return json({ message: "The report is too large." }, 413, origin);
  }
  const raw = await request.text();
  if (new TextEncoder().encode(raw).byteLength > MAX_BODY_BYTES) {
    return json({ message: "The report is too large." }, 413, origin);
  }

  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    return json({ message: "The report could not be read." }, 400, origin);
  }
  if (body === null || typeof body !== "object" || Array.isArray(body)) {
    return json({ message: "The report could not be read." }, 400, origin);
  }

  const title = clean(body.title, MAX_TITLE_CHARS);
  const description =
    typeof body.description === "string"
      ? body.description.trim().slice(0, MAX_DESCRIPTION_CHARS)
      : "";
  const page = typeof body.page === "string" ? clean(body.page, 200) || "/" : "/";
  const errorType = clean(body.error_type, 80) || "UserReport";
  const reporterName = clean(body.reporter_name, MAX_NAME_CHARS);
  const reporterEmail = clean(body.reporter_email, MAX_EMAIL_CHARS).toLowerCase();

  if (title.length < 4 || description.length < 8) {
    return json(
      { message: "Add a short summary and a description first." },
      400,
      origin,
    );
  }

  const token = process.env.GITHUB_SUPPORT_TOKEN || process.env.GITHUB_RELEASE_TOKEN;
  const tokenSource = process.env.GITHUB_SUPPORT_TOKEN ? "support" : "release";
  const repo = process.env.GITHUB_REPOSITORY || "ubaidull123/Kivora";
  if (!token) {
    return json({ message: "Reporting is not configured on the server." }, 503, origin);
  }

  // Turnstile is optional: when a secret is configured the client must solve it.
  const turnstileSecret = process.env.TURNSTILE_SECRET;
  if (turnstileSecret) {
    const captcha = clean(body.captcha_token, 2_048);
    if (!captcha) {
      return json({ message: "Complete the security check and try again." }, 400, origin);
    }
    const form = new FormData();
    form.set("secret", turnstileSecret);
    form.set("response", captcha);
    form.set("remoteip", ip);
    try {
      const check = await fetch(TURNSTILE_VERIFY_URL, { method: "POST", body: form });
      const result = await check.json();
      if (!result.success) {
        return json({ message: "The security check expired. Try again." }, 400, origin);
      }
    } catch {
      return json({ message: "The security check could not be verified." }, 502, origin);
    }
  }

  const isSuggestion = errorType.toLowerCase() === "suggestion";
  const prefix = isSuggestion ? "[Suggestion]" : "[App bug]";
  const reportedBy = reporterEmail
    ? `${reporterName || "Kivora user"} <${reporterEmail}>`
    : reporterName || "Not signed in";
  const issueBody = [
    isSuggestion ? "## Suggestion" : "## What happened",
    description,
    "",
    "## App context",
    `- Page: ${page}`,
    `- Error type: ${errorType}`,
    `- Reported: ${new Date().toISOString()}`,
    `- Reported by: ${reportedBy}`,
    "",
    "Submitted from Kivora's in-app support report. No files, chat content, or API credentials were attached.",
  ].join("\n");

  const labels = isSuggestion ? ["report", "enhancement"] : ["report", "bug"];
  const details = reporterEmail ? `\n\nReported by ${reporterEmail}` : "";
  const authHeaders = {
    Accept: "application/vnd.github+json",
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "Kivora-Support",
  };

  // Fold an identical report into the open one instead of opening a second
  // issue. Only an exact (case-insensitive) title match counts, so genuinely
  // different problems are never hidden.
  const existing = await findOpenReport(title, repo, authHeaders);
  if (existing) {
    await fetch(`https://api.github.com/repos/${repo}/issues/${existing}/comments`, {
      method: "POST",
      headers: authHeaders,
      body: JSON.stringify({ body: `Another user reported this: ${reportedBy}` }),
    }).catch(() => null);
    return json({ issue_number: existing, duplicate: true }, 200, origin);
  }

  let response;
  try {
    response = await fetch(`https://api.github.com/repos/${repo}/issues`, {
      method: "POST",
      headers: authHeaders,
      body: JSON.stringify({
        title: `${prefix} ${title}${details}`,
        body: issueBody,
        labels,
      }),
    });
  } catch {
    return json({ message: "GitHub could not be reached. Try again in a moment." }, 502, origin);
  }

  if (!response.ok) {
    // Status plus GitHub's own wording: enough to tell a missing permission
    // from an outage. It never contains the token itself.
    const detail = await response
      .json()
      .then((data) => (typeof data?.message === "string" ? data.message : ""))
      .catch(() => "");
    // Distinguish "cannot see the repository" from "can see it but may not
    // write issues": a read of the repo itself needs only Metadata access.
    const repoProbe = await fetch(`https://api.github.com/repos/${repo}`, {
      headers: authHeaders,
    })
      .then((probe) => probe.status)
      .catch(() => null);
    return json(
      {
        message: "The issue could not be created. Try again later.",
        github_status: response.status,
        github_message: detail,
        token_source: tokenSource,
        repo_access: repoProbe,
      },
      502,
      origin,
    );
  }
  const issue = await response.json().catch(() => null);
  if (!issue || !Number.isInteger(issue.number)) {
    return json({ message: "GitHub returned an unexpected reply." }, 502, origin);
  }

  return json({ issue_number: issue.number, issue_url: issue.html_url ?? null }, 201, origin);
}
