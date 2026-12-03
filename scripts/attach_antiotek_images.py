#!/usr/bin/env python3
"""Привязать иллюстрации к урокам курса «Свежее лицо» (PATCH file_url)."""
import json, os, urllib.request

SB_URL = SB_KEY = None
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if line.startswith("SUPABASE_URL="): SB_URL = line.split("=", 1)[1].strip()
    if line.startswith("SUPABASE_SERVICE_ROLE_KEY="): SB_KEY = line.split("=", 1)[1].strip()

ROOT = "/home/hermes/alina-body"
DATA = json.load(open(f"{ROOT}/content/antiotek-course.json"))
PUB = f"{SB_URL}/storage/v1/object/public/alina-media/svezhee-litso"

# lesson-slug -> image file
LESSON_IMG = {
    "pochemu-otekaet": "face-otek",
    "kogda-k-vrachu": "kogda-k-vrachu",
    "pit-menshe-ne-vyhod": "stakan-vody",
    "orientir-cvet-mochi": "cvet-mochi",
    "chto-zaderzhivaet-vodu": "skrytaya-sol",
    "chto-pomogaet-balansu": "kaliy-zelen",
    "podushka-rovnaya-liniya": "podushka-sheya",
    "poza-vo-sne": "poza-sna",
    "chetyre-aktiva": "kosmetika-aktivy",
    "kak-nanosit": "massazh-litsa",
    "vecher-bez-soli": "vecherny-uzhin",
    "voda-i-gadzhety": "rezhim-vody",
    "stop-gravitaciya": "ritual-v-posteli",
    "ekspress-kompressy": "zeleny-chay",
}

def rest(method, path, payload=None):
    req = urllib.request.Request(f"{SB_URL}/rest/v1/{path}", method=method,
        headers={"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY,
                 "Content-Type": "application/json", "Prefer": "return=representation"})
    if payload is not None:
        req.data = json.dumps(payload).encode()
    return json.loads(urllib.request.urlopen(req, timeout=60).read())

# курс
course = rest("GET", f"courses?select=id&slug=eq.svezhee-litso")
cid = course[0]["id"]
mods = rest("GET", f"course_modules?select=id&course_id=eq.{cid}&order=sort_order")
mod_ids = [m["id"] for m in mods]

# уроки по порядку (модули по sort_order, внутри — уроки по sort_order)
lessons = []
for m in mods:
    ls = rest("GET", f"course_lessons?select=id,title&module_id=eq.{m['id']}&order=sort_order")
    lessons.extend(ls)

# порядок уроков из контента
ordered_slugs = [l["slug"] for m in DATA["modules"] for l in m["lessons"]]
if len(ordered_slugs) != len(lessons):
    print(f"⚠️ рассинхрон: контент {len(ordered_slugs)} уроков, Supabase {len(lessons)}")

for i, slug in enumerate(ordered_slugs):
    if i >= len(lessons):
        break
    img = LESSON_IMG.get(slug)
    if not img:
        print(f"  ? {slug}: нет иллюстрации")
        continue
    url = f"{PUB}/{img}.jpg"
    rest("PATCH", f"course_lessons?id=eq.{lessons[i]['id']}", {"file_url": url})
    print(f"  ✓ {lessons[i]['title'][:40]} → {img}.jpg")

print("ГОТОВО. file_url проставлены.")
