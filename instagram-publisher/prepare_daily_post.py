#!/usr/bin/env python3
"""Create or append one reviewed-format Telugu Instagram Feed post manifest."""
from __future__ import annotations
import argparse, json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = os.getenv("GITHUB_REPOSITORY", "").strip()
if not REPO or "/" not in REPO:
    raise SystemExit("GITHUB_REPOSITORY must be owner/repository.")

p = argparse.ArgumentParser()
p.add_argument("--date", required=True)
p.add_argument("--slot", choices=("morning", "evening"), required=True)
p.add_argument("--image", required=True)
a = p.parse_args()

from datetime import date
day = date.fromisoformat(a.date).isoformat()
image = Path(a.image)
if not image.is_file():
    raise SystemExit(f"Generated image not found: {image}")
from PIL import Image
with Image.open(image) as im:
    if im.format != "JPEG" or im.size != (1080, 1350):
        raise SystemExit(f"Feed image must be a 1080x1350 JPEG, got {im.format} {im.size}")
    im.verify()
if image.stat().st_size > 8 * 1024 * 1024:
    raise SystemExit("Feed image exceeds 8 MB.")

slot_no = "01" if a.slot == "morning" else "02"
post_id = f"{day}-{slot_no}"
relative_image = f"posts/images/{day}/post-{slot_no}.jpg"
target_image = ROOT / relative_image
target_image.parent.mkdir(parents=True, exist_ok=True)
target_image.write_bytes(image.read_bytes())
url = f"https://raw.githubusercontent.com/{REPO}/main/{relative_image}"

captions = {
    "morning": ("ఉదయపు వెలుగులో ఒక అందమైన చిరునవ్వు 🌸", "సహజమైన అందం, సింపుల్ స్టైల్, ఆత్మవిశ్వాసం — ఈ రోజు మీకు నచ్చిన చిన్న అందమైన క్షణం.", "ఈ లుక్ ఎలా ఉంది? మీ అభిప్రాయం చెప్పండి ❤️"),
    "evening": ("సాయంత్రపు మృదువైన వెలుగులో అందమైన స్టైల్ ✨", "సొగసైన రంగులు, సహజమైన పోజ్, ప్రశాంతమైన అందం — ప్రతి ఫోటోలో ఒక ప్రత్యేకమైన భావం.", "మీకు ఏ విషయం బాగా నచ్చింది? కామెంట్ చేయండి ❤️"),
}
title, description, cta = captions[a.slot]
post = {
    "id": post_id, "slot": a.slot, "status": "queued",
    "topic": "indian-sleeveless-blouse-fashion",
    "language": "te", "title": title, "description": description,
    "call_to_action": cta,
    "hashtags": ["#TeluguInstagram", "#IndianFashion", "#SleevelessBlouse", "#NaturalBeauty", "#IndianStyle"],
    "image_url": url, "alt_text": "స్లీవ్‌లెస్ బ్లౌజ్‌లో సహజమైన స్టైల్‌తో కనిపిస్తున్న వయోజన భారతీయ మహిళ.",
    "is_factual": False, "sources": []
}
manifest_path = ROOT / "posts" / f"{day}.json"
manifest_path.parent.mkdir(parents=True, exist_ok=True)
manifest = {"date": day, "posts": []}
if manifest_path.exists():
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("date") != day or not isinstance(manifest.get("posts"), list):
        raise SystemExit("Existing daily manifest is malformed; refusing to overwrite.")
existing = next((x for x in manifest["posts"] if x.get("id") == post_id), None)
if existing:
    raise SystemExit(f"Post {post_id} already exists; refusing to create a duplicate.")
manifest["posts"].append(post)
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Prepared {a.slot} post {post_id}: {relative_image}")
