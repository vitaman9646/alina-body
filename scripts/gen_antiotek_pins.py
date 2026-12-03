#!/usr/bin/env python3
"""Пины Pinterest для курса «Свежее лицо»: 2:3 из иллюстраций + CSV (1 пин/день).

Читает иллюстрации из Supabase alina-media/svezhee-litso/*.jpg, делает пин 1000×1500
с заголовком-плашкой, льёт в alina-media/pinterest/, пишет content/pinterest-svezhee-litso.csv.
Доска — отдельная («Свежее лицо»), Link → лендинг + utm_content.
"""
import os, json, csv, io, urllib.request
from datetime import date, timedelta
from PIL import Image, ImageDraw, ImageFont

ROOT = "/home/hermes/alina-body"
PUB = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/svezhee-litso"
PIN_BASE = "https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/pinterest"
LANDING = "https://alina-body.fitness/course/svezhee-litso"
BOARD = "Свежее лицо"
OUT_CSV = f"{ROOT}/content/pinterest-svezhee-litso.csv"

FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

env = {}
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if line and "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
SB_URL = env["SUPABASE_URL"].rstrip("/")
SKEY = env["SUPABASE_SERVICE_ROLE_KEY"]

# (image-slug, pin title, pin description)
PINS = [
    ("cover", "Свежее лицо: протокол против утренних отёков",
     "5 ежедневных привычек, чтобы просыпаться с лёгким лицом. Вода, питание, сон и уход — пошагово."),
    ("face-otek", "Почему лицо отекает",
     "Утренняя припухлость — это почти всегда привычки. Разбор причин и что на них реально влияет."),
    ("stakan-vody", "Пить меньше — не выход",
     "Почему при склонности к отёкам ограничивать воду не стоит, и с чего начать утро."),
    ("cvet-mochi", "Ориентир — цвет мочи",
     "Единой нормы «2 литра» нет. Самый честный индикатор водного баланса — цвет."),
    ("skrytaya-sol", "Скрытая соль в еде",
     "Главный виновник утренних отёков — не солонка, а соль в готовых продуктах."),
    ("kaliy-zelen", "Калий против отёков",
     "Продукты, которые помогают выровнять баланс жидкости: зелень, авокадо, курага."),
    ("podushka-sheya", "Подушка и отёки",
     "Половина утренней припухлости закладывается во сне. Как подушка влияет на лицо."),
    ("poza-sna", "Поза во сне",
     "Спать лицом вниз — самый верный способ проснуться с отёками. Правильные позы."),
    ("kosmetika-aktivy", "Активы против припухлости",
     "Кофеин, эсцин, ниацинамид, центелла — что искать в утренних средствах."),
    ("massazh-litsa", "Как наносить уход",
     "Метод «штампования» и направление к ключицам: техника, которая реально работает."),
    ("vecherny-uzhin", "Ужин без отёков",
     "Что убрать из вечернего приёма, чтобы утро было лёгким."),
    ("zeleny-chay", "Компрессы от припухлости",
     "Скорая помощь на 5 минут: компресс с зелёным чаем и сыворотка из холодильника."),
]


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


def make_pin(img_bytes, title):
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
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
    lines = wrap(d, title.upper(), tf, W - 120)
    bh = len(lines) * 60 + 70
    d.rectangle([0, H - bh, W, H], fill=(253, 247, 241))
    d.rectangle([0, H - bh, W, H - bh + 8], fill=(200, 140, 156))
    y = H - bh + 28
    for ln in lines:
        d.text((W // 2, y), ln, font=tf, fill=(56, 44, 50), anchor="mm")
        y += 60
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88, optimize=True, progressive=True)
    return buf.getvalue()


def download(slug):
    req = urllib.request.Request(f"{PUB}/{slug}.jpg", headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=60).read()


def upload(slug, data):
    req = urllib.request.Request(f"{SB_URL}/storage/v1/object/alina-media/pinterest/svezhee-litso-{slug}.jpg",
        data=data, method="POST",
        headers={"Authorization": "Bearer " + SKEY, "apikey": SKEY,
                 "Content-Type": "image/jpeg", "x-upsert": "true"})
    urllib.request.urlopen(req, timeout=120)
    return f"{PIN_BASE}/svezhee-litso-{slug}.jpg"


def main():
    start = date.today() + timedelta(days=1)
    rows = []
    for i, (slug, title, desc) in enumerate(PINS):
        print(f"[{i+1}/{len(PINS)}] {slug}…", flush=True)
        data = make_pin(download(slug), title)
        url = upload(slug, data)
        rows.append({
            "Title": title,
            "Media URL": url,
            "Pinterest board": BOARD,
            "Thumbnail": "",
            "Description": desc + f" Полный протокол — в курсе «Свежее лицо».",
            "Link": f"{LANDING}?utm_content={slug}",
            "Publish date": (start + timedelta(days=i)).isoformat(),
            "Keywords": f"антиотёк, утренняя припухлость, уход за лицом, отёки, {title.lower()}",
        })

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "Title", "Media URL", "Pinterest board", "Thumbnail",
            "Description", "Link", "Publish date", "Keywords"])
        w.writeheader()
        w.writerows(rows)
    print(f"\nпинов: {len(rows)} → {OUT_CSV}")
    print(f"доска: {BOARD} | расписание: {start.isoformat()} .. {rows[-1]['Publish date']} (1/день)")


if __name__ == "__main__":
    main()
