import assert from "node:assert/strict";
import { after, test } from "node:test";
import { handle } from "./index.mjs";

const originalFetch = globalThis.fetch;
after(() => {
  globalThis.fetch = originalFetch;
});

const env = {
  GITHUB_REPOSITORY: "ubaidull123/Kivora",
  GITHUB_TOKEN: "server-only-test-token",
  TURNSTILE_SECRET: "server-only-test-secret",
  REPORT_LIMIT: { limit: async () => ({ success: true }) },
};

function request(body, origin = "http://127.0.0.1:4317") {
  return new Request("https://support.example/report", {
    method: "POST",
    headers: {
      Origin: origin,
      "CF-Connecting-IP": "192.0.2.10",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
}

test("rejects origins outside the local Kivora app", async () => {
  const response = await handle(request({}, "https://attacker.example"), env);
  assert.equal(response.status, 403);
});

test("rejects malformed user report content before calling external services", async () => {
  let called = false;
  globalThis.fetch = async () => {
    called = true;
    return new Response("{}", { status: 200 });
  };
  const response = await handle(request(null), env);
  assert.equal(response.status, 400);
  assert.equal(called, false);
});

test("verifies the challenge and creates a GitHub issue without exposing the issue URL", async () => {
  const outbound = [];
  globalThis.fetch = async (url, init) => {
    outbound.push({ url: String(url), init });
    if (String(url).includes("siteverify")) {
      return Response.json({ success: true, action: "report_issue", hostname: "127.0.0.1" });
    }
    return Response.json({ number: 42, html_url: "https://github.com/ubaidull123/Kivora/issues/42" }, { status: 201 });
  };
  const response = await handle(request({
    title: "Button crashes",
    description: "Clicking the quiz button crashes the app.",
    page: "/assistant",
    error_type: "TypeError",
    captcha_token: "verified-token",
  }), env);
  assert.equal(response.status, 201);
  assert.deepEqual(await response.json(), { issue_number: 42 });
  assert.equal(outbound.length, 2);
  assert.match(outbound[1].url, /api\.github\.com\/repos\/ubaidull123\/Kivora\/issues$/);
  assert.equal(outbound[1].init.headers.Authorization, "Bearer server-only-test-token");
  const issuePayload = JSON.parse(outbound[1].init.body);
  assert.equal(issuePayload.title, "[App bug] Button crashes");
  assert.match(issuePayload.body, /Clicking the quiz button crashes the app\./);
  assert.doesNotMatch(issuePayload.body, /verified-token|server-only-test-secret/);
});
