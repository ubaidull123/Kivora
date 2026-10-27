import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";

import chatHandler from "../api/v1/chat/completions.js";
import sessionHandler from "../api/v1/starter/session.js";
import {
  STARTER_TOKEN_PREFIX,
  signStarterToken,
  verifyStarterToken,
} from "../lib/starter.js";

const SECRET = "test-starter-secret";
const USER_ID = "user_test1234";
const NOW = Math.floor(Date.now() / 1000);

function b64url(value) {
  return Buffer.from(JSON.stringify(value)).toString("base64url");
}

function fakeJwt(payload) {
  return `${b64url({ alg: "RS256", typ: "JWT" })}.${b64url(payload)}.signature`;
}

function sessionRequest(body = null, token = null) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  return new Request("https://kivora.test/api/v1/chat/completions", {
    method: "POST",
    headers,
    body: JSON.stringify(body ?? {}),
  });
}

function clerkResponse(url, { createdAt = Date.now(), verified = true } = {}) {
  if (url.endsWith("/sessions/sess_test")) {
    return {
      id: "sess_test",
      user_id: USER_ID,
      status: "active",
    };
  }
  if (url.endsWith(`/users/${USER_ID}`)) {
    return {
      id: USER_ID,
      primary_email_address_id: "idn_primary",
      email_addresses: [
        {
          id: "idn_primary",
          email_address: "Student@University.edu",
          verification: { status: verified ? "verified" : "unverified" },
        },
      ],
      created_at: createdAt,
    };
  }
  return null;
}

async function withFetch(handler, run) {
  const original = globalThis.fetch;
  globalThis.fetch = handler;
  try {
    return await run();
  } finally {
    globalThis.fetch = original;
  }
}

function installClerkFetch(options = {}, extra = null) {
  return async (input) => {
    const url = typeof input === "string" ? input : input.url;
    if (url.startsWith("https://api.clerk.com/")) {
      const payload = clerkResponse(url, options);
      return payload
        ? new Response(JSON.stringify(payload), { status: 200 })
        : new Response("{}", { status: 404 });
    }
    if (url.startsWith("https://openrouter.ai/")) {
      return new Response(JSON.stringify({ choices: [] }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (extra) return extra(url);
    throw new Error(`unexpected fetch ${url}`);
  };
}

function installKv(handler) {
  process.env.KV_REST_API_URL = "https://kv.test";
  process.env.KV_REST_API_TOKEN = "kv-token";
  return installClerkFetch({}, async (url) => {
    if (!url.startsWith("https://kv.test/")) {
      throw new Error(`unexpected fetch ${url}`);
    }
    const body = await handler(url);
    return new Response(JSON.stringify(body), { status: 200 });
  });
}

beforeEach(() => {
  process.env.KIVORA_STARTER_SECRET = SECRET;
  process.env.CLERK_SECRET_KEY = "sk_test_clerk";
  process.env.OPENROUTER_FREE_API_KEY = "sk-or-test";
  delete process.env.KV_REST_API_URL;
  delete process.env.KV_REST_API_TOKEN;
  delete process.env.UPSTASH_REDIS_REST_URL;
  delete process.env.UPSTASH_REDIS_REST_TOKEN;
});

afterEach(() => {
  delete process.env.KIVORA_STARTER_SECRET;
  delete process.env.CLERK_SECRET_KEY;
  delete process.env.OPENROUTER_FREE_API_KEY;
  delete process.env.KV_REST_API_URL;
  delete process.env.KV_REST_API_TOKEN;
});

describe("starter tokens", () => {
  it("round-trips a signed token", async () => {
    const token = await signStarterToken(
      { userId: USER_ID, startedAt: NOW, expiresAt: NOW + 60 },
      SECRET
    );
    assert.ok(token.startsWith(STARTER_TOKEN_PREFIX));
    const claims = await verifyStarterToken(token, SECRET);
    assert.deepEqual(claims, {
      userId: USER_ID,
      startedAt: NOW,
      expiresAt: NOW + 60,
    });
  });

  it("rejects a tampered payload", async () => {
    const token = await signStarterToken(
      { userId: USER_ID, startedAt: NOW, expiresAt: NOW + 60 },
      SECRET
    );
    const [payload, signature] = token.slice(STARTER_TOKEN_PREFIX.length).split(".");
    const decoded = JSON.parse(Buffer.from(payload, "base64url").toString());
    decoded.e = decoded.e + 3_600;
    const forged = `${STARTER_TOKEN_PREFIX}${Buffer.from(
      JSON.stringify(decoded)
    ).toString("base64url")}.${signature}`;
    assert.equal(await verifyStarterToken(forged, SECRET), null);
  });

  it("rejects the retired unsigned token format", async () => {
    assert.equal(
      await verifyStarterToken(`kivora_starter_v1:${USER_ID}:${NOW}:x`, SECRET),
      null
    );
  });
});

describe("POST /api/v1/starter/session", () => {
  it("fails closed when the service is not configured", async () => {
    delete process.env.KIVORA_STARTER_SECRET;
    const response = await sessionHandler(
      new Request("https://kivora.test/api/v1/starter/session", {
        method: "POST",
      })
    );
    assert.equal(response.status, 503);
  });

  it("rejects a token with no Clerk session id", async () => {
    const response = await withFetch(installClerkFetch(), () =>
      sessionHandler(
        new Request("https://kivora.test/api/v1/starter/session", {
          method: "POST",
          headers: { Authorization: `Bearer ${fakeJwt({ sub: USER_ID })}` },
        })
      )
    );
    assert.equal(response.status, 401);
  });

  it("mints a 7-day token after Clerk confirms the session", async () => {
    const response = await withFetch(installClerkFetch(), () =>
      sessionHandler(
        new Request("https://kivora.test/api/v1/starter/session", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${fakeJwt({
              sid: "sess_test",
              sub: USER_ID,
            })}`,
          },
        })
      )
    );
    assert.equal(response.status, 200);
    const body = await response.json();
    assert.equal(body.user_id, USER_ID);
    assert.equal(body.email, "student@university.edu");
    assert.equal(body.trial_days_remaining, 7);
    const claims = await verifyStarterToken(body.token, SECRET);
    assert.equal(claims.userId, USER_ID);
    assert.equal(claims.expiresAt - claims.startedAt, 7 * 86400);
  });

  it("refuses an unverified email", async () => {
    const response = await withFetch(
      installClerkFetch({ verified: false }),
      () =>
        sessionHandler(
          new Request("https://kivora.test/api/v1/starter/session", {
            method: "POST",
            headers: {
              Authorization: `Bearer ${fakeJwt({
                sid: "sess_test",
                sub: USER_ID,
              })}`,
            },
          })
        )
    );
    assert.equal(response.status, 403);
    assert.match((await response.json()).error.message, /Verify your email/);
  });

  it("refuses an account whose trial has ended", async () => {
    const response = await withFetch(
      installClerkFetch({ createdAt: Date.now() - 8 * 86_400_000 }),
      () =>
        sessionHandler(
          new Request("https://kivora.test/api/v1/starter/session", {
            method: "POST",
            headers: {
              Authorization: `Bearer ${fakeJwt({
                sid: "sess_test",
                sub: USER_ID,
              })}`,
            },
          })
        )
    );
    assert.equal(response.status, 403);
    assert.match((await response.json()).error.message, /has ended/);
  });

  it("keeps the first activation date even when the account is older", async () => {
    const firstSeen = NOW - 3 * 86400;
    const fetchImpl = installKv(async (url) => {
      if (url.endsWith("/pipeline")) return [{ result: null }, { result: String(firstSeen) }];
      throw new Error(`unexpected ${url}`);
    });
    const response = await withFetch(fetchImpl, () =>
      sessionHandler(
        new Request("https://kivora.test/api/v1/starter/session", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${fakeJwt({
              sid: "sess_test",
              sub: USER_ID,
            })}`,
          },
        })
      )
    );
    assert.equal(response.status, 200);
    const body = await response.json();
    assert.equal(body.trial_started_at, firstSeen);
    assert.equal(body.trial_days_remaining, 4);
  });
});

describe("POST /api/v1/chat/completions", () => {
  async function mint(expiresIn = 3600) {
    const now = Math.floor(Date.now() / 1000);
    return signStarterToken(
      {
        userId: USER_ID,
        startedAt: now - 600,
        expiresAt: now + expiresIn,
      },
      SECRET
    );
  }

  it("rejects a forged or legacy token", async () => {
    const forged = `kivora_starter_v2.${b64url({ u: USER_ID, s: NOW, e: NOW + 9e6 })}.nope`;
    for (const token of [forged, `kivora_starter_v1:${USER_ID}:${NOW}:x`]) {
      const response = await chatHandler(
        sessionRequest({ model: "openrouter/free", messages: [] }, token)
      );
      assert.equal(response.status, 401);
    }
  });

  it("rejects an expired token", async () => {
    const token = await mint(-60);
    const response = await chatHandler(
      sessionRequest({ model: "openrouter/free", messages: [] }, token)
    );
    assert.equal(response.status, 403);
  });

  it("rejects a paid model", async () => {
    const token = await mint();
    const response = await chatHandler(
      sessionRequest({ model: "openai/gpt-4.1", messages: [] }, token)
    );
    assert.equal(response.status, 403);
  });

  it("forwards only whitelisted fields and clamps max_tokens", async () => {
    const token = await mint();
    let upstreamBody = null;
    const fetchImpl = installClerkFetch({}, async (url) => {
      if (url.startsWith("https://openrouter.ai/")) return null;
      throw new Error(`unexpected ${url}`);
    });
    const response = await withFetch(
      async (input, init) => {
        const url = typeof input === "string" ? input : input.url;
        if (url.startsWith("https://openrouter.ai/")) {
          upstreamBody = JSON.parse(init.body);
          return new Response(JSON.stringify({ choices: [] }), {
            status: 200,
            headers: { "content-type": "application/json" },
          });
        }
        return fetchImpl(input, init);
      },
      () =>
        chatHandler(
          sessionRequest(
            {
              model: "openrouter/free",
              messages: [{ role: "user", content: "hi" }],
              max_tokens: 999_999,
              provider: { order: ["openai"] },
              transforms: ["middle-out"],
              plugins: [{ id: "web" }],
            },
            token
          )
        )
    );
    assert.equal(response.status, 200);
    assert.deepEqual(upstreamBody, {
      model: "openrouter/free",
      messages: [{ role: "user", content: "hi" }],
      max_tokens: 4096,
    });
  });

  it("enforces the per-user rate limit", async () => {
    const token = await mint();
    const fetchImpl = installKv(async (url) => {
      if (url.endsWith("/pipeline")) {
        return [
          { result: 999 },
          { result: 1 },
          { result: 1 },
          { result: 1 },
          { result: 1 },
          { result: 1 },
        ];
      }
      throw new Error(`unexpected ${url}`);
    });
    const response = await withFetch(fetchImpl, () =>
      chatHandler(
        sessionRequest(
          { model: "openrouter/free", messages: [{ role: "user", content: "hi" }] },
          token
        )
      )
    );
    assert.equal(response.status, 429);
    assert.equal(response.headers.get("retry-after"), "60");
  });

  it("accepts a token minted by the session endpoint", async () => {
    const clerkFetch = installClerkFetch();
    const fetchImpl = async (input, init) => {
      const url = typeof input === "string" ? input : input.url;
      if (url.startsWith("https://openrouter.ai/")) {
        return new Response(JSON.stringify({ choices: [] }), {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }
      return clerkFetch(input, init);
    };

    const minted = await withFetch(fetchImpl, () =>
      sessionHandler(
        new Request("https://kivora.test/api/v1/starter/session", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${fakeJwt({ sid: "sess_test", sub: USER_ID })}`,
          },
        })
      )
    );
    const { token } = await minted.json();

    const response = await withFetch(fetchImpl, () =>
      chatHandler(
        sessionRequest(
          { model: "google/gemma-4-31b-it:free", messages: [{ role: "user", content: "hi" }] },
          token
        )
      )
    );
    assert.equal(response.status, 200);
  });

  it("rejects an oversized body", async () => {
    const token = await mint();
    const response = await chatHandler(
      sessionRequest(
        {
          model: "openrouter/free",
          messages: [{ role: "user", content: "x".repeat(300 * 1024) }],
        },
        token
      )
    );
    assert.equal(response.status, 413);
  });
});
