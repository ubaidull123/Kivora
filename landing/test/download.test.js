import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";

import downloadHandler from "../api/download.js";

const ORIGINAL_ENV = { ...process.env };
const ORIGINAL_FETCH = globalThis.fetch;

describe("GET /api/download", () => {
  beforeEach(() => {
    process.env = { ...ORIGINAL_ENV };
    delete process.env.GITHUB_RELEASE_TOKEN;
    delete process.env.GITHUB_TOKEN;
    delete process.env.GH_TOKEN;
  });

  afterEach(() => {
    process.env = { ...ORIGINAL_ENV };
    globalThis.fetch = ORIGINAL_FETCH;
  });

  for (const token of ["", "expired"]) {
    it(`downloads public releases with ${token || "no"} credentials`, async () => {
      process.env.GITHUB_RELEASE_TOKEN = token;
      const link = "https://github.com/ubaidull123/Kivora/releases/download/v2.0.1/Kivora-Setup-2.0.1.exe";
      globalThis.fetch = async (_, { headers }) => headers.Authorization
        ? new Response(null, { status: 401 })
        : Response.json({ assets: [{ name: "Kivora-Setup-2.0.1.exe", browser_download_url: link }] });
      const res = await downloadHandler(new Request("https://kivora.test/download/windows"));
      assert.equal(res.headers.get("location"), link);
    });
  }

  it("returns 302 redirecting to storage CDN for Windows setup exe", async () => {
    process.env.GITHUB_RELEASE_TOKEN = "fake_test_token";

    globalThis.fetch = async (url, options = {}) => {
      const urlStr = String(url);
      if (urlStr.endsWith("/releases/latest")) {
        return new Response(
          JSON.stringify({
            tag_name: "v0.1.1",
            name: "v0.1.1",
            assets: [
              {
                id: 12345,
                name: "Kivora-Setup-0.1.1.exe",
                size: 67117986,
              },
              {
                id: 67890,
                name: "kivora-cli.whl",
                size: 15742625,
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (urlStr.includes("/releases/assets/12345")) {
        return new Response(null, {
          status: 302,
          headers: {
            location:
              "https://release-assets.githubusercontent.com/download/Kivora-Setup-0.1.1.exe?sig=test",
          },
        });
      }

      throw new Error(`Unexpected fetch URL: ${urlStr}`);
    };

    const req = new Request("https://kivora.test/api/download?os=windows");
    const res = await downloadHandler(req);
    assert.equal(res.status, 302);
    assert.equal(
      res.headers.get("location"),
      "https://release-assets.githubusercontent.com/download/Kivora-Setup-0.1.1.exe?sig=test"
    );
  });

  it("returns 200 JSON with release info when format=json is requested", async () => {
    process.env.GITHUB_RELEASE_TOKEN = "fake_test_token";

    globalThis.fetch = async (url) => {
      if (String(url).endsWith("/releases/latest")) {
        return new Response(
          JSON.stringify({
            tag_name: "v0.1.1",
            name: "v0.1.1",
            published_at: "2026-10-27T19:44:27Z",
            assets: [
              {
                id: 12345,
                name: "Kivora-Setup-0.1.1.exe",
                size: 67117986,
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      throw new Error(`Unexpected URL: ${url}`);
    };

    const req = new Request("https://kivora.test/api/download?format=json");
    const res = await downloadHandler(req);
    assert.equal(res.status, 200);
    const body = await res.json();
    assert.equal(body.tag_name, "v0.1.1");
    assert.equal(body.assets.length, 1);
  });
});
