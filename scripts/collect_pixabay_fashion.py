#!/usr/bin/env python3
"""Manual, small-batch Pixabay fashion image collector.

Makes one Pixabay search request, reuses its cached response for 24 hours,
and downloads at most four distinct portrait photos per manual run.
"""
import json
import os
import pathlib
import sys
import time
import urllib.parse
import urllib.request

API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
if not API_KEY:
    sys.exit("Missing PIXABAY_API_KEY. Add it under GitHub Settings > Secrets and variables > Actions.")

OUT = pathlib.Path("pixabay-fashion-collection")
OUT.mkdir(parents=True, exist_ok=True)
CACHE = pathlib.Path(".pixabay-cache/glamour-search-v2.json")
CACHE.parent.mkdir(parents=True, exist_ok=True)
QUERY = "adult glamour portrait sensual editorial"
HEADERS = {"User-Agent": "PixabayFashionCollector/1.0 (GitHub Actions)"}

def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

data = None
if CACHE.exists():
    try:
        cached = json.loads(CACHE.read_text(encoding="utf-8"))
        if time.time() - cached.get("saved_at", 0) < 24 * 60 * 60:
            data = cached.get("response")
            print("Using cached Pixabay search results (within 24 hours).")
    except (ValueError, OSError):
        data = None

if data is None:
    params = urllib.parse.urlencode({
        "key": API_KEY,
        "q": QUERY,
        "image_type": "photo",
        "category": "people",
        "orientation": "vertical",
        "safesearch": "true",
        "order": "popular",
        "per_page": 50,
    })
    data = fetch_json("https://pixabay.com/api/?" + params)
    CACHE.write_text(json.dumps({"saved_at": time.time(), "response": data}),
                     encoding="utf-8")

hits = data.get("hits", [])
chosen = []
seen = set()
for hit in hits:
    image_url = hit.get("largeImageURL") or hit.get("webformatURL")
    if not image_url or hit.get("id") in seen:
        continue
    width, height = hit.get("imageWidth", 0), hit.get("imageHeight", 0)
    if height <= width:
        continue
    seen.add(hit.get("id"))
    chosen.append(hit)
    if len(chosen) == 4:
        break

if len(chosen) < 4:
    sys.exit(f"Pixabay returned only {len(chosen)} suitable portrait photos; no incomplete set uploaded.")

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
print(f"Downloaded {len(manifest)} distinct portrait photos to {OUT}/")
for item in manifest:
    print(f"- {item['file']}: Pixabay creator {item['creator']} | {item['source_page']}")
