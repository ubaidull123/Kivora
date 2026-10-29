// Admin review queue for in-app reports.
//
// Reports arrive labelled `report` and stay there until an admin decides what
// they are: a real issue (label removed, so it joins the normal issue list), a
// duplicate (closed with a pointer), or noise (closed as not planned).
//
// Only the site itself may call this, and only a signed-in Clerk user whose
// email is in KIVORA_ADMIN_EMAILS gets through. The GitHub token never leaves
// the server.

export const config = { runtime: "edge" };

const CLERK_API = "https://api.clerk.com/v1";
const MAX_ACTION_BODY = 2_048;

function json(body, status, extra = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      ...extra,
    },
  });
}

function adminEmails() {
  return (process.env.KIVORA_ADMIN_EMAILS ?? "")
    .split(",")
    .map((value) => value.trim().toLowerCase())
    .filter(Boolean);
}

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
    headers: { Authorization: `Bearer ${secret}`, Accept: "application/json" },
  });
  if (!response.ok) return null;
  return response.json().catch(() => null);
}

/** The signed-in admin, or null. Never trusts the token's own claims. */
async function requireAdmin(request) {
  const allowed = adminEmails();
  if (allowed.length === 0) {
    return { error: json({ message: "Admin access is not configured." }, 503) };
  }
  const secret = process.env.CLERK_SECRET_KEY;
  if (!secret) {
    return { error: json({ message: "Admin access is not configured." }, 503) };
  }

  const token = (request.headers.get("authorization") ?? "")
    .replace(/^Bearer\s+/i, "")
    .trim();
  if (!token) return { error: json({ message: "Sign in required." }, 401) };

  const claims = decodeJwtPayload(token);
  if (!claims || typeof claims.sid !== "string" || typeof claims.sub !== "string") {
    return { error: json({ message: "Your session is invalid. Sign in again." }, 401) };
  }

  const session = await clerkGet(`/sessions/${encodeURIComponent(claims.sid)}`, secret);
  if (!session || session.user_id !== claims.sub || session.status !== "active") {
    return { error: json({ message: "Your session has expired. Sign in again." }, 401) };
  }

  const user = await clerkGet(`/users/${encodeURIComponent(claims.sub)}`, secret);
  const emails = Array.isArray(user?.email_addresses) ? user.email_addresses : [];
  const primary =
    emails.find((item) => item.id === user?.primary_email_address_id) ?? emails[0];
  const address = String(primary?.email_address ?? "").trim().toLowerCase();
  const verified = primary?.verification?.status === "verified";
  if (!address || !verified || !allowed.includes(address)) {
    return { error: json({ message: "This account is not an admin." }, 403) };
  }
  return { email: address };
}

function githubHeaders(token) {
  return {
    Accept: "application/vnd.github+json",
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "Kivora-Admin",
  };
}

function summarise(issue) {
  return {
    number: issue.number,
    title: String(issue.title ?? ""),
    body: String(issue.body ?? ""),
    created_at: issue.created_at,
    html_url: issue.html_url,
    labels: (issue.labels ?? []).map((label) =>
      typeof label === "string" ? label : label.name,
    ),
    comments: issue.comments ?? 0,
  };
}

async function listReports(repo, headers) {
  const response = await fetch(
    `https://api.github.com/repos/${repo}/issues?labels=report&state=open&per_page=50&sort=created&direction=desc`,
    { headers },
  );
  if (!response.ok) return null;
  const items = await response.json();
  return (Array.isArray(items) ? items : [])
    .filter((issue) => !issue.pull_request)
    .map(summarise);
}

export default async function handler(request) {
  const repo = process.env.GITHUB_REPOSITORY || "ubaidull123/Kivora";
  const token =
    process.env.GITHUB_SUPPORT_TOKEN || process.env.GITHUB_RELEASE_TOKEN;

  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: { Allow: "GET, POST" } });
  }

  const admin = await requireAdmin(request);
  if (admin.error) return admin.error;

  if (!token) {
    return json({ message: "The GitHub token is not configured." }, 503);
  }
  const headers = githubHeaders(token);

  if (request.method === "GET") {
    const reports = await listReports(repo, headers);
    if (reports === null) {
      return json({ message: "Could not read the report queue." }, 502);
    }
    return json({ reports, admin: admin.email });
  }

  if (request.method !== "POST") {
    return json({ message: "Not found." }, 404);
  }

  const raw = await request.text();
  if (raw.length > MAX_ACTION_BODY) {
    return json({ message: "The request is too large." }, 413);
  }
  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    return json({ message: "The request could not be read." }, 400);
  }
  const number = Number(body?.number);
  const action = String(body?.action ?? "");
  if (!Number.isInteger(number) || number <= 0) {
    return json({ message: "A report number is required." }, 400);
  }
  if (!["approve", "dismiss", "duplicate"].includes(action)) {
    return json({ message: "Unknown action." }, 400);
  }

  const current = await fetch(`https://api.github.com/repos/${repo}/issues/${number}`, {
    headers,
  });
  if (!current.ok) {
    return json({ message: "That report no longer exists." }, 404);
  }
  const issue = await current.json();
  const labels = (issue.labels ?? []).map((label) =>
    typeof label === "string" ? label : label.name,
  );
  // Promoting or dismissing both take the item out of the queue.
  const remaining = labels.filter((label) => label !== "report");

  if (action === "duplicate") {
    const original = Number(body?.duplicate_of);
    if (!Number.isInteger(original) || original <= 0) {
      return json({ message: "Pick the issue this duplicates." }, 400);
    }
    await fetch(`https://api.github.com/repos/${repo}/issues/${number}/comments`, {
      method: "POST",
      headers,
      body: JSON.stringify({ body: `Duplicate of #${original}.` }),
    }).catch(() => null);
  }

  // Promoting keeps the item as a tracked issue; dismissing closes it.
  const update = await fetch(`https://api.github.com/repos/${repo}/issues/${number}`, {
    method: "PATCH",
    headers,
    body: JSON.stringify(
      action === "approve"
        ? { labels: remaining }
        : { labels: remaining, state: "closed", state_reason: "not_planned" },
    ),
  });
  if (!update.ok) {
    return json({ message: "GitHub could not update the report." }, 502);
  }

  return json({ ok: true, number, action });
}
