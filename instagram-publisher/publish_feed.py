#!/usr/bin/env python3
"""Publish one queued Instagram Feed photo through the Meta Graph API."""
from __future__ import annotations
import argparse, json, os, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
VERSION = os.getenv("META_API_VERSION", "v27.0")
BASE = f"https://graph.facebook.com/{VERSION}"

def api(method: str, edge: str, params: dict) -> dict:
    url = f"{BASE}/{edge.lstrip('/')}"
    data = urlencode(params).encode()
    if method == "GET":
        url += "?" + data.decode()
        data = None
    req = Request(url, data=data, headers={"Content-Type":"application/x-www-form-urlencoded","User-Agent":"desire-automation/1.0"}, method=method)
    try:
        with urlopen(req, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read(4000).decode("utf-8", errors="replace")
        raise RuntimeError(f"Meta API HTTP {exc.code}: {detail}") from None
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Meta API connection failed: {exc}") from None
    if payload.get("error"):
        err = payload["error"]
        raise RuntimeError(f"Meta API error {err.get('code','?')}: {err.get('message','Unknown error')}")
    return payload

def save_manifest(path: Path, manifest: dict) -> None:
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    subprocess.run(["git","config","user.name","github-actions[bot]"], cwd=ROOT, check=True)
    subprocess.run(["git","config","user.email","41898282+github-actions[bot]@users.noreply.github.com"], cwd=ROOT, check=True)
    rel = str(path.relative_to(ROOT))
    subprocess.run(["git","add",rel], cwd=ROOT, check=True)
    diff = subprocess.run(["git","diff","--cached","--quiet"], cwd=ROOT)
    if diff.returncode == 1:
        subprocess.run(["git","commit","-m",f"Record Instagram Feed status: {path.stem}"], cwd=ROOT, check=True)
        subprocess.run(["git","push","origin","HEAD:main"], cwd=ROOT, check=True)
    elif diff.returncode != 0:
        raise RuntimeError("Could not inspect staged manifest changes.")

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--date", required=True)
    p.add_argument("--post-id", required=True)
    args = p.parse_args()
    ig = os.getenv("META_IG_USER_ID","").strip()
    token = os.getenv("META_ACCESS_TOKEN","").strip()
    if not ig or not token:
        raise RuntimeError("Missing META_IG_USER_ID or META_ACCESS_TOKEN GitHub Actions secret.")
    path = ROOT / "posts" / f"{args.date}.json"
    if not path.is_file():
        raise RuntimeError(f"Manifest not found: {path}")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    post = next((x for x in manifest.get("posts",[]) if x.get("id") == args.post_id), None)
    if post is None:
        raise RuntimeError(f"Post ID {args.post_id} not found.")
    status = post.get("status")
    if status == "published":
        print(f"Already published: {args.post_id}; skipping.")
        return
    if status == "publishing":
        raise RuntimeError("This post is marked publishing from a previous run. Check Instagram before retrying; automatic retry is blocked to prevent duplicates.")
    if status not in ("queued", "container_ready"):
        raise RuntimeError(f"Post status {status!r} is not publishable.")
    image_url = post.get("image_url","")
    expected = f"https://raw.githubusercontent.com/{os.getenv('GITHUB_REPOSITORY','')}/main/posts/images/{args.date}/"
    if not image_url.startswith(expected) or not image_url.endswith(".jpg"):
        raise RuntimeError("Image URL is not in this repository's expected dated image folder.")
    caption = "\n\n".join(x for x in [post.get("title",""),post.get("description",""),post.get("call_to_action","")," ".join(post.get("hashtags",[]))] if x)
    if len(caption) > 2200:
        raise RuntimeError("Caption exceeds Instagram's 2,200-character limit.")
    if status == "queued":
        created = api("POST", f"{ig}/media", {"image_url":image_url,"caption":caption,"access_token":token})
        container_id = str(created.get("id",""))
        if not container_id:
            raise RuntimeError("Meta did not return a media container ID.")
        post.update(status="container_ready", container_id=container_id)
        save_manifest(path, manifest)
    container_id = post.get("container_id")
    if not container_id:
        raise RuntimeError("No saved Meta container ID.")
    for _ in range(24):
        result = api("GET", container_id, {"fields":"status_code","access_token":token})
        state = result.get("status_code","")
        print(f"Meta container status: {state}")
        if state == "FINISHED":
            break
        if state in ("ERROR","EXPIRED"):
            raise RuntimeError(f"Meta container processing ended with {state}.")
        time.sleep(10)
    else:
        raise RuntimeError("Meta media processing timed out.")
    post["status"] = "publishing"
    save_manifest(path, manifest)
    published = api("POST", f"{ig}/media_publish", {"creation_id":container_id,"access_token":token})
    media_id = str(published.get("id",""))
    if not media_id:
        raise RuntimeError("Meta did not return a published media ID.")
    post.update(status="published", instagram_media_id=media_id, published_at=datetime.now(timezone.utc).isoformat())
    post.pop("container_id", None)
    save_manifest(path, manifest)
    print(f"SUCCESS: published Instagram Feed post {args.post_id}; media ID {media_id}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Feed publishing stopped safely: {exc}", file=sys.stderr)
        raise SystemExit(1)
