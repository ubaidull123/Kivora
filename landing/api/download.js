export const config = {
  runtime: "edge",
};

const GITHUB_REPO = "ubaidull123/Kivora";

export default async function handler(request) {
  const url = new URL(request.url);
  const os = url.searchParams.get("os") || "windows";
  const token =
    process.env.GITHUB_RELEASE_TOKEN ||
    process.env.GITHUB_TOKEN ||
    process.env.GH_TOKEN;

  if (!token) {
    return new Response(
      JSON.stringify({
        error: "GITHUB_RELEASE_TOKEN is not configured.",
        hint: "Add GITHUB_RELEASE_TOKEN (read-only token) to your Vercel Project Environment Variables.",
      }),
      {
        status: 500,
        headers: {
          "Content-Type": "application/json",
          "Cache-Control": "no-store",
        },
      }
    );
  }

  try {
    // 1. Fetch latest release from GitHub API
    const releaseRes = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/releases/latest`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/vnd.github+json",
          "User-Agent": "Kivora-Landing",
        },
      }
    );

    if (!releaseRes.ok) {
      const details = await releaseRes.text();
      return new Response(
        JSON.stringify({
          error: `GitHub API returned status ${releaseRes.status}`,
          details,
        }),
        {
          status: releaseRes.status,
          headers: { "Content-Type": "application/json" },
        }
      );
    }

    const release = await releaseRes.json();
    const assets = Array.isArray(release.assets) ? release.assets : [];

    // Optional format=json returns version and assets metadata
    if (url.searchParams.get("format") === "json") {
      return new Response(
        JSON.stringify({
          tag_name: release.tag_name,
          name: release.name,
          published_at: release.published_at,
          assets: assets.map((a) => ({
            name: a.name,
            size: a.size,
            download_url: `/download/windows`,
          })),
        }),
        {
          status: 200,
          headers: {
            "Content-Type": "application/json",
            "Cache-Control": "public, s-maxage=300, max-age=60",
          },
        }
      );
    }

    // 2. Identify the target installer/file based on requested OS
    const requestedAsset = url.searchParams.get("asset");
    let targetAsset = null;

    if (requestedAsset) {
      targetAsset = assets.find((a) => a.name === requestedAsset);
    } else if (os === "windows") {
      targetAsset =
        assets.find(
          (a) =>
            a.name.endsWith(".exe") &&
            a.name.toLowerCase().includes("setup")
        ) || assets.find((a) => a.name.endsWith(".exe"));
    } else if (os === "cli" || os === "wheel") {
      targetAsset = assets.find((a) => a.name.endsWith(".whl"));
    }

    if (!targetAsset) {
      return new Response(
        JSON.stringify({
          error: `No asset found for target: ${requestedAsset || os}`,
          available_assets: assets.map((a) => a.name),
        }),
        {
          status: 404,
          headers: { "Content-Type": "application/json" },
        }
      );
    }

    // 3. Request the direct pre-signed download URL from GitHub (redirect: manual)
    const assetDownloadRes = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/releases/assets/${targetAsset.id}`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/octet-stream",
          "User-Agent": "Kivora-Landing",
        },
        redirect: "manual",
      }
    );

    const downloadLocation = assetDownloadRes.headers.get("location");
    if (!downloadLocation) {
      return new Response(
        JSON.stringify({
          error: "GitHub did not provide a download redirect location.",
          status: assetDownloadRes.status,
        }),
        {
          status: 502,
          headers: { "Content-Type": "application/json" },
        }
      );
    }

    // 4. Return 302 redirect directly to the signed CDN download URL.
    return new Response(null, {
      status: 302,
      headers: {
        Location: downloadLocation,
        "Cache-Control": "public, s-maxage=300, max-age=60",
      },
    });
  } catch (err) {
    return new Response(
      JSON.stringify({
        error: "Failed to process download request",
        message: err.message,
      }),
      {
        status: 500,
        headers: { "Content-Type": "application/json" },
      }
    );
  }
}
