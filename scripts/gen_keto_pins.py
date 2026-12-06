import io
import json
import os
import re
import sys
from datetime import date, timedelta

import requests

BASE = "/home/hermes/alina-body"
CLEAN = f"{BASE}/content/keto-recipes-clean.json"

sys.path.insert(0, f"{BASE}/scripts")
from gen_pins import build_pin, resolve_source, load_creds  # noqa: E402
from gen_recipe_photos import slugify  # noqa: E402

# 12 блюд по подстроке (разнообразные категории, аппетитные)
PICK = [
    "Яйца Бенедикт",
    "Чесночно Кокосовые Кето Вафли",
    "Кето Стейк с Лимоном",
    "Курица Капрезе",
    "Фаршированные Перцы с Курицей",
    "Лосось с Лимонно Чесночным Сливочным Соусом",
    "Кето Лазанья из Цукини",
    "Кето Салат с Авокадо и Лососем",
    "Суп Пюре с Грибами",
    "Фокачча с Оливками",
    "Шоколадный Мусс",
    "Запеканка с Брокколи и Рыбой",
]

BOARD = "Кето с умом"
LAND = "https://alina-body.fitness/course/keto-plan"
KW = "кето, рецепты, низкоуглеводное питание, меню"


def main():
    dry = "--dry-run" in sys.argv
    url, key = load_creds()
    rs = json.load(open(CLEAN, encoding="utf-8"))

    # найти точные title по подстроке
    chosen = []
    for sub in PICK:
        for r in rs:
            if sub in r["title"]:
                chosen.append(r)
                break

    start = date(2026, 12, 4)
    rows = []
    made = 0
    for i, r in enumerate(chosen):
        title = r["title"]
        slug = slugify(title)
        fname = f"keto-{slug}.jpg"
        if dry:
            print(f"[dry] {fname} <- {title}")
        else:
            try:
                img, mode = resolve_source(f"keto/{slug}.jpg")
                out = build_pin(img, mode, title)
                buf = io.BytesIO()
                out.save(buf, "JPEG", quality=88, optimize=True)
                up = requests.post(f"{url}/storage/v1/object/alina-media/pinterest/{fname}",
                                   headers={"Authorization": f"Bearer {key}", "apikey": key,
                                            "x-upsert": "true", "Content-Type": "image/jpeg"},
                                   data=buf.getvalue(), timeout=120)
                st = "ok" if up.status_code in (200, 201) else f"FAIL {up.status_code}"
                print(f"[+] {fname} <- {title}  {st}")
            except Exception as e:
                print(f"SKIP {title}: {e}")
                continue
        made += 1
        rows.append({
            "Title": f"Кето: {title}",
            "Media URL": f"https://tmzoyfhcajnukqotqspp.supabase.co/storage/v1/object/public/alina-media/pinterest/{fname}",
            "Pinterest board": BOARD,
            "Thumbnail": "",
            "Description": f"Кето-рецепт из курса «Кето с умом» — 90+ блюд с КБЖУ, меню на неделю и мягкий старт.",
            "Link": f"{LAND}?utm_content=keto-{slug}",
            "Publish date": (start + timedelta(days=i)).isoformat(),
            "Keywords": KW,
        })

    out_csv = f"{BASE}/content/pinterest-keto-plan.csv"
    import csv
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["Title", "Media URL", "Pinterest board", "Thumbnail",
                                          "Description", "Link", "Publish date", "Keywords"])
        w.writeheader()
        w.writerows(rows)
    print(f"\nПинов: {made} -> {out_csv}")


if __name__ == "__main__":
    main()
