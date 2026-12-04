#!/usr/bin/env python3
"""Build one four-photo Instagram carousel manifest."""
from __future__ import annotations
import argparse, json, os
from datetime import date
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
REPO=os.getenv("GITHUB_REPOSITORY","").strip()
if not REPO or "/" not in REPO:
    raise SystemExit("GITHUB_REPOSITORY must be owner/repository.")
p=argparse.ArgumentParser()
p.add_argument("--date",required=True)
p.add_argument("--slot",choices=("morning","evening"),required=True)
p.add_argument("--images",nargs=4,required=True,help="Exactly four generated 1080x1350 JPEGs")
a=p.parse_args()
day=date.fromisoformat(a.date).isoformat()
slot_no="01" if a.slot=="morning" else "02"
post_id=f"{day}-{slot_no}"
manifest_path=ROOT/"posts"/f"{day}.json"
manifest={"date":day,"posts":[]}
if manifest_path.exists():
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("date")!=day or not isinstance(manifest.get("posts"),list):
        raise SystemExit("Existing daily manifest is malformed; refusing to overwrite.")
if any(x.get("id")==post_id for x in manifest["posts"]):
    raise SystemExit(f"Post {post_id} already exists; refusing to create a duplicate.")
image_urls=[]
for i,source in enumerate(a.images,1):
    src=Path(source)
    if not src.is_file(): raise SystemExit(f"Generated image missing: {src}")
    with Image.open(src) as im:
        if im.format!="JPEG" or im.size!=(1080,1350):
            raise SystemExit(f"{src} must be a 1080x1350 JPEG; got {im.format} {im.size}")
        im.verify()
    if src.stat().st_size>8*1024*1024: raise SystemExit(f"{src} exceeds 8 MB.")
    relative=f"posts/images/{day}/{slot_no}-{i:02d}.jpg"
    target=ROOT/relative
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(src.read_bytes())
    image_urls.append(f"https://raw.githubusercontent.com/{REPO}/main/{relative}")
captions={
 "morning":("ఉదయపు వెలుగులో నాలుగు అందమైన లుక్స్ 🌸","సహజమైన అందం, సింపుల్ స్టైల్, ఆత్మవిశ్వాసం — ఈ నాలుగు ఫోటోల్లో మీకు నచ్చిన లుక్ ఏది?","మీ ఫేవరెట్ ఫోటో నంబర్ కామెంట్ చేయండి ❤️"),
 "evening":("సాయంత్రపు వెలుగులో నాలుగు అందమైన స్టైల్స్ ✨","సొగసైన రంగులు, సహజమైన పోజులు, ప్రశాంతమైన అందం — ప్రతి ఫోటోలో ఒక ప్రత్యేకమైన భావం.","ఈ నాలుగింటిలో మీకు ఏది బాగా నచ్చింది? ❤️")
}
title,description,cta=captions[a.slot]
post={"id":post_id,"slot":a.slot,"status":"queued","topic":"indian-sleeveless-blouse-fashion","language":"te","title":title,"description":description,"call_to_action":cta,"hashtags":["#TeluguInstagram","#IndianFashion","#SleevelessBlouse","#NaturalBeauty","#IndianStyle"],"image_urls":image_urls,"alt_text":"నాలుగు వేర్వేరు సహజమైన స్లీవ్‌లెస్ బ్లౌజ్ ఫ్యాషన్ ఫోటోలు; ప్రతి చిత్రంలో వయోజన భారతీయ మహిళ.","is_factual":False,"sources":[]}
manifest["posts"].append(post)
manifest_path.parent.mkdir(parents=True,exist_ok=True)
manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(f"Prepared {a.slot} four-photo carousel {post_id}.")
