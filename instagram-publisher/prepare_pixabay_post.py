#!/usr/bin/env python3
"""Prepare the four-image Pixabay collection as a separate afternoon carousel."""
import json, os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "pixabay-fashion-collection"
DATE = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
POST_ID = f"{DATE}-03"
MANIFEST_PATH = ROOT / "posts" / f"{DATE}.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "").strip()
if "/" not in REPO: raise SystemExit("GITHUB_REPOSITORY must be owner/repository.")
files = [SOURCE / f"fashion-model-{i:02d}.jpg" for i in range(1, 5)]
if not all(p.is_file() for p in files): raise SystemExit("Pixabay artifact must contain all four fashion-model images.")
manifest = {"date": DATE, "posts": []}
if MANIFEST_PATH.exists():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if manifest.get("date") != DATE or not isinstance(manifest.get("posts"), list): raise SystemExit("Existing daily manifest is malformed; refusing to overwrite.")
if any(p.get("id") == POST_ID for p in manifest["posts"]): raise SystemExit(f"Pixabay post {POST_ID} already exists; refusing to duplicate.")
out_dir = ROOT / "posts" / "images" / DATE
out_dir.mkdir(parents=True, exist_ok=True)
urls = []
for i, source in enumerate(files, 1):
    with Image.open(source) as im:
        im = ImageOps.fit(im.convert("RGB"), (1080, 1350), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        target = out_dir / f"03-{i:02d}.jpg"
        im.save(target, "JPEG", quality=90, optimize=True)
    if target.stat().st_size > 8 * 1024 * 1024: raise SystemExit(f"{target.name} exceeds Instagram image limit.")
    urls.append(f"https://raw.githubusercontent.com/{REPO}/main/posts/images/{DATE}/{target.name}")
sources_path = SOURCE / "sources.json"
sources = json.loads(sources_path.read_text(encoding="utf-8")) if sources_path.is_file() else []
source_lines = [f"{x.get('creator', 'Pixabay contributor')}: {x.get('source_page', '')}" for x in sources]
post = {"id": POST_ID, "slot": "afternoon-pixabay", "status": "queued", "topic": "pixabay-fashion-collection", "language": "te", "title": "ఈరోజు ఫ్యాషన్ కలెక్షన్ ✨", "description": "నాలుగు అందమైన ఫ్యాషన్ లుక్స్ — మీకు నచ్చిన ఫోటో ఏది?", "call_to_action": "మీ ఫేవరెట్ ఫోటో నంబర్ కామెంట్ చేయండి ❤️", "hashtags": ["#TeluguInstagram", "#IndianFashion", "#FashionInspiration", "#Style", "#Fashion"], "image_urls": urls, "alt_text": "Pixabay నుంచి సేకరించిన నాలుగు ఫ్యాషన్ ఫోటోలతో కూడిన కారౌసెల్.", "is_factual": False, "sources": source_lines, "image_credits": sources}
manifest["posts"].append(post)
MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Prepared Pixabay afternoon carousel {POST_ID} with four optimized images.")
