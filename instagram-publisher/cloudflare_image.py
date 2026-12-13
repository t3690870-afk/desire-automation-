#!/usr/bin/env python3
"""Generate Instagram-ready romantic Indian fashion photo previews with Cloudflare Workers AI.

This module generates standalone AI image previews. It does not publish to Instagram.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import random
import sys
import uuid
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image, ImageOps

MODEL = "@cf/black-forest-labs/flux-2-klein-9b"
API_ROOT = "https://api.cloudflare.com/client/v4/accounts"
MAX_RESPONSE_BYTES = 30 * 1024 * 1024

DEFAULT_PROMPT = (
    "Create a photorealistic Indian adult glamour-fashion photograph featuring one "
    "clearly adult fictional woman aged 25 or older. She has a naturally curvy, "
    "believable figure, an expressive face, realistic skin texture and confident "
    "feminine presence. She wears a beautifully draped saree with a fitted, supportive, "
    "fully opaque blouse. Prioritize a flattering deep or sweetheart neckline that "
    "visibly accentuates cleavage while keeping the breasts completely covered, and "
    "a saree drape styled below the waist so the bare midriff and navel are clearly "
    "visible. These two fashion details are important in every image. Use stylish "
    "short sleeves or tailored blouse designs, tasteful traditional jewellery, and "
    "a confident natural pose. Frame primarily as a waist-up or three-quarter portrait "
    "so the neckline, blouse and visible navel are all clearly in frame. Use realistic "
    "Indian home, courtyard, garden or veranda settings with natural daylight and "
    "authentic camera photography. Each image must feature a different fictional "
    "adult woman's face and hairstyle, a different saree and blouse colour, pose, "
    "camera angle and background. Fashion glamour, not nudity: no exposed nipples, "
    "no transparent fabric, no sexual activity, no text, logos, watermarks, borders "
    "or collage."
)

SAREE_COLORS = ("royal blue", "emerald green", "wine red", "mustard yellow", "magenta pink", "teal", "lavender", "ivory and gold", "coral", "deep purple", "peacock green", "rose pink")
POSES = (
    "standing in a relaxed three-quarter pose",
    "seated naturally on a carved wooden chair",
    "walking slowly through a garden path",
    "looking back over her shoulder with a gentle smile",
    "standing near a sunlit window, one hand lightly arranging the saree pleats",
    "sitting on a veranda bench, looking towards the camera",
    "standing beside flowering plants in a courtyard",
    "walking across a traditional home veranda"
)
BACKGROUNDS = (
    "a bright modern Indian home with warm daylight",
    "a leafy courtyard with flowering plants",
    "a traditional veranda with wooden details",
    "a quiet garden path in soft morning light",
    "a tasteful indoor room with an elegant window",
    "an airy balcony with greenery in the background"
)
BLOUSES = (
    "a fitted fully opaque short-sleeved blouse with a flattering deep sweetheart neckline that accentuates cleavage while fully covering the breasts",
    "a tailored fully opaque blouse with a deep V neckline, secure support and visible cleavage while keeping all intimate areas covered",
    "a fitted square-neck short-sleeved blouse with elegant seams and a secure opaque finish",
    "a stylish sweetheart-neck blouse with short sleeves, supportive tailoring and a saree drape that leaves the navel visible"
)
HAIR = ("long loose waves", "a neat low bun with a few soft strands", "a simple braid", "shoulder-length softly curled hair", "a half-up hairstyle")

def make_variations(seed: str) -> list[str]:
    rng = random.Random(seed)
    colors = rng.sample(SAREE_COLORS, 4)
    poses = rng.sample(POSES, 4)
    backgrounds = rng.sample(BACKGROUNDS, 4)
    blouses = rng.sample(BLOUSES, 4)
    hair = rng.sample(HAIR, 4)
    appearances = rng.sample((
        "oval face, expressive eyes, long wavy hair",
        "round face, bright smile, neat braid",
        "heart-shaped face, soft curls, low bun",
        "angular face, shoulder-length hair, confident expression",
        "soft features, side-parted hair, half-up hairstyle",
        "distinctive natural features, long straight hair"
    ), 4)
    fabrics = rng.sample((
        "lightweight chiffon with a graceful flowing drape",
        "rich silk with a subtle traditional border",
        "soft cotton with a crisp everyday drape",
        "textured georgette with fine pleats",
        "elegant organza with a delicate woven edge"
    ), 4)
    framing = rng.sample((
        "waist-up vertical fashion portrait with neckline and bare navel both clearly visible",
        "three-quarter body composition from eye level, keeping the blouse neckline and exposed midriff in frame",
        "slightly low-angle glamour-fashion portrait showing the fitted blouse, saree drape and visible navel",
        "candid standing composition with one hand resting naturally at the waist, neckline and midriff visible"
    ), 4)
    lighting = rng.sample((
        "warm early-morning window light",
        "soft open-shade daylight",
        "late-afternoon golden light",
        "bright diffused courtyard daylight"
    ), 4)
    return [
        (
            f"Unique look {i}: create a noticeably different clearly adult Indian woman "
            f"with {appearances[i-1]}, wearing a {colors[i-1]} saree made of "
            f"{fabrics[i-1]} and {blouses[i-1]}. She is {poses[i-1]} in "
            f"{backgrounds[i-1]}. Camera: {framing[i-1]}. Lighting: {lighting[i-1]}. "
            "Change the woman's facial structure, hairstyle, pose, saree silhouette, "
            "camera distance and scene composition from the other images. "
            "Keep the cleavage accentuated but fully covered and the bare midriff with navel clearly visible; show a natural confident expression, realistic fabric folds and believable "
            "photography. One subject only, full or three-quarter length. "
            "No close-up portrait, no repeated model, no text or watermark."
        )
        for i in range(4)
    ]


def difference_hash(image_bytes: bytes) -> int:
    """Compact perceptual fingerprint used to reject visually repeated images."""
    with Image.open(BytesIO(image_bytes)) as image:
        # Compare the same 4:5 Feed crop that is actually published.
        feed_view = ImageOps.fit(
            image.convert("RGB"),
            (1080, 1350),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.48),
        )
        gray = feed_view.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        pixels = list(gray.getdata())
    value = 0
    bit = 0
    for y in range(8):
        for x in range(8):
            if pixels[y * 9 + x] > pixels[y * 9 + x + 1]:
                value |= 1 << bit
            bit += 1
    return value


def load_previous_image_hashes() -> list[tuple[str, int]]:
    """Read committed feed images so today's generation can avoid old looks."""
    root = Path(__file__).resolve().parents[1] / "posts" / "images"
    previous: list[tuple[str, int]] = []
    if root.exists():
        for path in sorted(root.rglob("*.jpg")):
            try:
                previous.append((str(path.relative_to(root)), difference_hash(path.read_bytes())))
            except Exception as exc:
                print(f"Skipping unreadable history image {path.name}: {exc}")
    print(f"Loaded {len(previous)} historical image fingerprints for duplicate checking.")
    return previous


def closest_duplicate(candidate_hash: int, known: list[tuple[str, int]], threshold: int = 5) -> tuple[str, int] | None:
    """Return the closest prior image when perceptual distance is too small."""
    best: tuple[str, int] | None = None
    for name, known_hash in known:
        distance = (candidate_hash ^ known_hash).bit_count()
        if best is None or distance < best[1]:
            best = (name, distance)
    return best if best is not None and best[1] <= threshold else None


def cloudflare_generate(prompt: str, account_id: str, token: str) -> bytes:
    boundary = "----ManaTech" + uuid.uuid4().hex
    fields = {"prompt": prompt, "width": "1080", "height": "1920"}
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
            value.encode("utf-8"),
            b"\r\n",
        ])
    chunks.append(f"--{boundary}--\r\n".encode())
    body = b"".join(chunks)
    url = f"{API_ROOT}/{account_id}/ai/run/{MODEL}"
    request = Request(url, data=body, headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Accept": "application/json",
        "User-Agent": "InstagramAutomation-AI-Image-Test/1.0",
    }, method="POST")
    try:
        with urlopen(request, timeout=240) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        detail = exc.read(4000).decode("utf-8", errors="replace")
        raise RuntimeError(f"Cloudflare API returned HTTP {exc.code}: {detail}") from None
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not reach Cloudflare Workers AI: {exc}") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RuntimeError("Cloudflare response exceeded the 30 MB safety limit.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Cloudflare returned a non-JSON response.") from None
    if not payload.get("success"):
        errors = payload.get("errors") or []
        raise RuntimeError("Cloudflare image generation failed: " + json.dumps(errors)[:3000])
    encoded = (payload.get("result") or {}).get("image")
    if not isinstance(encoded, str) or not encoded:
        raise RuntimeError("Cloudflare response did not contain result.image.")
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except Exception:
        raise RuntimeError("Cloudflare returned invalid Base64 image data.") from None
    if len(image_bytes) < 10_000:
        raise RuntimeError("Generated image is unexpectedly small.")
    return image_bytes


def save_variants(image_bytes: bytes, output_dir: Path, prefix: str) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        with Image.open(BytesIO(image_bytes)) as original:
            original = ImageOps.exif_transpose(original).convert("RGB")
            if original.width < 700 or original.height < 1000:
                raise RuntimeError(f"Generated image resolution is too small: {original.width}x{original.height}")
            story = ImageOps.fit(original, (1080, 1920), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
            feed = ImageOps.fit(original, (1080, 1350), method=Image.Resampling.LANCZOS, centering=(0.5, 0.48))
            story_path = output_dir / f"{prefix}-story-9x16.jpg"
            feed_path = output_dir / f"{prefix}-feed-4x5.jpg"
            story.save(story_path, "JPEG", quality=94, optimize=True, progressive=True)
            feed.save(feed_path, "JPEG", quality=94, optimize=True, progressive=True)
            for path, expected in ((story_path, (1080, 1920)), (feed_path, (1080, 1350))):
                if path.stat().st_size > 8 * 1024 * 1024:
                    raise RuntimeError(f"{path.name} exceeds Instagram's 8 MB image limit.")
                with Image.open(path) as check:
                    if check.size != expected:
                        raise RuntimeError(f"Unexpected dimensions for {path.name}: {check.size}")
                    check.verify()
                print(f"Created {path} ({path.stat().st_size:,} bytes; {expected[0]}x{expected[1]})")
    except Exception as exc:
        if isinstance(exc, RuntimeError):
            raise
        raise RuntimeError(f"Cloudflare output could not be decoded as an image: {exc}") from None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", default=None)
    parser.add_argument("--output-dir", default="cloudflare-preview")
    args = parser.parse_args()
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not token:
        raise RuntimeError("Missing CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN GitHub Actions secret.")
    base_prompt = (args.prompt or DEFAULT_PROMPT).strip()
    if len(base_prompt) < 20:
        raise RuntimeError("Prompt must contain at least 20 characters.")
    print(f"Image model: {MODEL}")
    run_seed = "-".join((os.getenv("GITHUB_RUN_ID", ""), os.getenv("GITHUB_RUN_ATTEMPT", ""), os.getenv("GITHUB_WORKFLOW", "")))
    variations = make_variations(run_seed or str(uuid.uuid4()))
    print("Generating four varied Indian saree fashion photos with historical duplicate protection...")
    known_hashes = load_previous_image_hashes()
    for index, variation in enumerate(variations, start=1):
        accepted = False
        for attempt in range(1, 5):
            print(f"Generating distinct look {index}/4 (attempt {attempt}/4)...")
            retry_detail = "" if attempt == 1 else (
                f" Retry variation {attempt}: use a substantially different adult woman's "
                "face, saree fabric and colour, pose, camera viewpoint and background; "
                "do not imitate any earlier image."
            )
            image_bytes = cloudflare_generate(
                f"{base_prompt} {variation} {retry_detail}", account_id, token
            )
            candidate_hash = difference_hash(image_bytes)
            duplicate = closest_duplicate(candidate_hash, known_hashes)
            if duplicate:
                print(
                    f"Rejected look {index}: too similar to historical image "
                    f"{duplicate[0]} (dHash distance {duplicate[1]})."
                )
                continue
            known_hashes.append((f"current-run-look-{index}", candidate_hash))
            save_variants(image_bytes, Path(args.output_dir), f"look-{index}")
            accepted = True
            break
        if not accepted:
            raise RuntimeError(
                f"Could not generate a sufficiently different image for look {index} "
                "after four attempts. No carousel will be prepared."
            )
    print("Generation test completed: four distinct photos, each with Feed and Story crops. No Instagram post or story was published.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Cloudflare image test stopped safely: {exc}", file=sys.stderr)
        raise SystemExit(1)
