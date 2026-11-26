#!/usr/bin/env python3
"""Батч фото упражнений курса: 2 фото на упражнение (старт + мёртвая точка).

ИСПРАВЛЕНО (после фидбека владельца 2026-11-26):
- Кадры берутся из НАЧАЛА видео (демо — первые ~8%, дальше тренер говорит в другом ракурсе):
  старт ~3%, мёртвая точка ~8% (было 12%/48% — попадали в разговорную часть).
- Мёртвая точка генерится ИЗ фото старта (image_input = [кадр мёртвой точки, фото старта, лицо]):
  фон/одежда/человек те же, меняется только поза (чинит «меняется локация» и «старт=мёртвая точка»).
- Параллельно: сначала все «старт», потом все «мёртвая точка» (зависит от своего старта).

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

FRAC_START = 0.03
FRAC_DEAD = 0.06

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
    for label, frac in [("start", FRAC_START), ("dead", FRAC_DEAD)]:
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


def base_prompt(ex, pos_desc):
    return (
        f"Photorealistic full-body photo of a young athletic woman (Alina, fitness trainer, early 20s, "
        f"sleek dark hair in a ponytail) performing a {ex['en'].strip()}. Show the {pos_desc}. She wears "
        f"a coral-pink sports bra and sage green leggings with white sneakers. Home workout setting, "
        f"light neutral background, warm natural light, even natural skin tone with no redness or flush "
        f"on the nose and face. Keep the EXACT same exercise and pose as the reference frame — do not "
        f"change the movement or body position. Replace the person with Alina's face and figure. Sharp "
        f"focus, professional fitness photography."
    )


def run_phase(key, jobs):
    """jobs: list of {key, inp}. Параллельная отправка + опрос. Возвращает {key: url|None}."""
    submitted = []
    for j in jobs:
        tid = submit(key, j["inp"])
        if tid:
            submitted.append((j, tid))
            print(f"  + {j['key']}")
        time.sleep(3)
    urls = {}
    pending = submitted[:]
    t0 = time.time()
    while pending and time.time() - t0 < 900:
        time.sleep(8)
        still = []
        for j, tid in pending:
            st, result = poll(key, tid)
            if st == "success":
                urls[j["key"]] = result[0]
                print(f"  ✓ {j['key']}")
            elif st == "fail":
                urls[j["key"]] = None
                print(f"  ✗ {j['key']} (fail)")
            else:
                still.append((j, tid))
        pending = still
    for j, tid in pending:
        urls.setdefault(j["key"], None)
        print(f"  ⏰ {j['key']} (timeout)")
    return urls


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

    pending = [e for e in batch if not state.get(e["slug"], {}).get("done")]
    print(f"к генерации: {len(pending)} (готово: {len(batch) - len(pending)})")
    if not pending:
        return

    # 1. кадры + загрузка кадров
    frames = {}  # slug -> {start: frame_url, dead: frame_url}
    for ex in pending:
        fr = extract_frames(ex["slug"])
        if not fr:
            continue
        frames[ex["slug"]] = {
            label: upload(sb_url, sb_key, fp, f"vahva/frames/{ex['slug']}-{label}.jpg")
            for label, fp in fr.items()
        }
    print(f"кадры готовы: {len(frames)}")

    # 2. фаза «старт» (параллельно)
    start_jobs = []
    for ex in pending:
        if ex["slug"] not in frames:
            continue
        body = f"{CHAR_BASE}/body-{ex['angle']}.jpg"
        inp = {"prompt": base_prompt(ex, "starting position (standing ready, before the movement begins)"),
               "image_input": [frames[ex["slug"]]["start"], face, body],
               "aspect_ratio": "3:4", "resolution": "2K", "output_format": "jpg"}
        start_jobs.append({"key": f"{ex['slug']}-start", "inp": inp, "ex": ex})
    print(f"фаза «старт»: {len(start_jobs)} фото")
    start_urls = run_phase(key, start_jobs)

    # 3. скачать старт, залить как фото (для референса мёртвой точки)
    start_photo_url = {}
    for ex in pending:
        url = start_urls.get(f"{ex['slug']}-start")
        if not url:
            continue
        local = os.path.join(OUT_DIR, f"{ex['slug']}-start.jpg")
        urllib.request.urlretrieve(url, local)
        start_photo_url[ex["slug"]] = upload(sb_url, sb_key, local, f"vahva/exercise/{ex['slug']}-start.jpg")

    # 4. фаза «мёртвая точка» (параллельно, склейка с фото старта)
    dead_jobs = []
    for ex in pending:
        if ex["slug"] not in frames or ex["slug"] not in start_photo_url:
            continue
        inp = {"prompt": (
                   f"Same young athletic woman (Alina) in the SAME outfit and the SAME home workout "
                   f"location and background as the second reference image (the start photo). Change ONLY "
                   f"her body position to the dead point of the movement shown in the first reference "
                   f"frame: {ex['en'].strip()} at the bottom/deepest point of maximum tension. Even natural "
                   f"skin tone, no redness on nose and face, sharp focus."
               ),
               "image_input": [frames[ex["slug"]]["dead"], start_photo_url[ex["slug"]], face],
               "aspect_ratio": "3:4", "resolution": "2K", "output_format": "jpg"}
        dead_jobs.append({"key": f"{ex['slug']}-dead", "inp": inp, "ex": ex})
    print(f"фаза «мёртвая точка»: {len(dead_jobs)} фото")
    dead_urls = run_phase(key, dead_jobs)

    # 5. скачать мёртвую точку + сохранить state
    for ex in pending:
        if ex["slug"] not in start_photo_url:
            continue
        dead_url = dead_urls.get(f"{ex['slug']}-dead")
        if not dead_url:
            continue
        local = os.path.join(OUT_DIR, f"{ex['slug']}-dead.jpg")
        urllib.request.urlretrieve(dead_url, local)
        pub = upload(sb_url, sb_key, local, f"vahva/exercise/{ex['slug']}-dead.jpg")
        state[ex["slug"]] = {
            "done": True, "ru": ex["ru"], "angle": ex["angle"], "target": ex["target"],
            "start": {"local": os.path.join(OUT_DIR, f"{ex['slug']}-start.jpg"),
                      "public": start_photo_url[ex["slug"]]},
            "dead": {"local": local, "public": pub},
        }
    json.dump(state, open(STATE_FILE, "w"), ensure_ascii=False, indent=2)

    print(f"\nготово: {sum(1 for e in batch if state.get(e['slug'],{}).get('done'))}/{len(batch)}")


if __name__ == "__main__":
    main()
