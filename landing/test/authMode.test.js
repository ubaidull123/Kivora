import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { authHashMode, resolveAuthMode } from "../src/authMode.ts";

describe("authHashMode", () => {
  it("maps the tab hashes to their component", () => {
    assert.equal(authHashMode("#signup"), "signup");
    assert.equal(authHashMode("#signin"), "signin");
    assert.equal(authHashMode("#signup/"), "signup");
  });

  it("ignores Clerk's own routing hashes", () => {
    // Clerk moves to #/verify-email-address while a sign-up waits for its
    // code. Reporting a mode here would unmount that sign-up.
    for (const hash of [
      "#/verify-email-address",
      "#/continue",
      "#/sso-callback",
      "#/factor-one",
      "",
    ]) {
      assert.equal(authHashMode(hash), null, hash);
    }
  });
});

describe("resolveAuthMode", () => {
  const base = { hash: "", requested: null, stored: null };

  it("defaults to sign-in for a bare visit", () => {
    assert.equal(resolveAuthMode(base), "signin");
  });

  it("honours the wizard's explicit request", () => {
    assert.equal(
      resolveAuthMode({ ...base, requested: "signup" }),
      "signup",
    );
  });

  it("keeps the stored choice across a reload of Clerk's routes", () => {
    // Reloading on #/verify-email-address must not fall back to sign-in.
    assert.equal(
      resolveAuthMode({
        hash: "#/verify-email-address",
        requested: null,
        stored: "signup",
      }),
      "signup",
    );
  });

  it("lets an explicit tab click win over everything else", () => {
    assert.equal(
      resolveAuthMode({
        hash: "#signin",
        requested: "signup",
        stored: "signup",
      }),
      "signin",
    );
  });

  it("ignores junk in the query string and storage", () => {
    assert.equal(
      resolveAuthMode({ hash: "", requested: "reset", stored: "admin" }),
      "signin",
    );
  });
});
