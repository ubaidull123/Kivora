export type SupportReportKind = "issue" | "suggestion" | "crash";

/** Who is reporting, so a maintainer can follow up. */
export interface SupportReporter {
  name: string;
  email: string;
}

export interface SupportReportPayload {
  kind?: SupportReportKind;
  title: string;
  description: string;
  page: string;
  errorType: string;
  captchaToken: string;
  reporter: SupportReporter;
}

export interface SupportReportResult {
  issueNumber: number;
  mode: "remote" | "local";
}

const GITHUB_NEW_ISSUE = "https://github.com/ubaidull123/Kivora/issues/new";

/**
 * Where reports go. The packaged app ships with the hosted endpoint so a
 * report becomes an issue without the user leaving Kivora; a source checkout
 * keeps the local-only behaviour unless it is pointed somewhere explicitly.
 */
export function supportEndpoint(): string {
  const configured = import.meta.env.VITE_SUPPORT_API_URL?.trim();
  // A configured endpoint is the Cloudflare worker, whose route is /report.
  if (configured) return `${configured.replace(/\/$/, "")}/report`;
  return import.meta.env.PROD
    ? "https://kivora.ubaidullahsaeed.me/api/support/report"
    : "";
}

/** A prefilled GitHub issue, used when remote reporting is not configured. */
export function githubIssueDraftUrl(payload: {
  kind: SupportReportKind;
  title: string;
  description: string;
  page: string;
  errorType: string;
}): string {
  const isSuggestion = payload.kind === "suggestion";
  const params = new URLSearchParams({
    title: `${isSuggestion ? "[Suggestion]" : "[App bug]"} ${payload.title}`,
    body: [
      isSuggestion ? "## Suggestion" : "## What happened",
      payload.description,
      "",
      "## App context",
      `- Page: ${payload.page}`,
      `- Error type: ${payload.errorType}`,
      "",
      "Submitted from Kivora's in-app support report.",
    ].join("\n"),
    labels: isSuggestion ? "enhancement" : "bug",
  });
  return `${GITHUB_NEW_ISSUE}?${params.toString()}`;
}

export async function submitSupportReport(
  payload: SupportReportPayload,
): Promise<SupportReportResult> {
  const endpoint = supportEndpoint();

  if (endpoint) {
    // A report must never be lost because the hosted service is down: a failed
    // send falls through to the local copy below.
    const sent = await sendRemote(endpoint, payload).catch(() => null);
    if (sent) return sent;
  }

  return saveLocal(payload);
}

async function sendRemote(
  endpoint: string,
  payload: SupportReportPayload,
): Promise<SupportReportResult> {
  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: payload.title,
      description: payload.description,
      page: payload.page,
      error_type:
        payload.kind === "suggestion" ? "Suggestion" : payload.errorType,
      captcha_token: payload.captchaToken,
      reporter_name: payload.reporter.name,
      reporter_email: payload.reporter.email,
    }),
  });

  const data = (await response.json().catch(() => ({}))) as {
    issue_number?: number;
  };
  if (!response.ok || !data.issue_number) {
    throw new Error("The hosted service did not accept the report.");
  }
  return { issueNumber: data.issue_number, mode: "remote" };
}

async function saveLocal(
  payload: SupportReportPayload,
): Promise<SupportReportResult> {
  // The local server records the report and, when it happens to hold a GitHub
  // token, opens the issue itself.
  let localResp: Response;
  try {
    localResp = await fetch("/api/support/report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        kind: payload.kind ?? "issue",
        title: payload.title,
        description: payload.description,
        page: payload.page,
        error_type:
          payload.kind === "suggestion" ? "Suggestion" : payload.errorType,
        reporter_name: payload.reporter.name,
        reporter_email: payload.reporter.email,
      }),
    });
  } catch {
    throw new Error("Could not save the report. Try again in a moment.");
  }

  const localData = (await localResp.json().catch(() => ({}))) as {
    report_id?: number;
    github_issue_number?: number | null;
    detail?: string | { message?: string };
  };
  if (!localResp.ok || !localData.report_id) {
    const msg =
      typeof localData.detail === "string"
        ? localData.detail
        : localData.detail?.message;
    throw new Error(msg ?? "The report could not be saved. Try again.");
  }
  return {
    issueNumber: localData.github_issue_number ?? localData.report_id,
    mode: localData.github_issue_number ? "remote" : "local",
  };
}
