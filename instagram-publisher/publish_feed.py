#!/usr/bin/env python3
"""Publish one queued four-image Instagram carousel through Meta Graph API."""
from __future__ import annotations
import argparse,json,os,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]
VERSION=os.getenv("META_API_VERSION","v27.0")
BASE=f"https://graph.facebook.com/{VERSION}"

def api(method:str,edge:str,params:dict)->dict:
    url=f"{BASE}/{edge.lstrip('/')}"
    data=urlencode(params).encode()
    if method=="GET":
        url+="?"+data.decode()
        data=None
    req=Request(url,data=data,headers={"Content-Type":"application/x-www-form-urlencoded","User-Agent":"desire-automation/1.0"},method=method)
    try:
        with urlopen(req,timeout=60) as response:
            payload=json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise RuntimeError(f"Meta API HTTP {exc.code}: {exc.read(4000).decode('utf-8',errors='replace')}") from None
    except (URLError,TimeoutError) as exc:
        raise RuntimeError(f"Meta API connection failed: {exc}") from None
    if payload.get("error"):
        err=payload["error"]
        raise RuntimeError(f"Meta API error {err.get('code','?')}: {err.get('message','Unknown error')}")
    return payload

def save(path:Path,manifest:dict)->None:
    path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    subprocess.run(["git","config","user.name","github-actions[bot]"],cwd=ROOT,check=True)
    subprocess.run(["git","config","user.email","41898282+github-actions[bot]@users.noreply.github.com"],cwd=ROOT,check=True)
    subprocess.run(["git","add",str(path.relative_to(ROOT))],cwd=ROOT,check=True)
    diff=subprocess.run(["git","diff","--cached","--quiet"],cwd=ROOT)
    if diff.returncode==1:
        subprocess.run(["git","commit","-m",f"Record Instagram carousel status: {path.stem}"],cwd=ROOT,check=True)
        subprocess.run(["git","push","origin","HEAD:main"],cwd=ROOT,check=True)
    elif diff.returncode!=0:
        raise RuntimeError("Could not inspect staged manifest changes.")

def wait_finished(container_id:str,token:str)->None:
    for _ in range(30):
        result=api("GET",container_id,{"fields":"status_code","access_token":token})
        state=result.get("status_code","")
        print(f"Meta container {container_id}: {state}")
        if state=="FINISHED": return
        if state in ("ERROR","EXPIRED"): raise RuntimeError(f"Meta media processing ended with {state}.")
        time.sleep(10)
    raise RuntimeError(f"Meta processing timed out for container {container_id}.")

def main()->None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--date",required=True)
    parser.add_argument("--post-id",required=True)
    args=parser.parse_args()
    ig=os.getenv("META_IG_USER_ID","").strip()
    token=os.getenv("META_ACCESS_TOKEN","").strip()
    repo=os.getenv("GITHUB_REPOSITORY","").strip()
    if not ig or not token or "/" not in repo:
        raise RuntimeError("Missing META_IG_USER_ID, META_ACCESS_TOKEN, or GITHUB_REPOSITORY.")
    path=ROOT/"posts"/f"{args.date}.json"
    if not path.is_file(): raise RuntimeError(f"Manifest not found: {path}")
    manifest=json.loads(path.read_text(encoding="utf-8"))
    post=next((x for x in manifest.get("posts",[]) if x.get("id")==args.post_id),None)
    if post is None: raise RuntimeError(f"Post {args.post_id} not found.")
    status=post.get("status")
    if status=="published":
        print(f"Already published: {args.post_id}; skipping."); return
    if status=="publishing":
        raise RuntimeError("Post is marked publishing from a previous run. Check Instagram before retrying to prevent duplicates.")
    if status not in ("queued","children_ready","carousel_ready"):
        raise RuntimeError(f"Post status {status!r} is not publishable.")
    urls=post.get("image_urls",[])
    if not isinstance(urls,list) or len(urls)!=4:
        raise RuntimeError("A carousel must contain exactly four image URLs.")
    expected=f"https://raw.githubusercontent.com/{repo}/main/posts/images/{args.date}/"
    if any(not u.startswith(expected) or not u.endswith(".jpg") for u in urls):
        raise RuntimeError("One or more carousel images are outside the expected repository date folder.")
    caption="\n\n".join(x for x in [post.get("title",""),post.get("description",""),post.get("call_to_action","")," ".join(post.get("hashtags",[]))] if x)
    if len(caption)>2200: raise RuntimeError("Caption exceeds Instagram's 2,200-character limit.")
    if status=="queued":
        child_ids=[]
        for index,url in enumerate(urls,1):
            child=api("POST",f"{ig}/media",{"image_url":url,"is_carousel_item":"true","access_token":token})
            cid=str(child.get("id",""))
            if not cid: raise RuntimeError(f"Meta returned no container ID for carousel image {index}.")
            child_ids.append(cid)
            print(f"Created carousel item {index}/4.")
        post.update(status="children_ready",child_container_ids=child_ids)
        save(path,manifest)
        status="children_ready"
    child_ids=post.get("child_container_ids",[])
    if len(child_ids)!=4: raise RuntimeError("Saved carousel child container IDs are incomplete.")
    if status=="children_ready":
        for cid in child_ids: wait_finished(cid,token)
        parent=api("POST",f"{ig}/media",{"media_type":"CAROUSEL","children":",".join(child_ids),"caption":caption,"access_token":token})
        parent_id=str(parent.get("id",""))
        if not parent_id: raise RuntimeError("Meta returned no carousel parent container ID.")
        post.update(status="carousel_ready",carousel_container_id=parent_id)
        save(path,manifest)
    parent_id=post.get("carousel_container_id")
    if not parent_id: raise RuntimeError("Missing saved carousel parent container.")
    wait_finished(parent_id,token)
    post["status"]="publishing"
    save(path,manifest)
    published=api("POST",f"{ig}/media_publish",{"creation_id":parent_id,"access_token":token})
    media_id=str(published.get("id",""))
    if not media_id: raise RuntimeError("Meta did not return a published carousel media ID.")
    post.update(status="published",instagram_media_id=media_id,published_at=datetime.now(timezone.utc).isoformat())
    post.pop("child_container_ids",None)
    post.pop("carousel_container_id",None)
    save(path,manifest)
    print(f"SUCCESS: published four-photo Instagram carousel {args.post_id}; media ID {media_id}")

if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(f"Carousel publishing stopped safely: {exc}",file=sys.stderr)
        raise SystemExit(1)
