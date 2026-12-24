import os, json, csv, io, urllib.request
from datetime import date, timedelta
from PIL import Image, ImageDraw, ImageFont

ROOT = "/home/hermes/alina-body"
DATA = json.load(open(f"{ROOT}/content/detox-course.json"))
DUP = json.load(open(f"{ROOT}/content/detox/dup-map.json")) if os.path.exists(f"{ROOT}/content/detox/dup-map.json") else {}
OUT_DIR = f"{ROOT}/public/pins3"
OUT_CSV = f"{ROOT}/content/pinterest-perezagruzka-14.csv"
SRC = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/detox"
HOST = "https://alina-body.fitness/pins3"
LANDING = "https://alina-body.fitness/course/perezagruzka-14"
BOARD = "Перезагрузка"
BOARD_KW = "перезагрузка, лёгкое питание, пп рецепты, здоровое питание, меню на 14 дней, детокс питание"

FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

MEAL = {"завтрак": "Завтрак", "обед": "Обед", "ужин": "Ужин", "перекус": "Перекус"}

os.makedirs(OUT_DIR, exist_ok=True)


def wrap(d, text, f, max_w):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_pin(src_bytes, title):
    img = Image.open(io.BytesIO(src_bytes)).convert("RGB")
    W, H = 1000, 1500
    tw, th = img.size
    target = W / H
    cur = tw / th
    if cur > target:
        nw = int(th * target)
        x0 = (tw - nw) // 2
        img = img.crop((x0, 0, x0 + nw, th))
    else:
        nh = int(tw / target)
        y0 = (th - nh) // 2
        img = img.crop((0, y0, tw, y0 + nh))
    img = img.resize((W, H), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(img)
    tf = ImageFont.truetype(FONT_B, 48)
    lines = wrap(d, title.upper(), tf, W - 110)
    bh = len(lines) * 62 + 72
    d.rectangle([0, H - bh, W, H], fill=(253, 247, 241))
    d.rectangle([0, H - bh, W, H - bh + 8], fill=(214, 122, 140))
    y = H - bh + 28
    for ln in lines:
        d.text((W // 2, y), ln, font=tf, fill=(56, 44, 50), anchor="mm")
        y += 62
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88, optimize=True, progressive=True)
    return buf.getvalue()


def main():
    # собрать уникальные блюда (46): slug фото + title + meal
    seen = set()
    dishes = []
    for m in DATA["modules"]:
        for les in m["lessons"]:
            if les.get("type") != "recipe":
                continue
            photo_slug = DUP.get(les["slug"], les["slug"])
            if photo_slug in seen:
                continue
            seen.add(photo_slug)
            dishes.append((photo_slug, les["title"], les.get("meal", "перекус")))
    # главные блюда вперёд, перекусы в конец
    order = {"завтрак": 0, "обед": 0, "ужин": 0, "перекус": 1}
    dishes.sort(key=lambda x: (order.get(x[2], 9), x[0]))
    print(f"уникальных блюд: {len(dishes)}")

    # 4 пина/день в пределах 14 дней
    start = date.today() + timedelta(days=1)
    rows = []
    for i, (slug, title, meal) in enumerate(dishes):
        url = f"{SRC}/{slug}.jpg"
        try:
            raw = urllib.request.urlopen(url, timeout=60).read()
        except Exception as e:
            print(f"  !! {slug}: нет фото ({e})")
            continue
        pin = make_pin(raw, title)
        out = f"{OUT_DIR}/detox-{slug}.jpg"
        open(out, "wb").write(pin)
        desc = f"{title}. {MEAL.get(meal, '')} из 14-дневного меню. Полный рецепт с граммовками и КБЖУ — в курсе «Перезагрузка»."
        day = i // 4
        rows.append({
            "Title": title,
            "Media URL": f"{HOST}/detox-{slug}.jpg",
            "Pinterest board": BOARD,
            "Thumbnail": "",
            "Description": desc,
            "Link": f"{LANDING}?utm_content={slug}",
            "Publish date": (start + timedelta(days=day)).isoformat(),
            "Keywords": f"{title.lower()}, {BOARD_KW}",
        })
        print(f"  [{len(rows)}/{len(dishes)}] {slug}")

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "Title", "Media URL", "Pinterest board", "Thumbnail",
            "Description", "Link", "Publish date", "Keywords"])
        w.writeheader()
        w.writerows(rows)
    last = rows[-1]["Publish date"] if rows else ""
    print(f"\nпинов: {len(rows)} → {OUT_CSV}")
    print(f"расписание: {start.isoformat()} .. {last} (~4/день)")
    print(f"картинки: {OUT_DIR}/detox-*.jpg → HOST {HOST}/detox-*.jpg")


if __name__ == "__main__":
    main()
