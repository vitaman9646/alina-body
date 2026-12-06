#!/usr/bin/env python3
"""Тест edit-моделей: один и тот же редакт через несколько моделей.
Запуск: python3 scripts/test_edit_models.py
"""
import json, os, time, urllib.request

API = "https://api.kie.ai"
INPUT_URL = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/vahva/exercise/supported-side-leg-raise-peak-v2.jpg"
PROMPT = ("Lower the lifted leg down to the starting position: standing tall with both feet together, "
          "one hand on the wall, side view. ONE single full-body figure only, no split panel, no duplicate "
          "figure, no extra limb. Same woman, same outfit, same colors, same background, same muscle-map "
          "style, NO coral or red anywhere.")

MODELS = [
    ("google/nano-banana-edit", "test_edit_nanobanana-edit.jpg"),
    ("gpt-image-2-image-to-image", "test_edit_gpt-image-2.jpg"),
    ("bytedance/seedream-v4-edit", "test_edit_seedream-v4.jpg"),
]
OUT_DIR = "/home/hermes/alina-body/alina-media/vahva/exercise"


def key():
    for l in open(os.path.expanduser("~/credentials/kie.env")):
        l = l.strip()
        if "=" in l and not l.startswith("#"):
            return l.split("=", 1)[1].strip()


def gen(model, prompt):
    inp = {"prompt": prompt, "image_input": [INPUT_URL], "aspect_ratio": "3:4", "resolution": "1K", "output_format": "jpg"}
    r = urllib.request.Request(API + "/api/v1/jobs/createTask", data=json.dumps({"model": model, "input": inp}).encode(),
        headers={"Authorization": "Bearer " + K, "Content-Type": "application/json"})
    rr = json.loads(urllib.request.urlopen(r, timeout=60).read())
    tid = (rr.get("data") or {}).get("taskId")
    if not tid:
        return None, "createTask: " + json.dumps(rr)[:200]
    for _ in range(60):
        time.sleep(7)
        dd = json.loads(urllib.request.urlopen(urllib.request.Request(API + f"/api/v1/jobs/recordInfo?taskId={tid}",
            headers={"Authorization": "Bearer " + K}), timeout=60).read()).get("data", {})
        if dd.get("state") == "success":
            return (dd["response"].get("resultUrls") or [None])[0], None
        if dd.get("state") == "fail":
            return None, "fail: " + json.dumps(dd)[:200]
    return None, "timeout"


def main():
    global K
    K = key()
    for model, fname in MODELS:
        print(f"[{model}] …", flush=True)
        url, err = gen(model, PROMPT)
        if err:
            print(f"  ❌ {err}", flush=True)
            continue
        out = f"{OUT_DIR}/{fname}"
        urllib.request.urlretrieve(url, out)
        print(f"  ✓ {out} ({os.path.getsize(out)} bytes)", flush=True)


if __name__ == "__main__":
    main()
