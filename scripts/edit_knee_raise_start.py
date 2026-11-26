#!/usr/bin/env python3
"""Редактирование канонической иллюстрации: пик → исходное положение (нога вниз).

Вход — каноническая иллюстрация (без референса и видео). Меняется только поза.
"""
import json, os, time, urllib.request

ROOT = "/home/hermes/alina-body"
SRC = f"{ROOT}/alina-media/vahva/exercise/supported-front-knee-raise-map-v3.jpg"
OUT = f"{ROOT}/alina-media/vahva/exercise/supported-front-knee-raise-start-v1.jpg"
API = "https://api.kie.ai"


def key():
    for l in open(os.path.expanduser("~/credentials/kie.env")):
        l = l.strip()
        if "=" in l and not l.startswith("#"):
            return l.split("=", 1)[1].strip()


def sb():
    u = k = None
    for l in open(os.path.expanduser("~/credentials/threads.env")):
        l = l.strip()
        if l.startswith("SUPABASE_URL="): u = l.split("=", 1)[1].strip()
        if l.startswith("SUPABASE_SERVICE_ROLE_KEY="): k = l.split("=", 1)[1].strip()
    return u, k


def up(sb_url, sb_key, src, obj):
    data = open(src, "rb").read()
    r = urllib.request.Request(f"{sb_url}/storage/v1/object/alina-media/{obj}", data=data, method="POST",
        headers={"apikey": sb_key, "Authorization": "Bearer " + sb_key, "Content-Type": "image/jpeg", "x-upsert": "true"})
    urllib.request.urlopen(r, timeout=120)
    return f"{sb_url}/storage/v1/object/public/alina-media/{obj}"


def main():
    k = key(); sb_url, sb_key = sb()
    src_url = up(sb_url, sb_key, SRC, "vahva/exercise/supported-front-knee-raise-map-v3.jpg")
    prompt = (
        "Edit this exact image: the raised right leg is now LOWERED down so the foot returns to the "
        "floor, standing with both feet flat and together (the starting position before the knee raise). "
        "Keep EVERYTHING ELSE identical: same woman, same flat vector muscle-map illustration style, same "
        "coral highlight on the hip flexors and front thigh, same colors, same cream background, same "
        "camera angle, same hand on the wall. Only the leg position changes."
    )
    inp = {"prompt": prompt, "image_input": [src_url], "aspect_ratio": "3:4", "resolution": "1K", "output_format": "jpg"}
    r = urllib.request.Request(API + "/api/v1/jobs/createTask", data=json.dumps({"model": "nano-banana-2", "input": inp}).encode(),
        headers={"Authorization": "Bearer " + k, "Content-Type": "application/json"})
    rr = json.loads(urllib.request.urlopen(r, timeout=60).read())
    tid = (rr.get("data") or {}).get("taskId")
    if not tid:
        print("ERR", json.dumps(rr)[:200]); return
    url = None
    for _ in range(40):
        time.sleep(8)
        dd = json.loads(urllib.request.urlopen(urllib.request.Request(API + f"/api/v1/jobs/recordInfo?taskId={tid}",
            headers={"Authorization": "Bearer " + k}), timeout=60).read()).get("data", {})
        if dd.get("state") == "success":
            url = (dd["response"].get("resultUrls") or [None])[0]; break
        if dd.get("state") == "fail":
            print("FAIL"); return
    if not url:
        print("TIMEOUT"); return
    urllib.request.urlretrieve(url, OUT)
    up(sb_url, sb_key, OUT, "vahva/exercise/supported-front-knee-raise-start-v1.jpg")
    print("✓", OUT)


if __name__ == "__main__":
    main()
