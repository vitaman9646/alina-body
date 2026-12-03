#!/usr/bin/env python3
"""Сжать обложку курса до 1200px и залить в Supabase + сохранить 2K-оригинал локально."""
import os, io, json, urllib.request
from PIL import Image

SB_URL = SB_KEY = None
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if line.startswith("SUPABASE_URL="):
        SB_URL = line.split("=", 1)[1].strip()
    if line.startswith("SUPABASE_SERVICE_ROLE_KEY="):
        SB_KEY = line.split("=", 1)[1].strip()

SRC = "/tmp/antiotek-cover.jpg"
LOCAL_2K = "/home/hermes/alina-body/alina-media/antiotek/cover-2k.jpg"
BUCKET_PATH = "alina-media/svezhee-litso/cover.jpg"

os.makedirs(os.path.dirname(LOCAL_2K), exist_ok=True)

img = Image.open(SRC).convert("RGB")
print("orig size:", img.size)

# сохранить 2K-оригинал локально
img.save(LOCAL_2K, quality=95)
print("2K saved:", LOCAL_2K)

# сжать до 1200px по длинной стороне
img.thumbnail((1200, 1200), Image.LANCZOS)
buf = io.BytesIO()
img.save(buf, "JPEG", quality=82, optimize=True, progressive=True)
web = buf.getvalue()
print("web size:", img.size, len(web), "bytes")

# залить в Supabase storage (upsert)
url = f"{SB_URL}/storage/v1/object/{BUCKET_PATH}"
req = urllib.request.Request(url, data=web, method="POST",
    headers={"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY,
             "Content-Type": "image/jpeg", "x-upsert": "true"})
resp = urllib.request.urlopen(req, timeout=60)
print("upload status:", resp.status)
print("public URL:", f"{SB_URL}/storage/v1/object/public/{BUCKET_PATH}")
