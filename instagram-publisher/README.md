# Instagram Photo Publisher

This folder contains scripts for preparing and publishing queued Instagram Feed posts and Stories through the Meta Graph API.

## Required GitHub Actions secrets

Add these under **Settings → Secrets and variables → Actions** in your own repository:

- `META_IG_USER_ID` — your own Instagram professional account ID.
- `META_ACCESS_TOKEN` — your own valid Page access token.
- `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` — only if using Cloudflare image generation.

Never put real credentials in source files, manifests, issues, or chat messages.

## Repository setup

GitHub Actions automatically provides `GITHUB_REPOSITORY`, which the scripts use to build raw image URLs. When running scripts locally, set it to `owner/repository`.

## Publishing

Review the workflows under `.github/workflows/` and configure their schedules and inputs for your own use. Review all queued manifests before enabling automatic publishing.

## Security

If the repository is public, every committed file is publicly readable. Do not commit secrets, personal data, or assets you do not have permission to publish.
