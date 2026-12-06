#!/usr/bin/env python3
"""Сжатие + загрузка обложки курса «Зимние 15 минут» в Supabase Storage."""
import io, os, urllib.request
from PIL import Image

env = {}
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k] = v.strip()
SUPA = env["SUPABASE_URL"].rstrip("/")
SKEY = env["SUPABASE_SERVICE_ROLE_KEY"]

src = "/tmp/winter-cover.jpg"
im = Image.open(src).convert("RGB")
im.thumbnail((1200, 1600))
buf = io.BytesIO()
im.save(buf, "JPEG", quality=82, optimize=True, progressive=True)
data = buf.getvalue()

url = f"{SUPA}/storage/v1/object/alina-media/course/winter-cover.jpg"
req = urllib.request.Request(url, data=data, method="POST", headers={
    "Authorization": "Bearer " + SKEY, "apikey": SKEY,
    "Content-Type": "image/jpeg", "x-upsert": "true"})
urllib.request.urlopen(req, timeout=120).read()
print("uploaded", len(data) // 1024, "KB", im.size)
print(f"{SUPA}/storage/v1/object/public/alina-media/course/winter-cover.jpg")
