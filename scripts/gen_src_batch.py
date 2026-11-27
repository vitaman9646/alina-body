#!/usr/bin/env python3
"""Батч-генерация ЧИСТЫХ muscle-map (1 картинка на упражнение) для исходников видео.
nano-banana-2, кадр видео ~6% как поза + muscle-map-neutral (стиль) + face-young-1.
Параллельная отправка волнами + ретрай на фото-фолбэк (greige < 12%).
Resumable: пропускает уже сгенерированные.
Запуск: .venv-tts/bin/python scripts/gen_src_batch.py [--limit N] [--resume]
"""
import json, os, re, time, subprocess, urllib.request, argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = "/home/hermes/alina-body"
API = "https://api.kie.ai"
SB = "https://tmzoyfhcajnukqotqspp.supabase.co"
CHAR = f"{SB}/storage/v1/object/public/alina-media/char"
FACE = f"{CHAR}/face-young-1.jpg"
NEU = f"{CHAR}/muscle-map-neutral.jpg"
OUT_DIR = f"{ROOT}/alina-media/vahva/src"
STATE = f"{ROOT}/content/src_gen_state.json"
SHOTS = f"{ROOT}/content/shots.json"

STYLE = (
    "flat vector editorial fitness anatomy illustration, muscle map style. A young athletic woman "
    "{pose}, full body. CLEAN smooth closed body contour (one continuous outline, no double lines, no "
    "holes). FIVE separate fingers on each hand. Body fully covered in simplified muscle-group panels "
    "ALL filled greige #C9BFAC with thin dark espresso outline #2B1E12 on light beige skin #E7D7C5. "
    "NO coral or red highlight anywhere — every single muscle panel is greige. Nude beige sports bra "
    "and high-waist shorts, dark brown ponytail. Cream background #F2F1ED, pale beige wall, taupe "
    "floor #CCBFAE with a soft oval shadow. No text, no labels, no arrows. Muted warm palette, "
    "portrait 3:4, minimal."
)
GREIGE = (190, 180, 160)
GREIGE_MIN_PCT = 12.0  # ниже = фото-фолбэк, ретрай
MAX_RETRY = 2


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


def frame_url(shot):
    d = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", shot["video"]], text=True).strip()
    f = f"/tmp/src-{shot['slug']}.jpg"
    subprocess.run(["ffmpeg", "-y", "-ss", str(float(d) * 0.06), "-i", shot["video"],
        "-frames:v", "1", "-q:v", "2", f], check=True, capture_output=True)
    return up(SB_URL, SB_KEY, f, f"vahva/frames/{shot['slug']}-src.jpg")


def submit(prompt, images):
    inp = {"prompt": prompt, "image_input": images, "aspect_ratio": "3:4", "resolution": "1K", "output_format": "jpg"}
    r = urllib.request.Request(API + "/api/v1/jobs/createTask", data=json.dumps({"model": "nano-banana-2", "input": inp}).encode(),
        headers={"Authorization": "Bearer " + K, "Content-Type": "application/json"})
    rr = json.loads(urllib.request.urlopen(r, timeout=60).read())
    tid = (rr.get("data") or {}).get("taskId")
    if not tid:
        raise RuntimeError("createTask: " + json.dumps(rr)[:200])
    return tid


def poll(tid):
    for _ in range(90):
        time.sleep(6)
        dd = json.loads(urllib.request.urlopen(urllib.request.Request(API + f"/api/v1/jobs/recordInfo?taskId={tid}",
            headers={"Authorization": "Bearer " + K}), timeout=60).read()).get("data", {})
        if dd.get("state") == "success":
            return (dd["response"].get("resultUrls") or [None])[0]
        if dd.get("state") == "fail":
            raise RuntimeError("fail")
    raise RuntimeError("timeout")


def greige_pct(path):
    import numpy as np
    from PIL import Image
    a = np.array(Image.open(path).convert("RGB")).astype(int)
    d = np.abs(a - np.array(GREIGE)).sum(axis=2)
    return (d <= 45).mean() * 100


def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return {"done": {}, "fail": []}


def save_state(st):
    json.dump(st, open(STATE, "w"), ensure_ascii=False, indent=1)


def gen_one(shot, st):
    slug = shot["slug"]
    out = f"{OUT_DIR}/{slug}.jpg"
    if slug in st["done"] and os.path.exists(out):
        return slug, "skip", 0
    fu = frame_url(shot)
    pose = shot["slug"].replace("-", " ")
    prompt = STYLE.format(pose=pose)
    for attempt in range(1 + MAX_RETRY):
        try:
            tid = submit(prompt, [fu, NEU, FACE])
            url = poll(tid)
            urllib.request.urlretrieve(url, out)
            gp = greige_pct(out)
            if gp < GREIGE_MIN_PCT:
                print(f"  ⚠️ {slug}: greige {gp:.1f}% (фото?) — ретрай {attempt+1}", flush=True)
                continue
            up(SB_URL, SB_KEY, out, f"vahva/src/{slug}.jpg")
            st["done"][slug] = {"greige": round(gp, 1), "attempts": attempt + 1}
            save_state(st)
            return slug, "ok", attempt + 1
        except Exception as e:
            print(f"  ❌ {slug}: {e}", flush=True)
            continue
    st["fail"].append(slug)
    save_state(st)
    return slug, "fail", MAX_RETRY + 1


def main():
    global K, SB_URL, SB_KEY
    K = key()
    SB_URL, SB_KEY = sb()
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--parallel", type=int, default=4)
    a = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    st = load_state()
    shots = json.load(open(SHOTS))
    todo = [s for s in shots if s["slug"] not in st["done"]]
    if a.limit:
        todo = todo[:a.limit]

    print(f"баланс до: {json.loads(urllib.request.urlopen(urllib.request.Request(API+'/api/v1/chat/credit', headers={'Authorization':'Bearer '+K}), timeout=20).read())['data']} кр", flush=True)
    print(f"генерю {len(todo)} шт (параллельно {a.parallel})…", flush=True)

    ok = fail = 0
    with ThreadPoolExecutor(max_workers=a.parallel) as ex:
        futs = {ex.submit(gen_one, s, st): s for s in todo}
        for f in as_completed(futs):
            slug, status, _ = f.result()
            if status == "ok": ok += 1
            elif status == "fail": fail += 1
            print(f"✓ {slug}: {status} (ok={ok}, fail={fail}, осталось={len(todo)-ok-fail})", flush=True)

    bal = json.loads(urllib.request.urlopen(urllib.request.Request(API+'/api/v1/chat/credit', headers={'Authorization':'Bearer '+K}), timeout=20).read())['data']
    print(f"ИТОГО: ok={ok} fail={fail} | баланс после: {bal} кр", flush=True)


if __name__ == "__main__":
    main()
