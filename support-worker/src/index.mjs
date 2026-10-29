const MAX_BODY_BYTES = 8_192;
const MAX_TITLE_CHARS = 120;
const MAX_DESCRIPTION_CHARS = 3_000;
const LOOPBACK_ORIGIN = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d{1,5})?$/i;
const TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify";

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

function validText(value, max) {
  return typeof value === "string" && value.trim().length > 0 && value.length <= max;
}

export async function handle(request, env) {
  const origin = request.headers.get("Origin") ?? "";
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

  if (request.method !== "POST" || new URL(request.url).pathname !== "/report") {
    return json({ message: "Not found." }, 404, origin);
  }

  const ip = request.headers.get("CF-Connecting-IP") ?? "unknown";
  const limit = await env.REPORT_LIMIT.limit({ key: ip });
  if (!limit.success) return json({ message: "Please wait before sending another report." }, 429, origin);

  const contentLength = Number(request.headers.get("Content-Length") ?? 0);
  if (contentLength > MAX_BODY_BYTES) return json({ message: "The report is too large." }, 413, origin);
  const bodyText = await request.text();
  if (new TextEncoder().encode(bodyText).byteLength > MAX_BODY_BYTES) {
    return json({ message: "The report is too large." }, 413, origin);
  }

  let body;
  try {
    body = JSON.parse(bodyText);
  } catch {
    return json({ message: "The report could not be read." }, 400, origin);
  }
  if (body === null || typeof body !== "object" || Array.isArray(body)) {
    return json({ message: "The report could not be read." }, 400, origin);
  }
  if (
    !validText(body.title, MAX_TITLE_CHARS) ||
    body.title.trim().length < 4 ||
    !validText(body.description, MAX_DESCRIPTION_CHARS) ||
    body.description.trim().length < 8 ||
    !validText(body.captcha_token, 2_048) ||
    typeof body.page !== "string" || body.page.length > 200 ||
    typeof body.error_type !== "string" || body.error_type.length > 80
  ) {
    return json({ message: "Add a short summary and description, then complete the security check." }, 400, origin);
  }

  if (!env.TURNSTILE_SECRET || !env.GITHUB_TOKEN || !env.GITHUB_REPOSITORY) {
    return json({ message: "Remote reporting is temporarily unavailable." }, 503, origin);
  }

  const challenge = new FormData();
  challenge.set("secret", env.TURNSTILE_SECRET);
  challenge.set("response", body.captcha_token);
  challenge.set("remoteip", ip);
  let challengeResult;
  try {
    const response = await fetch(TURNSTILE_VERIFY_URL, { method: "POST", body: challenge });
    if (!response.ok) return json({ message: "The security check could not be verified." }, 502, origin);
    challengeResult = await response.json();
  } catch {
    return json({ message: "The security check could not be verified." }, 502, origin);
  }
  if (!challengeResult.success || challengeResult.action !== "report_issue" || !LOOPBACK_ORIGIN.test(`http://${challengeResult.hostname}`)) {
    return json({ message: "The security check expired. Please try again." }, 400, origin);
  }

  const page = body.page.startsWith("/") ? body.page : "/";
  const errorType = body.error_type.replace(/[\r\n]/g, " ").trim() || "Error";
  const reporterName =
    typeof body.reporter_name === "string"
      ? body.reporter_name.replace(/[\r\n]/g, " ").trim().slice(0, 80)
      : "";
  const reporterEmail =
    typeof body.reporter_email === "string"
      ? body.reporter_email.trim().toLowerCase().slice(0, 254)
      : "";
  const isSuggestion = errorType.toLowerCase() === "suggestion";
  const issuePrefix = isSuggestion ? "[Suggestion]" : "[App bug]";
  const issueLabels = isSuggestion ? ["enhancement"] : ["bug"];
  const reportedBy = reporterEmail
    ? `${reporterName || "Kivora user"} <${reporterEmail}>`
    : reporterName || "Not signed in";
  const issueBody = [
    isSuggestion ? "## Suggestion" : "## What happened",
    body.description.trim(),
    "",
    "## App context",
    `- Page: ${page}`,
    `- Error type: ${errorType}`,
    `- Reported: ${new Date().toISOString()}`,
    `- Reported by: ${reportedBy}`,
    "",
    "Submitted from Kivora's in-app support report. No files, chat content, or API credentials were attached.",
  ].join("\n");

  let githubResponse;
  try {
    githubResponse = await fetch(`https://api.github.com/repos/${env.GITHUB_REPOSITORY}/issues`, {
      method: "POST",
      headers: {
        Accept: "application/vnd.github+json",
        Authorization: `Bearer ${env.GITHUB_TOKEN}`,
        "Content-Type": "application/json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Kivora-Support",
      },
      body: JSON.stringify({ title: `${issuePrefix} ${body.title.trim()}`, body: issueBody, labels: issueLabels }),
    });
  } catch {
    return json({ message: "GitHub could not be reached. The report was not created." }, 502, origin);
  }
  if (!githubResponse.ok) {
    return json({ message: "GitHub could not create the issue. The report was not created." }, 502, origin);
  }
  const issue = await githubResponse.json();
  if (!Number.isInteger(issue.number)) {
    return json({ message: "GitHub returned an invalid response. The report may not have been created." }, 502, origin);
  }
  return json({ issue_number: issue.number }, 201, origin);
}

export default {
  fetch(request, env) {
    return handle(request, env);
  },
};
