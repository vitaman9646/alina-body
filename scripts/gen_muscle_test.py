#!/usr/bin/env python3
"""Генерит иллюстрации упражнений в стиле «muscle map» (референс владельца).

Стиль: всё тело в упрощённых анатомических панелях мышц, рабочие мышцы залиты
коралловым #EE7B64, нюдовая одежда, кремовый фон, тонкий эспрессо-контур.
Референс стиля (картинка владельца) загружается в Supabase и подаётся в image_input
вместе с кадром видео (поза).

Запуск: python3 scripts/gen_muscle_test.py
"""
import json, os, sys, time, subprocess, urllib.request

ROOT = "/home/hermes/alina-body"
VIDEO_DIR = f"{ROOT}/inbox/vahva-fitness/videos"
FRAME_DIR = f"{ROOT}/alina-media/vahva/frames"
OUT_DIR = f"{ROOT}/alina-media/vahva/exercise"
API = "https://api.kie.ai"
CHAR_BASE = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/char"
REF_LOCAL = "/home/hermes/.hermes/cache/images/img_4d927441963d.jpg"

# (slug, рабочие мышцы EN, что НЕ подсвечивать EN)
TEST = [
    ("supported-front-knee-raise",
     "the hip flexors (front of the hip and the front of the upper thigh)",
     "the glutes, the back of the thigh or the calf"),
    ("supported-donkey-kick",
     "the gluteus maximus and the hamstrings of the working leg",
     "the support leg, the lower back or the calf"),
    ("conventional-press",
     "the deltoids, triceps and trapezius",
     "the biceps, chest or forearms"),
]

STYLE = (
    "flat vector editorial fitness anatomy illustration, muscle map style. The woman's body is fully "
    "covered in simplified muscle-group panels (deltoids, arms, abs, quads, calves) filled in greige "
    "#C9BFAC with thin dark espresso outline #2B1E12, over light beige skin #E7D7C5. "
    "Highlight in solid coral red #EE7B64 ONLY the working muscles: {muscles}, with thin dark outline "
    "and a few fiber strokes. Do NOT highlight {exclude}. Nude beige sports bra and high-waist shorts, "
    "dark brown ponytail. Cream background #F2F1ED, pale beige wall on the left #E7E3D8, taupe floor "
    "#CCBFAE with a soft oval shadow under the foot. No text, no labels, no arrows. Muted warm palette, "
    "subtle paper grain, generous negative space, portrait 3:4, minimal, elegant."
)


def load_key():
    for line in open(os.path.expanduser("~/credentials/kie.env")):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            return line.split("=", 1)[1].strip()
    raise SystemExit("нет ключа")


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


def extract_frame(slug, frac=0.06):
    video = os.path.join(VIDEO_DIR, slug + ".mp4")
    d = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                 "format=duration", "-of", "csv=p=0", video], text=True).strip()
    out = os.path.join(FRAME_DIR, f"{slug}-muscle.jpg")
    ss = float(d) * frac
    subprocess.run(["ffmpeg", "-y", "-ss", str(ss), "-i", video, "-frames:v", "1",
                    "-q:v", "2", out], check=True, capture_output=True)
    return out


def gen(key, ex_name, muscles, exclude, frame_url, ref_url, face_url):
    prompt = STYLE.format(muscles=muscles, exclude=exclude)
    prompt = (f"flat vector editorial fitness anatomy illustration, muscle map style. A young athletic "
              f"woman performing a {ex_name}, side view, full body. " + prompt)
    inp = {"prompt": prompt, "image_input": [frame_url, ref_url, face_url],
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
    os.makedirs(FRAME_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    face = f"{CHAR_BASE}/face-young-1.jpg"
    # загрузить референс стиля в Supabase (один раз)
    ref_url = upload(sb_url, sb_key, REF_LOCAL, "char/muscle-map-ref.jpg")
    print("референс стиля:", ref_url)
    results = []
    for slug, muscles, exclude in TEST:
        print(f"=== {slug} ===")
        frame = extract_frame(slug)
        frame_url = upload(sb_url, sb_key, frame, f"vahva/frames/{slug}-muscle.jpg")
        url = gen(key, slug.replace("-", " "), muscles, exclude, frame_url, ref_url, face)
        if not url:
            print("  !! fail")
            continue
        local = os.path.join(OUT_DIR, f"{slug}-map.jpg")
        urllib.request.urlretrieve(url, local)
        pub = upload(sb_url, sb_key, local, f"vahva/exercise/{slug}-map.jpg")
        results.append((slug, local, pub))
        print(f"  ✓ {pub}")
        time.sleep(2)
    json.dump([{"slug": s, "local": l, "public": p} for s, l, p in results],
              open(f"{ROOT}/content/muscle_map_results.json", "w"), ensure_ascii=False, indent=2)
    print(f"\nготово: {len(results)}")


if __name__ == "__main__":
    main()
