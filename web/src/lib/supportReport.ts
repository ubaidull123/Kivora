export interface SupportReportPayload {
  title: string;
  description: string;
  page: string;
  errorType: string;
  captchaToken: string;
}

export async function submitSupportReport(
  payload: SupportReportPayload,
): Promise<{ issueNumber: number }> {
  const endpoint = import.meta.env.VITE_SUPPORT_API_URL?.trim();
  if (!endpoint) {
    throw new Error("Issue reporting has not been configured yet.");
  }

  let response: Response;
  try {
    response = await fetch(`${endpoint.replace(/\/$/, "")}/report`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: payload.title,
        description: payload.description,
        page: payload.page,
        error_type: payload.errorType,
        captcha_token: payload.captchaToken,
      }),
    });
  } catch {
    throw new Error("Could not reach Kivora support. Try again in a moment.");
  }

  const data = (await response.json().catch(() => ({}))) as {
    issue_number?: number;
    message?: string;
  };
  if (!response.ok || !data.issue_number) {
    throw new Error(data.message ?? "The issue could not be created. Try again.");
  }
  return { issueNumber: data.issue_number };
}
