#!/usr/bin/env python3
"""Collect four new Indian saree-fashion photos from Pixabay without reusing prior posts."""
import json
import os
import pathlib
import random
import sys
import urllib.parse
import urllib.request

API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
if not API_KEY:
    sys.exit("Missing PIXABAY_API_KEY. Add it under GitHub Settings > Secrets and variables > Actions.")

OUT = pathlib.Path("pixabay-fashion-collection")
OUT.mkdir(parents=True, exist_ok=True)
HEADERS = {"User-Agent": "PixabayFashionCollector/2.0 (GitHub Actions)"}
QUERIES = (
    "indian saree woman fashion",
    "silk saree traditional woman",
    "indian woman saree portrait",
    "saree fashion full length",
    "indian ethnic wear woman",
)
POSTS_DIR = pathlib.Path("posts")


def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def previously_used_ids():
    used = set()
    if not POSTS_DIR.exists():
        return used
    for manifest_path in POSTS_DIR.glob("*.json"):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for post in manifest.get("posts", []):
            for credit in post.get("image_credits", []):
                image_id = credit.get("pixabay_id")
                if image_id is not None:
                    used.add(str(image_id))
    return used


used_ids = previously_used_ids()
print(f"Found {len(used_ids)} Pixabay image IDs already used in published/queued post history.")
candidates = {}
for query in QUERIES:
    params = urllib.parse.urlencode({
        "key": API_KEY,
        "q": query,
        "image_type": "photo",
        "category": "people",
        "orientation": "vertical",
        "safesearch": "true",
        "per_page": 50,
    })
    data = fetch_json("https://pixabay.com/api/?" + params)
    for hit in data.get("hits", []):
        image_id = hit.get("id")
        image_url = hit.get("largeImageURL") or hit.get("webformatURL")
        width, height = hit.get("imageWidth", 0), hit.get("imageHeight", 0)
        if not image_id or not image_url or height <= width:
            continue
        if str(image_id) in used_ids:
            continue
        candidates[str(image_id)] = hit
    print(f"Search '{query}' produced {len(candidates)} unused portrait candidates so far.")

run_seed = os.getenv("GITHUB_RUN_ID") or os.getenv("GITHUB_RUN_NUMBER") or "manual"
rng = random.Random(run_seed)
pool = list(candidates.values())
rng.shuffle(pool)
chosen = pool[:4]
if len(chosen) < 4:
    sys.exit(
        f"Only {len(chosen)} never-before-used Indian fashion portrait photos were found. "
        "Refusing to reuse old photos or publish an incomplete carousel."
    )

manifest = []
for index, hit in enumerate(chosen, 1):
    url = hit.get("largeImageURL") or hit.get("webformatURL")
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as response:
        content_type = response.headers.get("Content-Type", "")
        if not content_type.startswith("image/"):
            raise RuntimeError(f"Image {index} returned unexpected content type: {content_type}")
        content = response.read()
    if len(content) < 10_000:
        raise RuntimeError(f"Image {index} is unexpectedly small.")
    filename = f"fashion-model-{index:02d}.jpg"
    (OUT / filename).write_bytes(content)
    manifest.append({
        "file": filename,
        "pixabay_id": hit.get("id"),
        "creator": hit.get("user"),
        "source_page": hit.get("pageURL"),
        "tags": hit.get("tags"),
        "width": hit.get("imageWidth"),
        "height": hit.get("imageHeight"),
        "license": "Pixabay Content License; check restrictions before reuse",
        "bytes": len(content),
    })

(OUT / "sources.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"Downloaded {len(manifest)} fresh Indian fashion photos to {OUT}/")
for item in manifest:
    print(f"- {item['file']}: Pixabay ID {item['pixabay_id']} | {item['creator']} | {item['source_page']}")
