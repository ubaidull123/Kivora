import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";

import reportHandler from "../api/support/report.js";

const ORIGINAL_ENV = { ...process.env };
const ORIGINAL_FETCH = globalThis.fetch;
const APP_ORIGIN = "http://127.0.0.1:4317";

let ipCounter = 0;
function nextIp() {
  ipCounter += 1;
  return `203.0.113.${ipCounter}`;
}

function reportRequest(
  body,
  { origin = APP_ORIGIN, method = "POST", ip = nextIp() } = {},
) {
  const headers = { "Content-Type": "application/json", "x-forwarded-for": ip };
  if (origin) headers.Origin = origin;
  return new Request("https://kivora.test/api/support/report", {
    method,
    headers,
    body: method === "POST" ? JSON.stringify(body) : undefined,
  });
}

const validReport = {
  title: "Quiz button did not open",
  description: "Clicking Quiz on the course page did nothing at all.",
  page: "/courses/1",
  error_type: "UserReport",
  reporter_name: "Ada Student",
  reporter_email: "ada@example.com",
};

function stubGithub({ status = 201, number = 42, duplicates = [] } = {}) {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url, init });
    // The duplicate check searches open reports first.
    if (String(url).includes("/search/issues")) {
      return new Response(JSON.stringify({ items: duplicates }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (String(url).includes("/comments")) {
      return new Response(JSON.stringify({ id: 1 }), {
        status: 201,
        headers: { "content-type": "application/json" },
      });
    }
    if (status >= 400) return new Response("{}", { status });
    return new Response(JSON.stringify({ number, html_url: "https://github.com/x/42" }), {
      status,
      headers: { "content-type": "application/json" },
    });
  };
  return calls;
}

beforeEach(() => {
  process.env = { ...ORIGINAL_ENV };
  process.env.GITHUB_RELEASE_TOKEN = "gh-token";
  delete process.env.GITHUB_SUPPORT_TOKEN;
  delete process.env.TURNSTILE_SECRET;
});

afterEach(() => {
  process.env = { ...ORIGINAL_ENV };
  globalThis.fetch = ORIGINAL_FETCH;
});

function createCall(calls) {
  const call = calls.find(
    (c) => String(c.url).endsWith("/issues") && c.init?.method === "POST",
  );
  assert.ok(call, "expected a create-issue call");
  return JSON.parse(call.init.body);
}

describe("POST /api/support/report", () => {
  it("creates an issue carrying the reporter for reference", async () => {
    const calls = stubGithub();
    const res = await reportHandler(reportRequest(validReport));
    assert.equal(res.status, 201);
    assert.equal((await res.json()).issue_number, 42);

    const sent = createCall(calls);
    assert.match(sent.title, /^\[App bug\] Quiz button did not open/);
    assert.match(sent.body, /Reported by: Ada Student <ada@example\.com>/);
    assert.match(sent.body, /Page: \/courses\/1/);
    // Everything starts in the review queue, not as a tracked issue.
    assert.deepEqual(sent.labels, ["report", "bug"]);
  });

  it("labels a suggestion and keeps it in the same pipeline", async () => {
    const calls = stubGithub();
    const res = await reportHandler(
      reportRequest({ ...validReport, error_type: "Suggestion" }),
    );
    assert.equal(res.status, 201);
    const sent = createCall(calls);
    assert.match(sent.title, /^\[Suggestion\]/);
    assert.deepEqual(sent.labels, ["report", "enhancement"]);
  });

  it("stays anonymous when no email is supplied", async () => {
    const calls = stubGithub();
    await reportHandler(
      reportRequest({ ...validReport, reporter_name: "", reporter_email: "" }),
    );
    assert.match(createCall(calls).body, /Reported by: Not signed in/);
  });

  it("refuses a web page that is not the local app", async () => {
    const calls = stubGithub();
    const res = await reportHandler(
      reportRequest(validReport, { origin: "https://evil.example" }),
    );
    assert.equal(res.status, 403);
    assert.equal(calls.length, 0);
  });

  it("refuses a request with no origin at all", async () => {
    const res = await reportHandler(reportRequest(validReport, { origin: "" }));
    assert.equal(res.status, 403);
  });

  it("rejects an empty summary before calling GitHub", async () => {
    const calls = stubGithub();
    const res = await reportHandler(reportRequest({ ...validReport, title: "ab" }));
    assert.equal(res.status, 400);
    assert.equal(calls.length, 0);
  });

  it("answers OPTIONS for the preflight", async () => {
    const res = await reportHandler(reportRequest(null, { method: "OPTIONS" }));
    assert.equal(res.status, 204);
    assert.equal(res.headers.get("Access-Control-Allow-Origin"), APP_ORIGIN);
  });

  it("reports a failure instead of pretending success", async () => {
    stubGithub({ status: 500 });
    const res = await reportHandler(reportRequest(validReport));
    assert.equal(res.status, 502);
    assert.match((await res.json()).message, /could not be created/);
  });

  it("says so when the server has no token", async () => {
    delete process.env.GITHUB_RELEASE_TOKEN;
    const res = await reportHandler(reportRequest(validReport));
    assert.equal(res.status, 503);
  });

  it("requires a captcha only when Turnstile is configured", async () => {
    process.env.TURNSTILE_SECRET = "secret";
    const res = await reportHandler(reportRequest(validReport));
    assert.equal(res.status, 400);
    assert.match((await res.json()).message, /security check/);
  });

  it("folds an identical report into the open one", async () => {
    const calls = stubGithub({
      duplicates: [{ number: 7, title: "[App bug] Quiz button did not open" }],
    });
    const res = await reportHandler(reportRequest(validReport));
    assert.equal(res.status, 200);
    assert.deepEqual(await res.json(), { issue_number: 7, duplicate: true });
    // A comment, never a second issue.
    assert.ok(calls.some((c) => String(c.url).includes("/issues/7/comments")));
    assert.equal(calls.filter((c) => String(c.url).endsWith("/issues") && c.init?.method === "POST").length, 0);
  });

  it("throttles a burst from one address", async () => {
    stubGithub();
    const ip = nextIp();
    const statuses = [];
    for (let i = 0; i < 7; i += 1) {
      const res = await reportHandler(reportRequest(validReport, { ip }));
      statuses.push(res.status);
    }
    assert.equal(statuses.filter((s) => s === 201).length, 5);
    assert.equal(statuses.at(-1), 429);
  });
});
