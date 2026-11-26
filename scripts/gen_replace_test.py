#!/usr/bin/env python3
"""Два теста: (1) замена фона на wan, (2) дешёвая модель seedance-2-mini."""
import json, os, time, urllib.request

ROOT = "/home/hermes/alina-body"
API = "https://api.kie.ai"
CLIP = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/vahva/clips/knee-raise.mp4"
ILL = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/vahva/exercise/supported-front-knee-raise-map-peak.jpg"
OUT_DIR = f"{ROOT}/alina-media/vahva/animation"

BG_PROMPT = (
    "Replace the man in the video with the flat illustrated woman from the reference image, keeping her "
    "flat vector muscle-map style. Also replace the ENTIRE background with a plain cream-colored wall "
    "(#F2F1ED) and a simple light taupe floor, minimalist studio, no gym equipment, no other people, "
    "no text."
)


def load_key():
    for line in open(os.path.expanduser("~/credentials/kie.env")):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            return line.split("=", 1)[1].strip()


def run(key, model, inp, out_name, timeout_polls=90):
    req = urllib.request.Request(API + "/api/v1/jobs/createTask",
        data=json.dumps({"model": model, "input": inp}).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    r = json.loads(urllib.request.urlopen(req, timeout=60).read())
    tid = (r.get("data") or {}).get("taskId")
    if not tid:
        print(f"[{model}] createTask ERR:", json.dumps(r, ensure_ascii=False)[:200])
        return
    url = None
    for _ in range(timeout_polls):
        time.sleep(8)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(
            API + f"/api/v1/jobs/recordInfo?taskId={tid}",
            headers={"Authorization": "Bearer " + key}), timeout=60).read()).get("data", {})
        st = d.get("state")
        if st == "success":
            url = (d.get("response", {}).get("resultUrls") or [None])[0]
            break
        if st == "fail":
            print(f"[{model}] fail:", json.dumps(d, ensure_ascii=False)[:200])
            return
    if not url:
        print(f"[{model}] timeout")
        return
    out = os.path.join(OUT_DIR, out_name)
    urllib.request.urlretrieve(url, out)
    print(f"[{model}] ✓ {out} ({os.path.getsize(out)} bytes)")


def main():
    key = load_key()
    # 1. wan с заменой фона
    run(key, "wan/2-2-animate-replace",
        {"video_url": CLIP, "image_url": ILL, "resolution": "720p", "prompt": BG_PROMPT},
        "knee-raise-replace-bg.mp4")
    time.sleep(2)
    # 2. дешёвая seedance-2-mini (video-to-video)
    run(key, "bytedance/seedance-2-mini",
        {"video_url": CLIP, "image_url": ILL, "resolution": "480p", "prompt": BG_PROMPT},
        "knee-raise-seedance-mini.mp4")


if __name__ == "__main__":
    main()
