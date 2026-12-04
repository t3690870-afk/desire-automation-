# Instagram Automation

A GitHub Actions-based Instagram photo publishing project. It supports queued Feed posts and Stories through the Meta Graph API, with optional image preparation integrations.

## Before you start

1. Create your own GitHub repository and upload this project.
2. Configure your own Meta app, Instagram professional account, and Page permissions.
3. Add your own GitHub Actions secrets under **Settings → Secrets and variables → Actions**:
   - `META_IG_USER_ID`
   - `META_ACCESS_TOKEN`
   - `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` if using Cloudflare image generation
4. Review workflow schedules and publishing settings before enabling automation.
5. Keep the repository public only if your workflow requires publicly fetchable image URLs. Every committed file in a public repository is visible to everyone.

## Repository-specific configuration

GitHub Actions supplies `GITHUB_REPOSITORY`, which the publishing scripts use to build raw image URLs. When running scripts locally, set `GITHUB_REPOSITORY` to `owner/repository`.

## Security

- Never commit `.env`, access tokens, app secrets, API keys, or private keys.
- Use your own Meta credentials and your own Instagram account.
- Rotate credentials immediately if they are accidentally exposed.
- Check third-party API terms and image licenses before publishing.
