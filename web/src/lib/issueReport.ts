const repository = "https://github.com/ubaidull123/Kivora/issues/new";

export function issueReportUrl({
  title,
  path,
  errorType,
}: {
  title?: string;
  path?: string;
  errorType?: string;
} = {}): string {
  const params = new URLSearchParams();
  params.set("title", title ?? "Kivora bug report");
  params.set("labels", "bug");
  const details = [
    "## What happened?",
    "Describe what you were doing and what went wrong.",
    "",
    "## Steps to reproduce",
    "1. ",
    "",
    "## App details",
    path ? `- Page: ${path}` : null,
    errorType ? `- App error type: ${errorType}` : null,
    `- Reported: ${new Date().toISOString()}`,
    "",
    "No course files, chat content, API keys, or personal data are included.",
  ].filter((line): line is string => line !== null);
  params.set("body", details.join("\n"));
  return `${repository}?${params.toString()}`;
}
