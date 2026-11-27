#!/usr/bin/env python3
"""Генерация ПАРЫ muscle-map для одного упражнения: пик (мёртвая точка) + старт (исходное).

Подход: 1 чистая каноническая карта пика из кадра видео (image-to-image), затем
РЕДАКТИРОВАНИЕ канона в старт (image_input=[пик] только, «нога опускается»).
Подсветку мышц НЕ кладём здесь — её добавит highlight_panels.py программно (0 кр).

Запуск: python3 scripts/gen_exercise_pair.py --slug supported-front-knee-raise \
        --video inbox/vahva-fitness/videos/supported-front-knee-raise.mp4 \
        --peak-frame /tmp/a1_f1pct.jpg --peak-pose "..." --start-pose "..."
"""
import argparse, json, os, time, urllib.request, subprocess

ROOT = "/home/hermes/alina-body"
API = "https://api.kie.ai"
SB = "https://tmzoyfhcajnukqotqspp.supabase.co"
CHAR = f"{SB}/storage/v1/object/public/alina-media/char"
FACE = f"{CHAR}/face-young-1.jpg"
NEU = f"{CHAR}/muscle-map-neutral.jpg"
OUT_DIR = f"{ROOT}/alina-media/vahva/exercise"

BASE_STYLE = (
    "flat vector editorial fitness anatomy illustration, muscle map style. A young athletic woman "
    "{pose}, full body. CLEAN smooth closed body contour (one continuous outline, no double lines, no "
    "holes). FIVE separate fingers on each hand. Body fully covered in simplified muscle-group panels "
    "ALL filled greige #C9BFAC with thin dark espresso outline #2B1E12 on light beige skin #E7D7C5. "
    "NO coral or red highlight anywhere — every single muscle panel is greige. Nude beige sports bra "
    "and high-waist shorts, dark brown ponytail. Cream background #F2F1ED, pale beige wall, taupe "
    "floor #CCBFAE with a soft oval shadow. No text, no labels, no arrows. Muted warm palette, "
    "portrait 3:4, minimal."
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
            raise RuntimeError("gen failed: " + json.dumps(dd)[:200])
    raise RuntimeError("timeout")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--peak-frame", required=True, help="локальный кадр пика (мёртвая точка)")
    ap.add_argument("--peak-pose", required=True)
    ap.add_argument("--start-pose", required=True)
    a = ap.parse_args()
    global K
    K = key()
    SB_URL, SB_KEY = sb()

    # 1) пик: кадр как поза + нейтралка стиля + лицо
    frame_url = up(SB_URL, SB_KEY, a.peak_frame, f"vahva/frames/{a.slug}-peak.jpg")
    peak_prompt = BASE_STYLE.format(pose=a.peak_pose)
    peak_url = gen([frame_url, NEU, FACE], peak_prompt)
    peak_out = f"{OUT_DIR}/{a.slug}-peak.jpg"
    urllib.request.urlretrieve(peak_url, peak_out)
    up(SB_URL, SB_KEY, peak_out, f"vahva/exercise/{a.slug}-peak.jpg")
    print(f"✓ peak → {peak_out}", flush=True)

    # 2) старт: редактирование канона (только пик в image_input)
    start_prompt = (
        f"{a.start_pose} ONE single full-body figure only, no split panel, no duplicate figure, no "
        f"before/after diptych. Everything else identical: same woman, same outfit, same colors, same "
        f"background, same muscle-map style, NO coral anywhere, all panels greige #C9BFAC."
    )
    start_url = gen([peak_url], start_prompt)
    start_out = f"{OUT_DIR}/{a.slug}-start.jpg"
    urllib.request.urlretrieve(start_url, start_out)
    up(SB_URL, SB_KEY, start_out, f"vahva/exercise/{a.slug}-start.jpg")
    print(f"✓ start → {start_out}", flush=True)

    print(json.dumps({"peak": peak_out, "start": start_out}))


if __name__ == "__main__":
    main()
