#!/usr/bin/env python3
"""Пины Pinterest для курса «Витаминный заряд»: 2:3 (1000×1500) + CSV.

8 пинов блюд (из alina-media/vitamin/<slug>.jpg) + 2 пина-тизера лид-магнита.
Хостинг — Vercel public/pins3/ (git-tracked), НЕ Supabase (Cloudflare bot-защита
не пускает Pinterest). CSV → content/pinterest-vitamin.csv.
"""
import os, io, json, csv, urllib.request
from datetime import date, timedelta
from PIL import Image, ImageDraw, ImageFont

ROOT = "/home/hermes/alina-body"
SB_URL = "https://tmzoyfhcajnukqotqspp.supabase.co"
OUT_DIR = f"{ROOT}/public/pins3"
OUT_CSV = f"{ROOT}/content/pinterest-vitamin.csv"
HOST = "https://alina-body.fitness/pins3"
LANDING = "https://alina-body.fitness/course/vitamin-boost"
BOARD = "Витаминный заряд"
BOARD_KW = "витамины, иммунитет, кожа, ягоды, рецепты, правильное питание, пп рецепты"

FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

os.makedirs(OUT_DIR, exist_ok=True)

# 8 блюд: slug -> (заголовок пина, описание)
DISHES = [
    ("oblepihovyy-muss", "Облепиховый мусс-сорбет", "Облепиха закрывает витамин C и омега-7"),
    ("smorodinovoe-parfe", "Смородиновое крем-парфе", "Смородина — лидер по витамину C среди ягод"),
    ("marmelad-shipovnik-mango", "Мармелад из шиповника и манго", "Домашний мармелад без сахара и желатина"),
    ("lnyanoy-puding", "Льняной пудинг с калиной", "Лён обволакивает желудок, калина даёт витамин C"),
    ("hlorofill", "Зелёный смузи", "Стакан свежей зелени, взбитой с водой и лимоном"),
    ("zelenyy-start", "Утренний зелёный старт", "Тёплая вода с зеленью и лаймом до завтрака"),
    ("ivan-chay", "Иван-чай с липой и чабрецом", "Тёплый травяной чай без кофеина"),
    ("zolotoy-start", "Утренний золотой старт", "Вода с яблочным уксусом и имбирём"),
]

# 2 пина-тизера лид-магнита: (fname, title, tagline, иллюстрация)
TEASERS = [
    ("lead-vitamin", "Витаминный заряд", "8 рецептов для кожи и иммунитета",
     f"{ROOT}/alina-media/illustrations/flat/облепиха-шиповник-калина.jpg"),
    ("lead-vitamin-v2", "Витамины из ягод", "Без аптечных баночек — просто ешь ягоды",
     f"{ROOT}/alina-media/illustrations/flat/десерт-смузи-ягоды.jpg"),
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


def make_pin(src, title):
    img = Image.open(src).convert("RGB")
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
    tf = ImageFont.truetype(FONT_B, 52)
    lines = wrap(d, title.upper(), tf, W - 120)
    bh = len(lines) * 64 + 72
    d.rectangle([0, H - bh, W, H], fill=(253, 247, 241))
    d.rectangle([0, H - bh, W, H - bh + 8], fill=(214, 122, 140))
    y = H - bh + 30
    for ln in lines:
        d.text((W // 2, y), ln, font=tf, fill=(56, 44, 50), anchor="mm")
        y += 64
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88, optimize=True, progressive=True)
    return buf.getvalue()


def main():
    start = date.today() + timedelta(days=1)
    rows = []

    # 8 пинов блюд
    for slug, title, desc in DISHES:
        url = f"{SB_URL}/storage/v1/object/public/alina-media/vitamin/{slug}.jpg"
        raw = urllib.request.urlopen(url, timeout=60).read()
        tmp = f"/tmp/{slug}.jpg"
        open(tmp, "wb").write(raw)
        data = make_pin(tmp, title)
        out = f"{OUT_DIR}/vitamin-{slug}.jpg"
        open(out, "wb").write(data)
        media = f"{HOST}/vitamin-{slug}.jpg"
        rows.append({
            "Title": title,
            "Media URL": media,
            "Pinterest board": BOARD,
            "Thumbnail": "",
            "Description": f"{desc}. Полный рецепт с граммовками и КБЖУ — в курсе «Витаминный заряд».",
            "Link": f"{LANDING}?utm_content={slug}",
            "Publish date": start.isoformat(),
            "Keywords": f"{title.lower()}, {BOARD_KW}",
        })
        start += timedelta(days=1)

    # 2 пина-тизера
    for fname, title, tagline, ill in TEASERS:
        data = make_pin(ill, title)
        out = f"{OUT_DIR}/{fname}.jpg"
        open(out, "wb").write(data)
        media = f"{HOST}/{fname}.jpg"
        rows.append({
            "Title": title,
            "Media URL": media,
            "Pinterest board": BOARD,
            "Thumbnail": "",
            "Description": f"{tagline}. Курс «Витаминный заряд» — 8 рецептов с граммовками и КБЖУ.",
            "Link": f"{LANDING}?utm_content={fname}",
            "Publish date": start.isoformat(),
            "Keywords": f"{title.lower()}, {BOARD_KW}",
        })
        start += timedelta(days=1)

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "Title", "Media URL", "Pinterest board", "Thumbnail",
            "Description", "Link", "Publish date", "Keywords"])
        w.writeheader()
        w.writerows(rows)
    print(f"пинов: {len(rows)} → {OUT_DIR}/")
    print(f"CSV: {OUT_CSV} (доска «{BOARD}», {rows[0]['Publish date']} .. {rows[-1]['Publish date']})")


if __name__ == "__main__":
    main()
