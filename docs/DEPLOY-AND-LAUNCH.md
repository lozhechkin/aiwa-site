# Deploying and Launching `aiwa.build` (AIWAlanding)

This repository builds a zero-dependency deterministic static site (`src/` -> `dist/` via `python3 build.py`) and deploys to Cloudflare Pages project `aiwa-site` (`aiwa-site-elg.pages.dev`, custom domain `aiwa.build`).

## 1. Domain Registration (Cloudflare Registrar)

1. Register `aiwa.build` in Cloudflare Registrar.
2. Confirm the `aiwa.build` zone is active in Cloudflare DNS with DNSSEC enabled.

## 2. Bind `aiwa.build` to Cloudflare Pages (`aiwa-site`)

1. Open **Cloudflare Dashboard → Workers & Pages → `aiwa-site` → Custom domains** (or call `POST /accounts/{accountId}/pages/projects/aiwa-site/domains` with `{"name": "aiwa.build"}`).
2. Add `aiwa.build` (and optionally `www.aiwa.build`). Cloudflare creates the proxied CNAME to `aiwa-site-elg.pages.dev` and issues TLS certificates automatically.

## 3. Deploying Updates

Two supported deployment paths:

- **Option A — Central AIWA Deploy Hub (`aiwa-cf-deploy`):** Target `aiwa-site` (`kind: pages`, `dist_dir: src`, `pages_project: aiwa-site`) deploys directly from verified green `main` via `/opt/aiwa-deploy` without storing any Cloudflare token in GitHub.
- **Option B — Isolated GitHub Actions workflow (`deploy-pages.yml`):** For standalone forks, add a scoped `Account → Cloudflare Pages → Edit` token as `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` in GitHub `Settings → Environments → production` (restricted to `main`).

## 4. Social Preview & Press Assets

- Open Graph card (1200×630): `src/assets/og-aiwa.png`
- Square icon (512×512): `src/assets/aiwa-icon-512.png`
- Vector mark & lockup: `src/assets/aiwa-quince-mark.svg`, `src/assets/aiwa-quince-lockup.svg`

Upload `src/assets/og-aiwa.png` as the **Social Preview** image in GitHub Repository Settings → General → Social preview for both `lozhechkin/aiw` and `lozhechkin/aiwa-site`.

## 5. Video-as-Code Pipeline (`videos/`)

```bash
# 1. Render deterministic 63s trailer (16:9 + 9:16 + WebP poster) with ffmpeg
python3 videos/render_video.py --script videos/01-trailer/script.json --out-dir dist-videos --formats 16x9,9x16

# 2. Record real CLI terminal demos with Charm VHS (https://github.com/charmbracelet/vhs)
vhs videos/01-quickstart/demo.tape
vhs videos/02-llm-router/demo.tape
```

Upload generated MP4/WebP files to GitHub Release `media-v1` and keep the public Cloudflare R2 mirror (`aiwa-media` / `https://media.aiwa.build/v1/`) in parity:

```bash
# Read-only parity check (verifies every MP4 in media-v1 returns HTTP 200/206 on media.aiwa.build/v1/)
python3 scripts/sync_r2_media.py

# Upload any missing MP4s directly to Cloudflare R2 (requires scoped CF env vars, or trigger sync-r2-media.yml)
python3 scripts/sync_r2_media.py --upload
```

GitHub Actions workflow `.github/workflows/sync-r2-media.yml` runs automatically on release publish/edit (and via manual `workflow_dispatch`): it checks parity in read-only mode by default, and uploads missing MP4s automatically when `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` are set in the `production` environment.
