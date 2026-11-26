#!/usr/bin/env python3
"""Отведение в сторону v4: короткая зона средней ягодичной (нейтральный референс)."""
import json, os, time, urllib.request, subprocess

ROOT = "/home/hermes/alina-body"
API = "https://api.kie.ai"
SB = "https://tmzoyfhcajnukqotqspp.supabase.co"
CHAR = f"{SB}/storage/v1/object/public/alina-media/char"
FACE = f"{CHAR}/face-young-1.jpg"
NEU = f"{CHAR}/muscle-map-neutral.jpg"
OUT_DIR = f"{ROOT}/alina-media/vahva/exercise"
VIDEO = f"{ROOT}/inbox/vahva-fitness/videos/supported-side-leg-raise.mp4"

STYLE = (
    "flat vector editorial fitness anatomy illustration, muscle map style. A young athletic woman "
    "{pose}, full body. CLEAN smooth closed body contour (one continuous outline, no double lines, no "
    "holes). FIVE separate fingers on each hand. Body fully covered in simplified muscle-group panels "
    "filled greige #C9BFAC with thin dark espresso outline #2B1E12 on light beige skin #E7D7C5. "
    "Highlight in solid coral #EE7B64 ONLY {muscles}, as one clean connected zone with smooth hard "
    "edges, following the existing panel polygon. Do NOT highlight {exclude}. Nude beige sports bra "
    "and high-waist shorts, dark brown ponytail. Cream background #F2F1ED, pale beige wall, taupe "
    "floor #CCBFAE with a soft oval shadow. No text, no labels. Muted warm palette, portrait 3:4, minimal."
)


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


def main():
    d = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", VIDEO], text=True).strip()
    f = "/tmp/frame-sideleg-v4.jpg"
    subprocess.run(["ffmpeg", "-y", "-ss", str(float(d) * 0.06), "-i", VIDEO, "-frames:v", "1", "-q:v", "2", f], check=True, capture_output=True)
    fu = up(SB_URL, SB_KEY, f, "vahva/frames/supported-side-leg-raise-v4.jpg")
    prompt = STYLE.format(
        pose="standing with one hand on the wall and raising one leg straight out to the side, front view",
        muscles="the gluteus medius — a SHORT coral patch on the UPPER outer hip only, from the top of the pelvis down just a couple of finger-widths, staying above the middle of the hip",
        exclude="the outer thigh, the IT band, the vastus lateralis, the support leg, the calf, the neck, or the face",
    )
    url = gen([fu, NEU, FACE], prompt)
    out = f"{OUT_DIR}/supported-side-leg-raise-map-v4.jpg"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    urllib.request.urlretrieve(url, out)
    up(SB_URL, SB_KEY, out, "vahva/exercise/supported-side-leg-raise-map-v4.jpg")
    print("✓", out, flush=True)


if __name__ == "__main__":
    main()
