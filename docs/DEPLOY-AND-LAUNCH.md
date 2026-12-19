# Deploying and Launching `aiwa.diy`

This repository builds a zero-dependency deterministic static site into `dist/` (`python3 build.py`) and deploys cleanly to Cloudflare Pages under a Zero Blast-Radius model (per-repo scoped token, never shared with private workspaces).

## 1. Domain Registration (Cloudflare Registrar)

1. Register `aiwa.diy` (primary) and `aiwa.build` (301 redirect alias) in Cloudflare Registrar.
2. Confirm both zones appear under your Cloudflare account with DNSSEC enabled.

## 2. Bind Custom Domains to Cloudflare Pages (`aiwa-site`)

1. Open **Cloudflare Dashboard → Workers & Pages → `aiwa-site` → Custom domains**.
2. Add `aiwa.diy` (and optionally `www.aiwa.diy`). Cloudflare automatically creates the proxied CNAME to `aiwa-site-elg.pages.dev` and issues TLS certificates.
3. Under the `aiwa.build` zone, add a **Single Redirect** rule:
   - Match: all incoming requests (`http.host eq "aiwa.build"` or `http.host eq "www.aiwa.build"`).
   - Target URL (Dynamic): `concat("https://aiwa.diy", http.request.uri.path)`
   - Status code: `301` (Preserve query string: enabled).

## 3. Configure Isolated GitHub Actions Deployment (Zero Blast-Radius)

Never reuse a personal global API token or a private Deploy Hub token in a public repository.

1. In Cloudflare Dashboard → **My Profile → API Tokens → Create Token**:
   - Permission: `Account → Cloudflare Pages → Edit` (and nothing else).
   - Account Resources: Include only your target Cloudflare account.
2. In GitHub (`lozhechkin/aiwa-site`) → **Settings → Environments → `production`**:
   - Set **Deployment branches and tags** to `Selected branches and tags → main`.
   - Add two environment secrets:
     - `CLOUDFLARE_API_TOKEN` = the scoped Pages-only token above
     - `CLOUDFLARE_ACCOUNT_ID` = your Cloudflare Account ID
3. Trigger **Actions → Deploy Cloudflare Pages → Run workflow** (`pages_branch: main`) or merge any PR to `main`.

> Until those two secrets are set in `environment: production`, `.github/workflows/deploy-pages.yml` builds and tests `dist/` and exits cleanly with a notice so public forks never fail.

## 4. Social Preview & Press Assets

- Open Graph card (1200×630): `src/assets/og-aiwa.png`
- Square icon (512×512): `src/assets/aiwa-icon-512.png`
- Vector mark & lockup: `src/assets/aiwa-quince-mark.svg`, `src/assets/aiwa-quince-lockup.svg`

Upload `src/assets/og-aiwa.png` as the **Social Preview** image in GitHub Repository Settings for both `lozhechkin/aiw` and `lozhechkin/aiwa-site`.

## 5. Video-as-Code Pipeline (`videos/`)

```bash
# 1. Render deterministic 63s trailer (16:9 + 9:16 + WebP poster) with ffmpeg
python3 videos/render_video.py --script videos/01-trailer/script.json --out-dir dist-videos --formats 16x9,9x16

# 2. Record real CLI terminal demos with Charm VHS (https://github.com/charmbracelet/vhs)
vhs videos/01-quickstart/demo.tape
vhs videos/02-llm-router/demo.tape
```

Upload generated MP4/WebP files to a public Cloudflare R2 bucket (e.g., `media.aiwa.diy`) rather than committing large binaries to Git.
