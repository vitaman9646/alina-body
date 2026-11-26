#!/usr/bin/env python3
"""Батч фото упражнений курса: 2 фото на упражнение (старт + мёртвая точка).

- Кадры: старт ~12% длительности, мёртвая точка ~48%.
- nano-banana-2 image-to-image, 2K (12 кр/фото), референсы face-young-1.jpg + body-<angle>.jpg.
- ПАРАЛЛЕЛЬНО: все createTask отправляются волнами (~3с), затем опрашиваются разом —
  сервер генерит конкурентно, общее время ≈ один медленный снимок, не N×.
- Идемпотентно: готовые скипаются (state content/exercise_photos_state.json).

Запуск: python3 scripts/gen_exercise_batch.py --start 0 --count 10
"""
import json, os, re, sys, time, argparse, subprocess, urllib.request

ROOT = "/home/hermes/alina-body"
VIDEO_DIR = f"{ROOT}/inbox/vahva-fitness/videos"
FRAME_DIR = f"{ROOT}/alina-media/vahva/frames"
OUT_DIR = f"{ROOT}/alina-media/vahva/exercise"
STATE_FILE = f"{ROOT}/content/exercise_photos_state.json"
API = "https://api.kie.ai"
CHAR_BASE = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/char"

ANGLE = {
    "supported-side-leg-raise": "side",
    "supported-bent-over-leg-raise": "side",
    "supported-donkey-kick": "back",
    "beginner-jackknife": "side",
    "wide-mobility-push-up": "side",
    "push-up-with-protraction": "side",
}


def load_key():
    for line in open(os.path.expanduser("~/credentials/kie.env")):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            return line.split("=", 1)[1].strip()
    raise SystemExit("нет kie.ai ключа")


def sb_creds():
    u = k = None
    for line in open(os.path.expanduser("~/credentials/threads.env")):
        line = line.strip()
        if line.startswith("SUPABASE_URL="):
            u = line.split("=", 1)[1].strip()
        if line.startswith("SUPABASE_SERVICE_ROLE_KEY="):
            k = line.split("=", 1)[1].strip()
    return u, k


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().strip()).strip("-")


def build_exercise_list():
    fit = json.load(open(f"{ROOT}/content/vahva-fitness.json"))
    ru = json.load(open(f"{ROOT}/content/vahva-ru.json"))
    vmap = json.load(open(f"{ROOT}/content/vahva-video-map.json"))
    vslugs = set(vmap.keys())

    def collect(o, out):
        if isinstance(o, dict):
            if "code" in o and "name" in o:
                out.append(o)
            for v in o.values():
                collect(v, out)
        elif isinstance(o, list):
            for v in o:
                collect(v, out)

    fe, re_ = [], []
    collect(fit, fe)
    collect(ru, re_)
    seen, rows = set(), []
    for f, r in zip(fe, re_):
        slug = slugify(f["name"])
        if slug not in vslugs or slug in seen:
            continue
        seen.add(slug)
        rows.append({"slug": slug, "en": f["name"], "ru": r["name"],
                     "target": r.get("target", ""), "angle": ANGLE.get(slug, "front")})
    return rows


def duration(path):
    try:
        out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                       "format=duration", "-of", "csv=p=0", path], text=True).strip()
        return float(out)
    except Exception:
        return None


def extract_frames(slug):
    video = os.path.join(VIDEO_DIR, slug + ".mp4")
    if not os.path.exists(video):
        return None
    d = duration(video)
    if not d:
        return None
    paths = {}
    for label, frac in [("start", 0.12), ("dead", 0.48)]:
        out = os.path.join(FRAME_DIR, f"{slug}-{label}.jpg")
        ss = d * frac
        subprocess.run(["ffmpeg", "-y", "-ss", str(ss), "-i", video, "-frames:v", "1",
                        "-q:v", "2", out], check=True, capture_output=True)
        paths[label] = out
    return paths


def upload(sb_url, sb_key, src, obj):
    data = open(src, "rb").read()
    req = urllib.request.Request(f"{sb_url}/storage/v1/object/alina-media/{obj}", data=data,
        method="POST", headers={"apikey": sb_key, "Authorization": "Bearer " + sb_key,
                                "Content-Type": "image/jpeg", "x-upsert": "true"})
    urllib.request.urlopen(req, timeout=120)
    return f"{sb_url}/storage/v1/object/public/alina-media/{obj}"


def credit(key):
    d = json.loads(urllib.request.urlopen(urllib.request.Request(
        API + "/api/v1/chat/credit", headers={"Authorization": "Bearer " + key}), timeout=30).read())
    return d.get("data")


def submit(key, inp):
    req = urllib.request.Request(API + "/api/v1/jobs/createTask",
        data=json.dumps({"model": "nano-banana-2", "input": inp}).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    r = json.loads(urllib.request.urlopen(req, timeout=60).read())
    return (r.get("data") or {}).get("taskId")


def poll(key, tid):
    d = json.loads(urllib.request.urlopen(urllib.request.Request(
        API + f"/api/v1/jobs/recordInfo?taskId={tid}",
        headers={"Authorization": "Bearer " + key}), timeout=60).read()).get("data", {})
    return d.get("state"), (d.get("response") or {}).get("resultUrls") or [None]


def prompt_for(ex, label):
    ex_en = ex["en"].strip()
    pos = ("starting position (top of the movement)" if label == "start"
           else "the bottom/deepest point of the movement (point of maximum tension, right before the return)")
    return (
        f"Photorealistic full-body photo of a young athletic woman (Alina, fitness trainer, early 20s, "
        f"sleek dark hair in a ponytail) performing a {ex_en}. Show the {pos}. She wears a coral-pink "
        f"sports bra and sage green leggings with white sneakers. Home workout setting, light neutral "
        f"background, warm natural light, even natural skin tone with no redness or flush on the nose and "
        f"face. Keep the EXACT same exercise and pose as the reference frame — do not change the movement "
        f"or body position. Replace the person with Alina's face and figure. Sharp focus, professional "
        f"fitness photography."
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--count", type=int, default=10)
    args = ap.parse_args()

    key = load_key()
    sb_url, sb_key = sb_creds()
    os.makedirs(FRAME_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    exercises = build_exercise_list()
    batch = exercises[args.start: args.start + args.count]
    state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    face = f"{CHAR_BASE}/face-young-1.jpg"

    # 1. подготовить кадры + задачи для НЕготовых
    tasks = []  # {slug, label, ex, frame_url, inp}
    for ex in batch:
        if state.get(ex["slug"], {}).get("done"):
            continue
        frames = extract_frames(ex["slug"])
        if not frames:
            continue
        for label, fp in frames.items():
            frame_url = upload(sb_url, sb_key, fp, f"vahva/frames/{ex['slug']}-{label}.jpg")
            body = f"{CHAR_BASE}/body-{ex['angle']}.jpg"
            inp = {"prompt": prompt_for(ex, label),
                   "image_input": [frame_url, face, body],
                   "aspect_ratio": "3:4", "resolution": "2K", "output_format": "jpg"}
            tasks.append({"slug": ex["slug"], "label": label, "ex": ex, "inp": inp})
    print(f"задач к генерации: {len(tasks)} (готово: {sum(1 for e in batch if state.get(e['slug'],{}).get('done'))})")

    if not tasks:
        print("нечего генерить")
        return

    # 2. отправить все createTask волнами
    submitted = []
    for t in tasks:
        tid = submit(key, t["inp"])
        if tid:
            submitted.append((t, tid))
            print(f"  + {t['slug']}-{t['label']}")
        time.sleep(3)
    print(f"отправлено: {len(submitted)}/{len(tasks)}")

    # 3. опрашивать все разом
    urls = {}
    pending = submitted[:]
    t0 = time.time()
    while pending and time.time() - t0 < 900:
        time.sleep(8)
        still = []
        for t, tid in pending:
            st, result = poll(key, tid)
            if st == "success":
                urls[(t["slug"], t["label"])] = result[0]
                print(f"  ✓ {t['slug']}-{t['label']}")
            elif st == "fail":
                urls[(t["slug"], t["label"])] = None
                print(f"  ✗ {t['slug']}-{t['label']} (fail)")
            else:
                still.append((t, tid))
        pending = still
    for t, tid in pending:
        urls.setdefault((t["slug"], t["label"]), None)
        print(f"  ⏰ {t['slug']}-{t['label']} (timeout)")

    # 4. скачать + залить + сохранить state
    by_slug = {}
    for t in tasks:
        by_slug.setdefault(t["slug"], {})[t["label"]] = urls.get((t["slug"], t["label"]))
    for slug, labels in by_slug.items():
        ex = next(t["ex"] for t in tasks if t["slug"] == slug)
        rec = {}
        ok = True
        for label, url in labels.items():
            if not url:
                ok = False
                continue
            local = os.path.join(OUT_DIR, f"{slug}-{label}.jpg")
            urllib.request.urlretrieve(url, local)
            pub = upload(sb_url, sb_key, local, f"vahva/exercise/{slug}-{label}.jpg")
            rec[label] = {"local": local, "public": pub}
        if ok and len(rec) == 2:
            state[slug] = {"done": True, "ru": ex["ru"], "angle": ex["angle"], **rec}
    json.dump(state, open(STATE_FILE, "w"), ensure_ascii=False, indent=2)

    print(f"\nготово упражнений: {sum(1 for e in batch if state.get(e['slug'],{}).get('done'))}")


if __name__ == "__main__":
    main()
