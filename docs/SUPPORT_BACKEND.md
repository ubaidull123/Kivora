# Remote support reports

Kivora's desktop app does not contain a GitHub credential. When React catches
an app-rendering failure, **Report app problem** opens an in-app form. The
Cloudflare Worker verifies a Turnstile challenge, applies a per-IP rate limit,
and creates a bug issue in the private Kivora repository. It receives only the
student's summary, description, current page, error class, and timestamp. It
does not receive course files, chat content, provider errors, or API keys.

Provider/API failures, invalid form values, and unsupported uploads are handled
by their existing messages and never trigger issue creation.

## One-time Cloudflare setup

1. Create a Turnstile widget for the desktop app's loopback origins
   (`localhost` and `127.0.0.1`). Keep the site key public and the secret key
   private. Turnstile tokens must be checked server-side; the Worker does this
   before it contacts GitHub.
2. Create a fine-grained GitHub token limited to the private `Kivora` repo with
   **Issues: read and write** permission. Do not use a broad personal token.
3. Deploy the Worker from `support-worker/`:

   ```bash
   pnpm install --dir support-worker --frozen-lockfile
   pnpm --dir support-worker exec wrangler deploy
   pnpm --dir support-worker exec wrangler secret put GITHUB_TOKEN
   pnpm --dir support-worker exec wrangler secret put TURNSTILE_SECRET
   ```

   Wrangler prompts for each secret without adding it to source control. The
   Worker returns a temporary unavailable message until both secrets are set.
4. Set these **repository variables** in GitHub Actions (they are public
   frontend configuration, not secrets):
   - `KIVORA_SUPPORT_API_URL`: the deployed `workers.dev` base URL, for example
     `https://kivora-support.<account>.workers.dev` (omit `/report`).
   - `KIVORA_TURNSTILE_SITE_KEY`: the Turnstile site key.
5. Publish the next desktop release with a `v*` tag. The Windows release job
   requires both variables and bakes them into the installer. Rebuild the
   installer whenever either public value changes.

The Worker allows only localhost/127.0.0.1 app origins, requires Turnstile,
accepts reports up to 8 KB, and limits a source IP to five reports per minute.
Cloudflare's rate-limit counter is approximate and local to each Cloudflare
location. Choose a unique numeric `namespace_id` in `wrangler.toml` for your
Cloudflare account before deployment.

## Local verification

```bash
pnpm install --dir support-worker --frozen-lockfile
pnpm --dir support-worker check
pnpm --dir support-worker exec wrangler deploy --dry-run
```
