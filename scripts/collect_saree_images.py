#!/usr/bin/env python3
"""Collect four portrait saree-fashion photos from licensed stock-photo APIs."""
import json
import os
import pathlib
import sys
import urllib.parse
import urllib.request

OUT = pathlib.Path("saree-collection")
OUT.mkdir(parents=True, exist_ok=True)
HEADERS = {"User-Agent": "SareeFashionCollector/1.0 (GitHub Actions)"}
QUERIES = ["saree fashion", "Indian traditional saree model", "elegant saree fashion"]
selected = []
seen = set()


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers={**HEADERS, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def add_candidate(item):
    url = item.get("download_url")
    if not url or url in seen:
        return
    seen.add(url)
    selected.append(item)


pexels_key = os.environ.get("PEXELS_API_KEY", "").strip()
pixabay_key = os.environ.get("PIXABAY_API_KEY", "").strip()

if not pexels_key and not pixabay_key:
    sys.exit("Missing API key. Add PEXELS_API_KEY or PIXABAY_API_KEY in GitHub Actions secrets.")

for query in QUERIES:
    if len(selected) >= 4:
        break
    if pexels_key:
        params = urllib.parse.urlencode({"query": query, "per_page": 30, "orientation": "portrait"})
        data = get_json("https://api.pexels.com/v1/search?" + params,
                        {"Authorization": pexels_key})
        for photo in data.get("photos", []):
            src = photo.get("src", {})
            add_candidate({
                "provider": "Pexels",
                "id": photo.get("id"),
                "photographer": photo.get("photographer"),
                "page_url": photo.get("url"),
                "download_url": src.get("large2x") or src.get("large"),
                "alt": photo.get("alt") or query,
                "width": photo.get("width"),
                "height": photo.get("height"),
                "license_info": "Pexels license; verify current terms before commercial reuse",
            })
            if len(selected) >= 4:
                break
    if len(selected) < 4 and pixabay_key:
        params = urllib.parse.urlencode({
            "key": pixabay_key, "q": query, "image_type": "photo",
            "orientation": "vertical", "safesearch": "true", "per_page": 50
        })
        data = get_json("https://pixabay.com/api/?" + params)
        for photo in data.get("hits", []):
            add_candidate({
                "provider": "Pixabay",
                "id": photo.get("id"),
                "photographer": photo.get("user"),
                "page_url": photo.get("pageURL"),
                "download_url": photo.get("largeImageURL") or photo.get("webformatURL"),
                "alt": query,
                "width": photo.get("imageWidth"),
                "height": photo.get("imageHeight"),
                "license_info": "Pixabay Content License; verify current terms before commercial reuse",
            })
            if len(selected) >= 4:
                break

# Prefer portrait images, while retaining results if a provider has limited portrait stock.
portrait = [x for x in selected if (x.get("height") or 0) > (x.get("width") or 0)]
selected = (portrait + [x for x in selected if x not in portrait])[:4]
if len(selected) < 4:
    sys.exit(f"Only found {len(selected)} suitable distinct results; refusing to create an incomplete four-image set.")

manifest = []
for index, item in enumerate(selected, 1):
    ext = ".jpg"
    filename = f"saree-{index:02d}{ext}"
    request = urllib.request.Request(item["download_url"], headers=HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response:
        content_type = response.headers.get("Content-Type", "")
        if not content_type.startswith("image/"):
            raise RuntimeError(f"Result {index} did not return an image (Content-Type: {content_type})")
        data = response.read()
    if len(data) < 10_000:
        raise RuntimeError(f"Result {index} image is unexpectedly small; stopping.")
    (OUT / filename).write_bytes(data)
    manifest.append({k: v for k, v in item.items() if k != "download_url"} |
                    {"file": filename, "bytes": len(data)})

(OUT / "sources.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"Collected {len(manifest)} distinct photos in {OUT}/")
for item in manifest:
    print(f"- {item['file']}: {item['provider']} / {item.get('photographer')} / {item.get('page_url')}")
