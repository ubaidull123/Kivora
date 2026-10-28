export type SupportReportKind = "issue" | "suggestion" | "crash";

export interface SupportReportPayload {
  kind?: SupportReportKind;
  title: string;
  description: string;
  page: string;
  errorType: string;
  captchaToken: string;
}

export interface SupportReportResult {
  issueNumber: number;
  mode: "remote" | "local";
}

const GITHUB_NEW_ISSUE = "https://github.com/ubaidull123/Kivora/issues/new";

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
  const endpoint = import.meta.env.VITE_SUPPORT_API_URL?.trim();
  const siteKey = import.meta.env.VITE_TURNSTILE_SITE_KEY?.trim();

  if (endpoint && siteKey) {
    let response: Response;
    try {
      response = await fetch(`${endpoint.replace(/\/$/, "")}/report`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: payload.title,
          description: payload.description,
          page: payload.page,
          error_type:
            payload.kind === "suggestion" ? "Suggestion" : payload.errorType,
          captcha_token: payload.captchaToken,
        }),
      });
    } catch {
      throw new Error(
        "Could not reach Kivora support. Try again in a moment.",
      );
    }

    const data = (await response.json().catch(() => ({}))) as {
      issue_number?: number;
      message?: string;
    };
    if (!response.ok || !data.issue_number) {
      throw new Error(
        data.message ?? "The issue could not be created. Try again.",
      );
    }
    return { issueNumber: data.issue_number, mode: "remote" };
  }

  // Fallback to local backend persistence when remote Turnstile/Worker is not configured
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
