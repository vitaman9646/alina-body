#!/usr/bin/env python3
"""Тест анимации: kling-3.0-omni/reference-to-video из иллюстраций muscle map."""
import json, os, time, urllib.request

ROOT = "/home/hermes/alina-body"
API = "https://api.kie.ai"
OUT_DIR = f"{ROOT}/alina-media/vahva/animation"
MODEL = "kling-3.0-omni/reference-to-video"

TEST = [
    ("supported-front-knee-raise", "the woman raises her right knee up toward her chest and lowers it back down, smooth controlled motion, repeating the movement"),
    ("supported-donkey-kick", "the woman kicks her leg back and up behind her, then returns it to the start position, smooth repeated motion"),
]


def load_key():
    for line in open(os.path.expanduser("~/credentials/kie.env")):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            return line.split("=", 1)[1].strip()


def req(url, payload=None):
    h = {"Authorization": "Bearer " + KEY}
    d = None
    if payload is not None:
        h["Content-Type"] = "application/json"; d = json.dumps(payload).encode()
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, data=d, headers=h), timeout=180).read())


def main():
    global KEY
    KEY = load_key()
    os.makedirs(OUT_DIR, exist_ok=True)
    res = json.load(open(f"{ROOT}/content/muscle_map_results.json"))
    by_slug = {r["slug"]: r["public"] for r in res}

    for slug, motion in TEST:
        img = by_slug.get(slug)
        if not img:
            print(f"{slug}: нет иллюстрации, скип")
            continue
        print(f"=== {slug} ===")
        r = req(f"{API}/api/v1/jobs/createTask", {
            "model": MODEL,
            "input": {"prompt": motion, "image_urls": [img], "duration": 5,
                      "aspect_ratio": "9:16", "output_format": "mp4"},
        })
        tid = (r.get("data") or {}).get("taskId")
        if not tid:
            print("  createTask:", json.dumps(r, ensure_ascii=False)[:200])
            continue
        url = None
        for _ in range(60):
            time.sleep(8)
            info = req(f"{API}/api/v1/jobs/recordInfo?taskId={tid}")
            d = info.get("data", {})
            st = d.get("state")
            if st == "success":
                url = (d.get("response", {}).get("resultUrls") or [None])[0]
                break
            if st == "fail":
                print("  fail:", d.get("failMsg") or d.get("failCode"))
                break
            print("  state:", st, flush=True)
        if not url:
            print("  timeout")
            continue
        out = os.path.join(OUT_DIR, f"{slug}.mp4")
        urllib.request.urlretrieve(url, out)
        print("  ✓", out, f"({os.path.getsize(out)} bytes)")


if __name__ == "__main__":
    main()
