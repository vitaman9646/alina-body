#!/usr/bin/env python3
"""Генерит 2 иллюстрации muscle map (старт + пик) с ужесточённым промптом против артефактов."""
import json, os, sys, time, subprocess, urllib.request

ROOT = "/home/hermes/alina-body"
VIDEO_DIR = f"{ROOT}/inbox/vahva-fitness/videos"
FRAME_DIR = f"{ROOT}/alina-media/vahva/frames"
OUT_DIR = f"{ROOT}/alina-media/vahva/exercise"
API = "https://api.kie.ai"
CHAR_BASE = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/char"
REF_URL = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/char/muscle-map-ref.jpg"

# одно упражнение для теста: slug, мышцы, запрет, ракурс
SLUG = "supported-front-knee-raise"
MUSCLES = "the hip flexors (front of the hip and the front of the upper thigh)"
EXCLUDE = "the glutes, the back of the thigh or the calf"
EX_NAME = "standing knee raise with one hand on the wall"

# (label, frac кадра)
POSES = [("start", 0.03), ("peak", 0.06)]

FIX = (
    "CLEAN smooth closed body contour with one continuous outline — no double lines, no holes, "
    "no gaps or tears in the limbs. FIVE separate fingers on each hand, natural relaxed hand shape. "
    "Both hands clearly visible and anatomically correct. Body fully covered in simplified "
    "muscle-group panels (deltoids, arms, abs, quads, calves) filled in greige #C9BFAC with thin dark "
    "espresso outline #2B1E12, over light beige skin #E7D7C5. Highlight in solid coral #EE7B64 ONLY "
    "the working muscles: {muscles}, as ONE clean connected zone with smooth edges and a thin dark "
    "outline; the coral must NOT cross the neck, face, joints, or the background. Do NOT highlight "
    "{exclude}. Nude beige sports bra and high-waist shorts, dark brown ponytail. Cream background "
    "#F2F1ED, pale beige wall on the left #E7E3D8, taupe floor #CCBFAE with a soft oval shadow under "
    "the foot. No text, no labels, no arrows, no extra elements. Muted warm palette, subtle paper "
    "grain, portrait 3:4, minimal, elegant, flat vector editorial fitness anatomy illustration."
)


def load_key():
    for line in open(os.path.expanduser("~/credentials/kie.env")):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            return line.split("=", 1)[1].strip()


def sb_creds():
    u = k = None
    for line in open(os.path.expanduser("~/credentials/threads.env")):
        line = line.strip()
        if line.startswith("SUPABASE_URL="):
            u = line.split("=", 1)[1].strip()
        if line.startswith("SUPABASE_SERVICE_ROLE_KEY="):
            k = line.split("=", 1)[1].strip()
    return u, k


def upload(sb_url, sb_key, src, obj):
    data = open(src, "rb").read()
    req = urllib.request.Request(f"{sb_url}/storage/v1/object/alina-media/{obj}", data=data,
        method="POST", headers={"apikey": sb_key, "Authorization": "Bearer " + sb_key,
                                "Content-Type": "image/jpeg", "x-upsert": "true"})
    urllib.request.urlopen(req, timeout=120)
    return f"{sb_url}/storage/v1/object/public/alina-media/{obj}"


def extract(slug, frac, label):
    video = os.path.join(VIDEO_DIR, slug + ".mp4")
    d = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                 "format=duration", "-of", "csv=p=0", video], text=True).strip()
    out = os.path.join(FRAME_DIR, f"{slug}-{label}.jpg")
    subprocess.run(["ffmpeg", "-y", "-ss", str(float(d) * frac), "-i", video, "-frames:v", "1",
                    "-q:v", "2", out], check=True, capture_output=True)
    return out


def gen(key, frame_url, face_url):
    prompt = f"A young athletic woman performing a {EX_NAME}, side view, full body. " + \
             FIX.format(muscles=MUSCLES, exclude=EXCLUDE)
    inp = {"prompt": prompt, "image_input": [frame_url, REF_URL, face_url],
           "aspect_ratio": "3:4", "resolution": "1K", "output_format": "jpg"}
    req = urllib.request.Request(API + "/api/v1/jobs/createTask",
        data=json.dumps({"model": "nano-banana-2", "input": inp}).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    r = json.loads(urllib.request.urlopen(req, timeout=60).read())
    tid = (r.get("data") or {}).get("taskId")
    if not tid:
        return None
    t0 = time.time()
    while time.time() - t0 < 300:
        time.sleep(6)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(
            API + f"/api/v1/jobs/recordInfo?taskId={tid}",
            headers={"Authorization": "Bearer " + key}), timeout=60).read()).get("data", {})
        st = d.get("state")
        if st == "success":
            return (d["response"].get("resultUrls") or [None])[0]
        if st == "fail":
            return None
    return None


def main():
    key = load_key()
    sb_url, sb_key = sb_creds()
    face = f"{CHAR_BASE}/face-young-1.jpg"
    results = {}
    for label, frac in POSES:
        frame = extract(SLUG, frac, label)
        frame_url = upload(sb_url, sb_key, frame, f"vahva/frames/{SLUG}-{label}.jpg")
        url = gen(key, frame_url, face)
        if not url:
            print(f"{label}: fail")
            continue
        local = os.path.join(OUT_DIR, f"{SLUG}-map-{label}.jpg")
        urllib.request.urlretrieve(url, local)
        pub = upload(sb_url, sb_key, local, f"vahva/exercise/{SLUG}-map-{label}.jpg")
        results[label] = {"local": local, "public": pub}
        print(f"✓ {label}: {pub}")
        time.sleep(2)
    json.dump(results, open(f"{ROOT}/content/muscle_2pose_results.json", "w"), ensure_ascii=False, indent=2)
    print("готово:", len(results))


if __name__ == "__main__":
    main()
