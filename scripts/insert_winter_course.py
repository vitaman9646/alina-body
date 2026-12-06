#!/usr/bin/env python3
"""Публикация курса «7 дней: зимние 15 минут дома» в Supabase:
courses (7 дней + трипваер 3 дня) + course_modules + course_lessons + mini_course_themes.
Идемпотентно: сначала удаляет прежние записи с теми же slug.
"""
import os, json, urllib.request, urllib.error
from datetime import datetime, timezone

env = {}
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k] = v.strip()
SUPA = env["SUPABASE_URL"].rstrip("/")
SKEY = env["SUPABASE_SERVICE_ROLE_KEY"]
H = {"apikey": SKEY, "Authorization": "Bearer " + SKEY, "Content-Type": "application/json",
     "Prefer": "return=representation"}

MD = "/home/hermes/alina-body/content/course-winter-15.md"

COVER = f"{SUPA}/storage/v1/object/public/alina-media/course/winter-cover.jpg"
PHOTO = {
    "Разминка": "pilates-warmup",
    "Дыхание лёжа": "breathing-lying",
    "Наклон таза": "pelvic-tilt",
    "«Кошка-корова»": "cat-cow",
    "Скольжение пяткой": "heel-slides",
    "Заминка": "cooldown",
    "Пилатес-мостик": "pilates-bridge",
    "«Ракушка»": "clamshell",
    "Подъём ноги лёжа на боку": "side-leg-lift",
    "Круги ногой": "leg-circles",
    "«Сто»": "hundred",
    "Подъём головы и лопаток": "chest-lift",
    "Планка на коленях": "knee-plank",
    "Скольжение у стены": "roll-down-wall",
    "«Сфинкс»": "sphinx",
    "Скручивание лёжа": "spine-twist",
    "«Плавание»": "swimming",
    "Боковая планка с колен": "side-plank-knee",
}

MODULE_DESC = {
    1: "Мягкий вход: дыхание, нейтральный таз, скованность после тёмного дня.",
    2: "Ягодицы и таз: мостик, «ракушка», боковая линия — без прыжков.",
    3: "Кор и осанка: «сто», лопатки, планка на коленях, работа у стены.",
    4: "Спина и шея: разгрузка после дня за ноутбуком.",
    5: "Боковая линия: боковая планка, таз и мягкая ротация.",
    6: "Тихое кардио: круг из четырёх движений, соседи спят.",
    7: "Сборка недели и спокойная растяжка. Сохранить, а не рекорд.",
}


def req(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(f"{SUPA}/rest/v1/{path}", data=data, headers=H, method=method)
    try:
        body = urllib.request.urlopen(r, timeout=60).read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Supabase {method} {path} -> {e.code}: {e.read().decode()[:300]}")
    return json.loads(body) if body else []


def parse_md():
    days = []
    cur = None
    for line in open(MD, encoding="utf-8").read().splitlines():
        line = line.rstrip()
        if line.startswith("## "):
            cur = {"title": line[3:].strip(), "lessons": []}
            days.append(cur)
        elif line.startswith("### ") and cur is not None:
            cur["lessons"].append({"title": line[4:].strip(), "desc": "", "tech": "",
                                   "sets": "", "mistakes": "", "photo": ""})
        elif line.startswith("desc:") and cur and cur["lessons"]:
            cur["lessons"][-1]["desc"] = line[5:].strip()
        elif line.startswith("technique:") and cur and cur["lessons"]:
            cur["lessons"][-1]["tech"] = line[10:].strip()
        elif line.startswith("sets:") and cur and cur["lessons"]:
            cur["lessons"][-1]["sets"] = line[5:].strip()
        elif line.startswith("mistakes:") and cur and cur["lessons"]:
            cur["lessons"][-1]["mistakes"] = line[9:].strip()
        elif line.startswith("photo:") and cur and cur["lessons"]:
            cur["lessons"][-1]["photo"] = line[6:].strip()
    return days


def delete_course(slug):
    rows = req("GET", f"courses?slug=eq.{slug}&select=id")
    for c in rows:
        mods = req("GET", f"course_modules?course_id=eq.{c['id']}&select=id")
        for m in mods:
            req("DELETE", f"course_lessons?module_id=eq.{m['id']}")
            req("DELETE", f"course_modules?id=eq.{m['id']}")
        req("DELETE", f"courses?id=eq.{c['id']}")
        print(f"удалён прежний курс {slug}")


def build_course(slug, title, short_desc, desc, price, days, sort_order, seo_title, seo_desc):
    course = req("POST", "courses", {
        "slug": slug,
        "title": title,
        "short_description": short_desc,
        "description": desc,
        "cover_url": COVER,
        "preview_video_url": None,
        "price": price,
        "currency": "RUB",
        "duration_days": len(days),
        "level": "beginner",
        "target_audience": "Девушки 18–28, домашний фитнес без инвентаря",
        "status": "published",
        "is_free": False,
        "sort_order": sort_order,
        "seo_title": seo_title,
        "seo_description": seo_desc,
        "published_at": datetime.now(timezone.utc).isoformat(),
    })[0]
    cid = course["id"]
    total = 0
    for i, day in enumerate(days):
        mod = req("POST", "course_modules", {
            "course_id": cid,
            "title": day["title"],
            "description": MODULE_DESC.get(i + 1, ""),
            "sort_order": i + 1,
        })[0]
        for j, l in enumerate(day["lessons"]):
            photo_slug = PHOTO.get(l["title"])
            if not photo_slug:
                raise SystemExit(f"нет фото для урока: {l['title']!r}")
            photo = f"{SUPA}/storage/v1/object/public/alina-media/course/{photo_slug}.jpg"
            html = f"<p>{l['tech']}</p><p><strong>Подходы:</strong> {l['sets']}</p>"
            if l["mistakes"]:
                html += f"<p><strong>Частые ошибки:</strong> {l['mistakes']}</p>"
            dur = 3 if l["title"] in ("Разминка", "Заминка", "Глубокая растяжка") else 2
            req("POST", "course_lessons", {
                "module_id": mod["id"],
                "title": l["title"],
                "description": l["desc"],
                "lesson_type": "text",
                "content": html,
                "file_url": photo,
                "duration_minutes": dur,
                "is_preview": (i == 0 and j == 1),
                "sort_order": j + 1,
            })
            total += 1
    print(f"{slug}: {len(days)} дней, {total} уроков, id={cid}")
    return cid


days = parse_md()
assert len(days) == 7, len(days)
assert all(len(d["lessons"]) == 6 for d in days), [len(d["lessons"]) for d in days]

DISCLAIMER = ("При болях в спине, шее, суставах или после травмы — сначала консультация "
              "специалиста; это не лечение.")

MAIN = "winter-15-course"
TRIP = "winter-start-3"
delete_course(MAIN)
delete_course(TRIP)
req("DELETE", f"mini_course_themes?slug=eq.winter-15")

build_course(
    MAIN,
    "7 дней: зимние 15 минут дома",
    "Мягкая зимняя программа: 7 дней по 15 минут дома, без прыжков и без инвентаря.",
    "Зимняя программа на семь занятий: дыхание и нейтральный таз, ягодицы и бёдра без прыжков, "
    "кор и осанка, спина и шея после сидячего дня, боковая линия, тихое кардио и итоговая сборка "
    "с растяжкой. По 15 минут дома, на коврике, без инвентаря — для тёмного сезона, когда "
    "единственный реальный сценарий — короткое занятие вечером. Правило недели: не пропускать "
    "дважды. " + DISCLAIMER,
    1499,
    days,
    3,
    "Зимние 15 минут дома: 7 дней мягкой тренировки",
    "Домашняя тренировка зимой: 7 занятий по 15 минут без прыжков и инвентаря — ягодицы, кор, "
    "осанка, спина, баланс и спокойная растяжка. Техника каждого упражнения и частые ошибки.",
)

build_course(
    TRIP,
    "3 дня: вернуться в ритм зимой",
    "Три коротких занятия по 15 минут, чтобы вернуть привычку в тёмный сезон — без прыжков.",
    "Стартовый трипваер: первые три дня зимней программы. Дыхание и нейтральный таз, мягкая "
    "работа на ягодицы и бёдра без прыжков, кор и осанка за рабочим столом. По 15 минут дома, "
    "без инвентаря. " + DISCLAIMER,
    399,
    days[:3],
    4,
    "Вернуться в ритм зимой: 3 дня по 15 минут",
    "Три вводных занятия по 15 минут без прыжков: дыхание, ягодицы, кор и осанка. Дома, без "
    "инвентаря — для тех, кто зимой не может найти время на тренировку.",
)

theme = req("POST", "mini_course_themes", {
    "slug": "winter-15",
    "title": "Зимние 15 минут",
    "voice_line": "Тёмный сезон — не повод ждать весны: 15 минут дома, без прыжков, чтобы сохранить ритм.",
    "status": "published",
    "sort_order": 3,
    "tripwire_title": "3 дня: вернуться в ритм зимой",
    "tripwire_days": 3,
    "tripwire_minutes_per_day": 15,
    "tripwire_price": 399,
    "tripwire_slug": TRIP,
    "tripwire_image_url": COVER,
    "course_title": "7 дней: зимние 15 минут дома",
    "course_days": 7,
    "course_price": 1499,
    "course_slug": MAIN,
    "course_image_url": COVER,
    "created_by": "builder",
})[0]
print("theme:", theme["slug"], theme["status"])
