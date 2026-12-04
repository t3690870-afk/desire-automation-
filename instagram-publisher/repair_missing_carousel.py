#!/usr/bin/env python3
"""Repair only missing slides in an existing staged Instagram carousel.

Existing JPEGs are validated and never overwritten. The manifest and published
Story are left untouched.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date
from pathlib import Path

from PIL import Image
from cloudflare_image import cloudflare_generate
from prepare_cloudflare_post import TOPIC_ROTATION, make_prompt, render_clean_image, slide_copy

ROOT = Path(__file__).resolve().parents[1]
REPO = os.getenv("GITHUB_REPOSITORY", "").strip()


def validate_jpeg(path: Path) -> None:
    if not path.is_file() or path.stat().st_size < 10_000 or path.stat().st_size > 8 * 1024 * 1024:
        raise RuntimeError(f"Carousel image is missing or outside the allowed size: {path}")
    with Image.open(path) as image:
        if image.format != "JPEG" or image.size != (1080, 1350):
            raise RuntimeError(f"Unexpected carousel image format/dimensions: {path}")
        image.verify()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", required=True, help="Publishing date YYYY-MM-DD")
    args = parser.parse_args()
    post_date = date.fromisoformat(args.date).isoformat()
    manifest_path = ROOT / "posts" / f"{post_date}.json"
    image_dir = ROOT / "posts" / "images" / post_date
    if not manifest_path.is_file():
        raise RuntimeError(f"Cannot repair without an existing Feed manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("date") != post_date or len(manifest.get("posts", [])) != 1:
        raise RuntimeError("Unexpected manifest date or post count; refusing repair.")
    post = manifest["posts"][0]
    status = post.get("status")
    if status not in {"staged", "queued", "published"}:
        raise RuntimeError(f"Refusing to repair a post in status {status!r}.")
    if post.get("carousel_slide_count") != 4:
        raise RuntimeError("Manifest does not declare the expected four-slide carousel.")
    slug = post.get("topic")
    topic = next((item for item in TOPIC_ROTATION if item["slug"] == slug), None)
    if topic is None:
        raise RuntimeError(f"Topic {slug!r} is not in the approved topic rotation.")
    expected_urls = [
        f"https://raw.githubusercontent.com/{REPO}/main/posts/images/{post_date}/post-{i:02d}.jpg"
        for i in range(1, 5)
    ]
    if post.get("image_urls") != expected_urls or post.get("image_url") != expected_urls[0]:
        raise RuntimeError("Manifest image URLs do not match the expected repository paths.")
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    image_dir.mkdir(parents=True, exist_ok=True)
    for index in range(1, 5):
        path = image_dir / f"post-{index:02d}.jpg"
        if path.exists():
            validate_jpeg(path)
            print(f"Preserving existing slide {index}/4: {path.name}")
            continue
        if status == "published":
            raise RuntimeError("A published post is missing a carousel slide; refusing to alter published media.")
        if not account_id or not token:
            raise RuntimeError("Cloudflare account/token secrets are required to regenerate missing slides.")
        heading, body = slide_copy(topic)[index - 1]
        print(f"Generating missing slide {index}/4 for {slug}...")
        generated = cloudflare_generate(make_prompt(topic, index, heading, body), account_id, token)
        render_clean_image(generated, path)
        validate_jpeg(path)
        print(f"Created and validated {path.name} ({path.stat().st_size:,} bytes).")
    for index in range(1, 5):
        validate_jpeg(image_dir / f"post-{index:02d}.jpg")
    print(f"SUCCESS: all four 1080x1350 carousel slides are present for {post_date}.")
    print("The existing Feed manifest, first slide, and Story files were not modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
