#!/usr/bin/env python3
"""Докачка pryaniki: пропускает файлы с верным размером, part3 докачивает по Range."""
import re, os, sys, urllib.parse
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
URL = "https://cloud.mail.ru/public/i3Ex/nq2u7yjmT"
OUT = "/home/hermes/alina-body/inbox/pryaniki"
WEBS = "i3Ex/nq2u7yjmT"

s = requests.Session()
s.headers.update({"User-Agent": UA})

r = s.get(URL, timeout=60)
m = re.search(r'"weblink_get"[^}]*"url"\s*:\s*"([^"]+)"', r.text)
assert m, "weblink_get not found"
wg = m.group(1)

data = s.get("https://cloud.mail.ru/api/v4/public/list",
             params={"weblink": WEBS, "sort": "name", "order": "asc",
                     "offset": "0", "limit": "500", "version": "4"}, timeout=60).json()
items = data.get("list", []) or (data.get("body", {}) or {}).get("list", [])

def dl_url(wl):
    safe = "/".join(urllib.parse.quote(p, safe="") for p in wl.split("/"))
    return f"{wg}/{safe}"

for it in items:
    if it.get("type") != "file":
        continue
    name = it["name"]
    size = it.get("size", 0)
    dest = os.path.join(OUT, name)
    have = os.path.getsize(dest) if os.path.exists(dest) else 0
    if have == size and size > 0:
        print(f"SKIP (полный): {name}")
        continue
    print(f"DOWNLOAD: {name} (have {have} / need {size})")
    headers = {}
    mode = "wb"
    if 0 < have < size:
        headers["Range"] = f"bytes={have}-"
        mode = "ab"
    url = dl_url(it["weblink"])
    rr = s.get(url, headers=headers, stream=True, timeout=120)
    if "html" in rr.headers.get("Content-Type", "").lower():
        mm = re.search(r'https?://[^"\'\s]+datacloudmail[^"\'\s]+', rr.text[:30000])
        if mm:
            rr = s.get(mm.group(0), headers=headers, stream=True, timeout=120)
    with open(dest, mode) as f:
        for chunk in rr.iter_content(65536):
            f.write(chunk)
    got = os.path.getsize(dest)
    print(f"  -> {got}/{size} {'OK' if got == size else 'НЕДОКАЧАНО'}")
print("DONE")
