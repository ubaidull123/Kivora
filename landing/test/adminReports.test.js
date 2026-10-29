import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";

import adminHandler from "../api/admin/reports.js";

const ORIGINAL_ENV = { ...process.env };
const ORIGINAL_FETCH = globalThis.fetch;

// A token whose payload says nothing trustworthy; the handler must ask Clerk.
const TOKEN = `x.${Buffer.from(
  JSON.stringify({ sid: "sess_admin", sub: "user_admin" }),
).toString("base64url")}.y`;

function call({ method = "GET", token = TOKEN, body } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  return new Request("https://kivora.test/api/admin/reports", {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

/** Clerk + GitHub, stubbed per test. */
function stubBackend({ email = "admin@example.com", verified = true, actionStatus = 200 } = {}) {
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    const target = String(url);
    calls.push({ target, init });
    if (target.includes("/v1/sessions/")) {
      return new Response(JSON.stringify({ user_id: "user_admin", status: "active" }), { status: 200 });
    }
    if (target.includes("/v1/users/")) {
      return new Response(
        JSON.stringify({
          id: "user_admin",
          primary_email_address_id: "idn_1",
          email_addresses: [
            { id: "idn_1", email_address: email, verification: { status: verified ? "verified" : "unverified" } },
          ],
        }),
        { status: 200 },
      );
    }
    if (target.includes("/issues?labels=report")) {
      return new Response(
        JSON.stringify([
          { number: 5, title: "[App bug] Crash", body: "Reported by: Ada <ada@example.com>", labels: [{ name: "report" }, { name: "bug" }], created_at: "2026-01-01T00:00:00Z", html_url: "https://x/5", comments: 0 },
          { number: 6, title: "[App bug] Crash", body: "", labels: ["report"], created_at: "2026-01-01T00:00:00Z", html_url: "https://x/6", comments: 0, pull_request: { url: "x" } },
        ]),
        { status: 200 },
      );
    }
    if (target.endsWith("/issues/5") && (init.method ?? "GET") === "GET") {
      return new Response(JSON.stringify({ number: 5, labels: [{ name: "report" }, { name: "bug" }] }), { status: 200 });
    }
    if (target.endsWith("/issues/5") && init.method === "PATCH") {
      return new Response(JSON.stringify({ number: 5 }), { status: actionStatus });
    }
    return new Response("{}", { status: 404 });
  };
  return calls;
}

beforeEach(() => {
  process.env = { ...ORIGINAL_ENV };
  process.env.CLERK_SECRET_KEY = "sk_test";
  process.env.GITHUB_RELEASE_TOKEN = "gh";
  process.env.KIVORA_ADMIN_EMAILS = "admin@example.com, other@example.com";
});

afterEach(() => {
  process.env = { ...ORIGINAL_ENV };
  globalThis.fetch = ORIGINAL_FETCH;
});

describe("admin report queue", () => {
  it("refuses an anonymous caller", async () => {
    stubBackend();
    const res = await adminHandler(call({ token: "" }));
    assert.equal(res.status, 401);
  });

  it("refuses a signed-in non-admin", async () => {
    stubBackend({ email: "someone@example.com" });
    const res = await adminHandler(call());
    assert.equal(res.status, 403);
  });

  it("refuses an unverified address even if it is listed", async () => {
    stubBackend({ verified: false });
    const res = await adminHandler(call());
    assert.equal(res.status, 403);
  });

  it("says so when no admins are configured", async () => {
    delete process.env.KIVORA_ADMIN_EMAILS;
    stubBackend();
    const res = await adminHandler(call());
    assert.equal(res.status, 503);
  });

  it("lists only open reports, skipping pull requests", async () => {
    stubBackend();
    const res = await adminHandler(call());
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.deepEqual(data.reports.map((r) => r.number), [5]);
    assert.equal(data.admin, "admin@example.com");
  });

  it("promoting takes the report out of the queue", async () => {
    const calls = stubBackend();
    const res = await adminHandler(call({ method: "POST", body: { number: 5, action: "approve" } }));
    assert.equal(res.status, 200);
    const patch = calls.find((c) => c.init.method === "PATCH");
    assert.deepEqual(JSON.parse(patch.init.body), { labels: ["bug"] });
  });

  it("dismissing closes it as not planned", async () => {
    const calls = stubBackend();
    const res = await adminHandler(call({ method: "POST", body: { number: 5, action: "dismiss" } }));
    assert.equal(res.status, 200);
    const patch = calls.find((c) => c.init.method === "PATCH");
    assert.deepEqual(JSON.parse(patch.init.body), {
      labels: ["bug"],
      state: "closed",
      state_reason: "not_planned",
    });
  });

  it("rejects an unknown action", async () => {
    stubBackend();
    const res = await adminHandler(call({ method: "POST", body: { number: 5, action: "nuke" } }));
    assert.equal(res.status, 400);
  });
});
