#!/usr/bin/env python3
"""Первые 5 упражнений × 2 картинки (старт + пик с аннотациями).

A1 (подъём колена) — переиспользуем готовые. A2–A5 — генерируем канон (пик),
редактируем в старт, аннотируем пик. Параллельная генерация.
Запуск: .venv-tts/bin/python scripts/gen_first5_pairs.py
"""
import json, os, time, threading, urllib.request, subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image, ImageDraw, ImageFont
import math

ROOT = "/home/hermes/alina-body"
API = "https://api.kie.ai"
SB = "https://tmzoyfhcajnukqotqspp.supabase.co"
CHAR = f"{SB}/storage/v1/object/public/alina-media/char"
REF = f"{CHAR}/muscle-map-ref.jpg"
FACE = f"{CHAR}/face-young-1.jpg"

FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
CORAL = (238, 123, 100)
PALE = (231, 190, 172)
INK = (43, 30, 18)
CREAM = (242, 241, 237)
TAUPE = (214, 203, 190)

STYLE = (
    "flat vector editorial fitness anatomy illustration, muscle map style. A young athletic woman "
    "{pose}, full body. CLEAN smooth closed body contour (one continuous outline, no double lines, "
    "no holes). FIVE separate fingers on each hand. Body fully covered in simplified muscle-group "
    "panels filled greige #C9BFAC with thin dark espresso outline #2B1E12 on light beige skin "
    "#E7D7C5. Highlight in solid coral #EE7B64 ONLY {muscles}, as one clean connected zone with "
    "smooth edges. Do NOT highlight {exclude}. Nude beige sports bra and high-waist shorts, dark "
    "brown ponytail. Cream background #F2F1ED, pale beige wall, taupe floor #CCBFAE with a soft "
    "oval shadow. No text, no labels. Muted warm palette, portrait 3:4, minimal."
)

EXERCISES = [
    {
        "slug": "supported-front-knee-raise", "title": "Подъём колена стоя",
        "video": "inbox/vahva-fitness/videos/supported-front-knee-raise.mp4",
        "pose": "standing on one leg performing a knee raise with one hand on the wall, side view",
        "muscles": "the hip flexors — the iliopsoas and rectus femoris — on the front of the hip crease and the whole front of the upper thigh of the raised leg",
        "exclude": "the buttock, the back of the thigh, the hamstrings, the calf, the neck, or the face",
        "start_prompt": "lower the raised leg down to the floor so both feet are flat and together (the starting position). Keep everything else identical.",
        "cues": ["Держи корпус в тонусе и стабильно", "Поднимай колено без рывков", "Не прогибайся в пояснице, не отклоняй корпус назад", "Опускай подконтрольно"],
        "labels": [("Сгибатели бедра", "coral"), ("Кор — стабилизация", "pale")],
        "arrow": "up",
        "reuse_peak": "alina-media/vahva/exercise/supported-front-knee-raise-map-v3.jpg",
        "reuse_start": "alina-media/vahva/exercise/supported-front-knee-raise-start-v1.jpg",
    },
    {
        "slug": "supported-side-leg-raise", "title": "Отведение ноги в сторону",
        "video": "inbox/vahva-fitness/videos/supported-side-leg-raise.mp4",
        "pose": "standing with one hand on the wall and raising one leg straight out to the side, front view",
        "muscles": "the lateral glutes — gluteus medius and minimus — on the outer side of the hip of the raised leg",
        "exclude": "the front of the thigh, the hamstrings, the calf, the inner thigh, the neck, or the face",
        "start_prompt": "lower the raised leg down so both feet are flat and together (the starting position). Keep everything else identical.",
        "cues": ["Держи корпус ровно, не наклоняйся в сторону", "Не разворачивай ногу — веди строго в сторону", "Без махов и рывков"],
        "labels": [("Средняя ягодичная", "coral"), ("Кор — стабилизация", "pale")],
        "arrow": "side",
    },
    {
        "slug": "supported-bent-over-leg-raise", "title": "Отведение ноги в наклоне",
        "video": "inbox/vahva-fitness/videos/supported-bent-over-leg-raise.mp4",
        "pose": "bent over at the hips with one hand on the wall and raising one leg out to the side, rear three-quarter view",
        "muscles": "the glutes — gluteus maximus and lateral glutes — the buttock and outer hip of the raised leg",
        "exclude": "the front of the thigh, the hamstrings, the calf, the inner thigh, the neck, or the face",
        "start_prompt": "lower the raised leg down so both feet are flat and together (the starting position). Keep everything else identical.",
        "cues": ["Не разворачивай корпус и ногу", "Без махов и рывков", "Нога идёт строго в сторону"],
        "labels": [("Ягодичные", "coral"), ("Средняя ягодичная", "coral")],
        "arrow": "side",
    },
    {
        "slug": "supported-donkey-kick", "title": "Ослиный пинок",
        "video": "inbox/vahva-fitness/videos/supported-donkey-kick.mp4",
        "pose": "on hands and knees kicking one leg back and up, side view",
        "muscles": "the glutes and hamstrings — the buttock and the back of the raised thigh",
        "exclude": "the front of the thigh, the quadriceps, the calf, the neck, or the face",
        "start_prompt": "bring the raised leg back down so the knee is bent under the hip (the starting position). Keep everything else identical.",
        "cues": ["Не прогибай поясницу", "Без махов и рывков", "Ногу можно слегка развернуть наружу"],
        "labels": [("Ягодичные + бицепс бедра", "coral")],
        "arrow": "back",
    },
    {
        "slug": "beginner-jackknife", "title": "Джекнайф (складка)",
        "video": "inbox/vahva-fitness/videos/beginner-jackknife.mp4",
        "pose": "lying on the back and curling the legs and torso up into a jackknife, side view",
        "muscles": "the abdominals — rectus abdominis — and the hip flexors, on the front of the torso and the front of the hips",
        "exclude": "the chest, the shoulders, the neck, the back of the thigh, or the face",
        "start_prompt": "lower the legs and torso back down so the body lies flat on the floor with the legs extended (the starting position). Keep everything else identical.",
        "cues": ["Не прогибай поясницу", "Без импульса и рывков", "Двигайся подконтрольно"],
        "labels": [("Пресс", "coral"), ("Сгибатели бедра", "coral")],
        "arrow": "up",
    },
]

OUT_DIR = f"{ROOT}/alina-media/vahva/exercise"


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


K = key()
SB_URL, SB_KEY = sb()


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
            u = (dd["response"].get("resultUrls") or [None])[0]
            return u
        if dd.get("state") == "fail":
            raise RuntimeError("gen failed")
    raise RuntimeError("timeout")


def frame_url(ex):
    d = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ex["video"]], text=True).strip()
    f = f"/tmp/frame-{ex['slug']}.jpg"
    subprocess.run(["ffmpeg", "-y", "-ss", str(float(d) * 0.06), "-i", ex["video"], "-frames:v", "1", "-q:v", "2", f], check=True, capture_output=True)
    return up(SB_URL, SB_KEY, f, f"vahva/frames/{ex['slug']}-v1.jpg")


def do_peak(ex):
    if ex.get("reuse_peak"):
        return ex["reuse_peak"], True
    fu = frame_url(ex)
    prompt = STYLE.format(pose=ex["pose"], muscles=ex["muscles"], exclude=ex["exclude"])
    url = gen([fu, REF, FACE], prompt)
    out = f"{OUT_DIR}/{ex['slug']}-map-v1.jpg"
    urllib.request.urlretrieve(url, out)
    up(SB_URL, SB_KEY, out, f"vahva/exercise/{ex['slug']}-map-v1.jpg")
    return out, False


def do_start(ex, peak_path):
    if ex.get("reuse_start"):
        return ex["reuse_start"]
    peak_url = up(SB_URL, SB_KEY, peak_path, f"vahva/exercise/{os.path.basename(peak_path)}")
    prompt = ("Edit this exact image: " + ex["start_prompt"] + " Same flat vector muscle-map style, same woman, same colors, same background, same camera angle.")
    url = gen([peak_url], prompt)
    out = f"{OUT_DIR}/{ex['slug']}-start-v1.jpg"
    urllib.request.urlretrieve(url, out)
    up(SB_URL, SB_KEY, out, f"vahva/exercise/{ex['slug']}-start-v1.jpg")
    return out


def draw_curved_arrow(d, p0, p1, ctrl, color, width=9):
    pts = []
    for i in range(41):
        t = i / 40
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * ctrl[0] + t ** 2 * p1[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * ctrl[1] + t ** 2 * p1[1]
        pts.append((x, y))
    d.line(pts, fill=color, width=width, joint="curve")
    (ax, ay), (bx, by) = pts[-2], pts[-1]
    ang = math.atan2(by - ay, bx - ax)
    L = 30
    a1, a2 = ang + math.radians(150), ang - math.radians(150)
    d.polygon([(bx, by), (bx + L * math.cos(a1), by + L * math.sin(a1)), (bx + L * math.cos(a2), by + L * math.sin(a2))], fill=color)


def annotate(ex, peak_path):
    img = Image.open(peak_path).convert("RGB")
    W, H = img.size
    BAND = 240
    canvas = Image.new("RGB", (W, H + BAND), CREAM)
    canvas.paste(img, (0, 0))
    d = ImageDraw.Draw(canvas)
    d.line([0, H, W, H], fill=TAUPE, width=2)
    a = ex["arrow"]
    if a == "up":
        draw_curved_arrow(d, (int(W * 0.78), int(H * 0.55)), (int(W * 0.80), int(H * 0.24)), (int(W * 0.86), int(H * 0.40)), CORAL)
    elif a == "side":
        draw_curved_arrow(d, (int(W * 0.72), int(H * 0.60)), (int(W * 0.92), int(H * 0.50)), (int(W * 0.82), int(H * 0.62)), CORAL)
    elif a == "back":
        draw_curved_arrow(d, (int(W * 0.55), int(H * 0.66)), (int(W * 0.55), int(H * 0.40)), (int(W * 0.62), int(H * 0.54)), CORAL)
    title_f = ImageFont.truetype(FONT_B, 30)
    cue_f = ImageFont.truetype(FONT_R, 25)
    muscle_f = ImageFont.truetype(FONT_B, 23)
    d.text((48, H + 30), ex["title"], font=title_f, fill=INK)
    y = H + 78
    for c in ex["cues"]:
        d.ellipse([44, y + 6, 56, y + 18], fill=CORAL)
        d.text((74, y), c, font=cue_f, fill=INK)
        y += 38
    mx = 48
    d.line([mx, y + 2, W - 48, y + 2], fill=TAUPE, width=1)
    y += 14
    for name, col in ex["labels"]:
        c = CORAL if col == "coral" else PALE
        d.ellipse([mx, y + 4, mx + 14, y + 18], fill=c)
        d.text((mx + 24, y), name, font=muscle_f, fill=INK)
        mx += 24 + d.textlength(name, font=muscle_f) + 30
    out = f"{OUT_DIR}/{ex['slug']}-annotated-v1.jpg"
    canvas.save(out, "JPEG", quality=90, optimize=True)
    return out


def main():
    print("баланс до:", flush=True)
    lock = threading.Lock()
    # 1) пики (A1 reuse, A2-A5 generate) параллельно
    peaks = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(do_peak, e): e for e in EXERCISES}
        for f in as_completed(futs):
            e = futs[f]
            peaks[e["slug"]] = f.result()
            print("пик:", e["slug"], flush=True)
    # 2) старты параллельно
    starts = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(do_start, e, peaks[e["slug"]][0]): e for e in EXERCISES}
        for f in as_completed(futs):
            e = futs[f]
            starts[e["slug"]] = f.result()
            print("старт:", e["slug"], flush=True)
    # 3) аннотации пиков
    annot = {}
    for e in EXERCISES:
        annot[e["slug"]] = annotate(e, peaks[e["slug"]][0])
        print("аннотация:", e["slug"], flush=True)
    res = {"peaks": peaks, "starts": starts, "annot": annot}
    json.dump(res, open(f"{ROOT}/content/first5_pairs.json", "w"), ensure_ascii=False, indent=2)
    print("ГОТОВО", json.dumps(res, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
