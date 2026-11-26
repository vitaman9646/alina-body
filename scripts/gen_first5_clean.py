#!/usr/bin/env python3
"""Чистовые 5 первых упражнений — muscle-map БЕЗ текста, единый нейтральный референс.

Только поза + подсветка рабочих мышц. Без старт-позиций, без аннотаций.
Запуск: .venv-tts/bin/python scripts/gen_first5_clean.py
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

STYLE = (
    "flat vector editorial fitness anatomy illustration, muscle map style. A young athletic woman "
    "{pose}, full body. CLEAN smooth closed body contour (one continuous outline, no double lines, no "
    "holes). FIVE separate fingers on each hand. Body fully covered in simplified muscle-group panels "
    "filled greige #C9BFAC with thin dark espresso outline #2B1E12 on light beige skin #E7D7C5. "
    "Highlight in solid coral #EE7B64 ONLY {muscles}, as one clean connected zone with smooth edges. "
    "Do NOT highlight {exclude}. Nude beige sports bra and high-waist shorts, dark brown ponytail. "
    "Cream background #F2F1ED, pale beige wall, taupe floor #CCBFAE with a soft oval shadow. No text, "
    "no labels, no arrows. Muted warm palette, portrait 3:4, minimal."
)

EXERCISES = [
    {
        "slug": "supported-front-knee-raise",
        "video": "inbox/vahva-fitness/videos/supported-front-knee-raise.mp4",
        "pose": "standing on one leg performing a knee raise with one hand on the wall, side view",
        "muscles": "the hip flexors — the iliopsoas and rectus femoris — on the front of the hip crease and the whole front of the upper thigh of the raised leg",
        "exclude": "the buttock, the back of the thigh, the hamstrings, the calf, the neck, or the face",
    },
    {
        "slug": "supported-side-leg-raise",
        "video": "inbox/vahva-fitness/videos/supported-side-leg-raise.mp4",
        "pose": "standing with one hand on the wall and raising one leg straight out to the side, front view",
        "muscles": "the lateral glutes — gluteus medius — on the outer side of the hip of the raised leg only, from the waist down the top of the outer thigh",
        "exclude": "the support leg, the support thigh, the front of the thighs, the hamstrings, the calf, the neck, or the face",
    },
    {
        "slug": "supported-bent-over-leg-raise",
        "video": "inbox/vahva-fitness/videos/supported-bent-over-leg-raise.mp4",
        "pose": "bent over at the hips with one hand on the wall and raising one leg out to the side, rear three-quarter view",
        "muscles": "the glutes — gluteus maximus and lateral glutes — the buttock and outer hip of the raised leg",
        "exclude": "the front of the thigh, the hamstrings, the calf, the inner thigh, the neck, or the face",
    },
    {
        "slug": "supported-donkey-kick",
        "video": "inbox/vahva-fitness/videos/supported-donkey-kick.mp4",
        "pose": "on hands and knees kicking one leg back and up, side view",
        "muscles": "the glutes and hamstrings — the buttock and the back of the raised thigh only, ending above the knee",
        "exclude": "the calf, the lower leg, the ankle, the front of the thigh, the quadriceps, the neck, or the face",
    },
    {
        "slug": "beginner-jackknife",
        "video": "inbox/vahva-fitness/videos/beginner-jackknife.mp4",
        "pose": "lying on the back and curling the legs and torso up into a jackknife, side view",
        "muscles": "the abdominals — rectus abdominis — AND the hip flexors — the front of the hips and the top of the front thighs",
        "exclude": "the chest, the shoulders, the neck, the back of the thighs, or the face",
    },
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
    f = f"/tmp/clean-{ex['slug']}.jpg"
    subprocess.run(["ffmpeg", "-y", "-ss", str(float(d) * 0.06), "-i", ex["video"], "-frames:v", "1", "-q:v", "2", f], check=True, capture_output=True)
    return up(SB_URL, SB_KEY, f, f"vahva/frames/{ex['slug']}-clean.jpg")


def do(ex):
    fu = frame_url(ex)
    prompt = STYLE.format(pose=ex["pose"], muscles=ex["muscles"], exclude=ex["exclude"])
    url = gen([fu, NEU, FACE], prompt)
    out = f"{OUT_DIR}/{ex['slug']}-clean-v1.jpg"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    urllib.request.urlretrieve(url, out)
    up(SB_URL, SB_KEY, out, f"vahva/exercise/{ex['slug']}-clean-v1.jpg")
    return out


def main():
    res = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(do, e): e for e in EXERCISES}
        for f in as_completed(futs):
            e = futs[f]
            res[e["slug"]] = f.result()
            print("✓", e["slug"], flush=True)
    json.dump(res, open(f"{ROOT}/content/first5_clean.json", "w"), ensure_ascii=False, indent=2)
    print("ГОТОВО", flush=True)


if __name__ == "__main__":
    main()
