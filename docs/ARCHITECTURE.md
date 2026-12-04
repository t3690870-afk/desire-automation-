# Instagram Automation — Photo Publishing Architecture

## Product goal

A simple, photo-first workflow for the Instagram Creator account. All daily times use Asia/Kolkata.

- **Content focus:** beautiful adult Indian women in elegant sarees and tasteful outfits, romantic mood, graceful poses, natural expressions, and attractive Indian settings.
- **Image style:** photorealistic, natural skin texture, believable proportions, high-quality lighting, uncluttered backgrounds, and clean standalone photos.
- **Image exclusions:** unrelated subjects or scenes, underwater/nature/technology/temple/heritage/educational graphics, collages, text, logos, watermarks, borders, banners, and graphic overlays.
- **Instagram publishing:** Feed photos and Stories through the official Meta Graph API after review.
- Video/Reels remain out of scope in this phase.

## Instagram content format

Every post should have:
- A romantic, warm, or graceful Telugu/English caption matching the image.
- Relevant, non-spammy hashtags.
- A finished image and accurate alt text.
- No unrelated factual claims or source metadata unless the post genuinely makes a factual claim.

The image itself must remain clean and text-free. Review generated images and captions before changing a post from draft to queued.

## Simple workflow

1. Generate the image using the romantic Indian fashion default prompt or a reviewed custom prompt.
2. Prepare the image files and dated JSON manifest in `posts/`.
3. Keep each post at `draft` until the image and caption are reviewed; change to `queued` only after approval.
4. The publishing workflow reads that date's manifest, validates required fields, and sends queued photos through Meta's official Instagram publishing API.
5. The publisher records the Meta container ID, publishing state, final Instagram media ID, and timestamp to prevent blind duplicate submissions.

## Image-generation guardrails

- Show adult subjects only.
- Keep styling romantic, elegant, and non-explicit.
- Prefer one clearly visible subject and a coherent photographic scene.
- Avoid distorted anatomy, extra fingers/limbs, duplicate people, malformed faces, and artificial-looking skin.
- Do not add text, captions, logos, watermarks, frames, collage panels, or poster layouts.
- Reject an image if it is unrelated to the requested Indian fashion/romantic theme.

## Security and publishing safety

Configure GitHub Actions secrets:
- `META_IG_USER_ID`: the Instagram professional account ID.
- `META_ACCESS_TOKEN`: the tested Facebook Page access token.
- `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`: only for Cloudflare image generation.

Never commit API keys, access tokens, cookies, or secrets. The publisher must only process reviewed posts marked `queued`. A post left in `publishing` requires a manual check before its status is changed.
