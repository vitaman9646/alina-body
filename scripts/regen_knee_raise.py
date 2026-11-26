#!/usr/bin/env python3
"""Перегенер с ПРАВИЛЬНЫМИ мышцами для подъёма колена (сгибатели бедра, не ягодицы)."""
import json, os, time, subprocess, urllib.request

ROOT = "/home/hermes/alina-body"
VIDEO = f"{ROOT}/inbox/vahva-fitness/videos/supported-front-knee-raise.mp4"
OUT = f"{ROOT}/alina-media/vahva/exercise/supported-front-knee-raise-map-v3.jpg"
API = "https://api.kie.ai"
CHAR = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/char"
REF = f"{CHAR}/muscle-map-ref.jpg"
FACE = f"{CHAR}/face-young-1.jpg"

MUSCLES = ("the hip flexors — the iliopsoas and rectus femoris — as ONE coral zone on the front of the "
           "hip crease and the whole front of the upper thigh of the raised leg")
EXCLUDE = ("the buttock, the back of the thigh, the hamstrings, the calf, the neck, or the face")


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
    d = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", VIDEO], text=True).strip()
    frame = f"/tmp/knee-frame.jpg"
    subprocess.run(["ffmpeg", "-y", "-ss", str(float(d) * 0.06), "-i", VIDEO, "-frames:v", "1", "-q:v", "2", frame], check=True, capture_output=True)
    frame_url = up(sb_url, sb_key, frame, "vahva/frames/knee-raise-v3.jpg")
    prompt = (
        "flat vector editorial fitness anatomy illustration, muscle map style. A young athletic woman "
        "performing a standing knee raise with one hand on the wall, side view, full body. CLEAN smooth "
        "closed body contour (one continuous outline, no double lines, no holes). FIVE separate fingers "
        "on each hand. Body fully covered in simplified muscle-group panels filled greige #C9BFAC with "
        "thin dark espresso outline #2B1E12 on light beige skin #E7D7C5. Highlight in solid coral "
        f"#EE7B64 ONLY {MUSCLES}, as one clean connected zone with smooth edges. Do NOT highlight "
        f"{EXCLUDE}. Nude beige sports bra and high-waist shorts, dark brown ponytail. Cream background "
        "#F2F1ED, pale beige wall, taupe floor #CCBFAE with soft oval shadow. The support foot is flat "
        "on the floor. No text, no labels. Muted warm palette, portrait 3:4, minimal."
    )
    inp = {"prompt": prompt, "image_input": [frame_url, REF, FACE], "aspect_ratio": "3:4", "resolution": "1K", "output_format": "jpg"}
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
    up(sb_url, sb_key, OUT, "vahva/exercise/supported-front-knee-raise-map-v3.jpg")
    print("✓", OUT)


if __name__ == "__main__":
    main()
