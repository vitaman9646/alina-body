#!/usr/bin/env python3
"""Вставка курса «Свежее лицо» в Supabase.

Читает content/antiotek-course.json, создаёт course + course_modules + course_lessons.
Обложка = alina-media/svezhee-litso/cover.jpg (грузится отдельно).
Иллюстрации уроков (file_url) — Phase 2, пока NULL.

Запуск: python3 scripts/insert_antiotek_course.py
"""
import json, os, sys, urllib.request

SB_URL = SB_KEY = None
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if line.startswith("SUPABASE_URL="):
        SB_URL = line.split("=", 1)[1].strip()
    if line.startswith("SUPABASE_SERVICE_ROLE_KEY="):
        SB_KEY = line.split("=", 1)[1].strip()

ROOT = "/home/hermes/alina-body"
DATA = json.load(open(f"{ROOT}/content/antiotek-course.json"))
PUB = f"{SB_URL}/storage/v1/object/public/alina-media/svezhee-litso"


def rest(method, path, payload=None):
    req = urllib.request.Request(f"{SB_URL}/rest/v1/{path}", method=method,
        headers={"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY,
                 "Content-Type": "application/json", "Prefer": "return=representation"})
    if payload is not None:
        req.data = json.dumps(payload).encode()
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def delete_existing(slug):
    try:
        cur = rest("GET", f"courses?select=id&slug=eq.{slug}")
        if cur:
            cid = cur[0]["id"]
            rest("DELETE", f"course_lessons?module_id=in.(select id from course_modules where course_id=eq.{cid})")
            rest("DELETE", f"course_modules?course_id=eq.{cid}")
            rest("DELETE", f"courses?id=eq.{cid}")
            print(f"удалён старый курс {slug} (id {cid})")
    except Exception as ex:
        print("нет старого курса:", ex)


def main():
    c = DATA["course"]
    delete_existing(c["slug"])

    course = {
        "slug": c["slug"], "title": c["title"],
        "short_description": c["pitch"],
        "description": c["description"],
        "cover_url": f"{PUB}/cover.jpg",
        "price": c["price"], "currency": c["currency"],
        "duration_days": c["duration_days"], "level": c["level"],
        "target_audience": c["target_audience"],
        "status": "review", "is_free": False, "category": c["category"],
    }
    created = rest("POST", "courses", course)
    cid = created[0]["id"]
    print(f"course id: {cid}")

    total_lessons = 0
    for mi, m in enumerate(DATA["modules"], 1):
        mod = rest("POST", "course_modules", {
            "course_id": cid, "title": m["title"], "description": m.get("description"),
            "sort_order": mi,
        })
        mid = mod[0]["id"]
        for i, les in enumerate(m["lessons"], 1):
            rest("POST", "course_lessons", {
                "module_id": mid, "title": les["title"],
                "description": les.get("intro"),
                "lesson_type": "text", "video_url": None,
                "content": les["content_html"],
                "file_url": None,
                "duration_minutes": 4,
                "is_preview": bool(les.get("is_preview")),
                "sort_order": i,
            })
            total_lessons += 1
        print(f"  ✓ {m['title'][:50]} → {len(m['lessons'])} уроков")

    print(f"\nГОТОВО. Курс «{c['title']}» (slug={c['slug']}, status=review, category={c['category']}): {len(DATA['modules'])} модулей / {total_lessons} уроков.")


if __name__ == "__main__":
    main()
