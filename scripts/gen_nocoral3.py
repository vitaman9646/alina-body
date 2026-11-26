#!/usr/bin/env python3
"""Этап 1 прототипа: чистые muscle-map БЕЗ коралла (3 упражнения).

Панели все greige — подсветку наложим кодом (flood-fill по контуру панели).
"""
import json, os, time, urllib.request, subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = "/home/hermes/alina-body"
API = "https://api.kie.ai"
SB = "https://tmzoyfhcajnukqotqspp.supabase.co"
CHAR = f"{SB}/storage/v1/object/public/alina-media/char"
FACE = f"{CHAR}/face-young-1.jpg"
NEU = f"{CHAR}/muscle-map-neutral.jpg"
OUT_DIR = f"{ROOT}/alina-media/vahva/exercise"

CLEAN_STYLE = (
    "flat vector editorial fitness anatomy illustration, muscle map style. A young athletic woman "
    "{pose}, full body. CLEAN smooth closed body contour (one continuous outline, no double lines, no "
    "holes). FIVE separate fingers on each hand. Body fully covered in simplified muscle-group panels "
    "ALL filled greige #C9BFAC with thin dark espresso outline #2B1E12 on light beige skin #E7D7C5. "
    "NO coral or red highlight anywhere — every single muscle panel is greige. Nude beige sports bra "
    "and high-waist shorts, dark brown ponytail. Cream background #F2F1ED, pale beige wall, taupe "
    "floor #CCBFAE with a soft oval shadow. No text, no labels, no arrows. Muted warm palette, "
    "portrait 3:4, minimal."
)

EXERCISES = [
    {"slug": "supported-side-leg-raise", "video": "inbox/vahva-fitness/videos/supported-side-leg-raise.mp4",
     "pose": "standing with one hand on the wall and raising one leg straight out to the side, front view"},
    {"slug": "supported-front-knee-raise", "video": "inbox/vahva-fitness/videos/supported-front-knee-raise.mp4",
     "pose": "standing on one leg performing a knee raise with one hand on the wall, side view"},
    {"slug": "supported-donkey-kick", "video": "inbox/vahva-fitness/videos/supported-donkey-kick.mp4",
     "pose": "on hands and knees kicking one leg back and up, side view"},
]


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


K = key(); SB_URL, SB_KEY = sb()


def gen(images, prompt):
    inp = {"prompt": prompt, "image_input": images, "aspect_ratio": "3:4", "resolution": "1K", "output_format": "jpg"}
    r = urllib.request.Request(API + "/api/v1/jobs/createTask", data=json.dumps({"model": "nano-banana-2", "input": inp}).encode(),
        headers={"Authorization": "Bearer " + K, "Content-Type": "application/json"})
    rr = json.loads(urllib.request.urlopen(r, timeout=60).read())
    tid = (rr.get("data") or {}).get("taskId")
    if not tid:
        raise RuntimeError("createTask: " + json.dumps(rr)[:200])
    for _ in range(60):
        time.sleep(7)
        dd = json.loads(urllib.request.urlopen(urllib.request.Request(API + f"/api/v1/jobs/recordInfo?taskId={tid}",
            headers={"Authorization": "Bearer " + K}), timeout=60).read()).get("data", {})
        if dd.get("state") == "success":
            return (dd["response"].get("resultUrls") or [None])[0]
        if dd.get("state") == "fail":
            raise RuntimeError("gen failed")
    raise RuntimeError("timeout")


def frame_url(ex):
    d = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ex["video"]], text=True).strip()
    f = f"/tmp/nocoral-{ex['slug']}.jpg"
    subprocess.run(["ffmpeg", "-y", "-ss", str(float(d) * 0.06), "-i", ex["video"], "-frames:v", "1", "-q:v", "2", f], check=True, capture_output=True)
    return up(SB_URL, SB_KEY, f, f"vahva/frames/{ex['slug']}-nocoral.jpg")


def do(ex):
    fu = frame_url(ex)
    prompt = CLEAN_STYLE.format(pose=ex["pose"])
    url = gen([fu, NEU, FACE], prompt)
    out = f"{OUT_DIR}/{ex['slug']}-nocoral-v1.jpg"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    urllib.request.urlretrieve(url, out)
    up(SB_URL, SB_KEY, out, f"vahva/exercise/{ex['slug']}-nocoral-v1.jpg")
    return out


def main():
    res = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(do, e): e for e in EXERCISES}
        for f in as_completed(futs):
            e = futs[f]
            res[e["slug"]] = f.result()
            print("✓", e["slug"], flush=True)
    json.dump(res, open(f"{ROOT}/content/nocoral3.json", "w"), ensure_ascii=False, indent=2)
    print("ГОТОВО", flush=True)


if __name__ == "__main__":
    main()
