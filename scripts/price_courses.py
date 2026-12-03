#!/usr/bin/env python3
"""Оценщик курсов → цена.

Считает балл курса по измеримым признакам (объём, глубина, медиа, категория)
и выдаёт рекомендованную цену из вилки 499–2299 ₽ («не дёшево и не дорого»).

Формула:
  объём     = уроков: ≤5→10, ≤10→20, ≤20→32, ≤35→42, >35→50
  глубина   = средн. длина контента урока: <600→5, <1500→10, <3000→16, иначе 20
  медиа     = доля уроков с картинкой: <30%→4, <70%→10, <100%→15, 100%→18; +4 видео (макс 20)
  категория = +10 если trenirovki (мускульные карты дороже в производстве)
  балл = объём + глубина + медиа + категория  (0..100)
  цена: <25→499, <40→799, <55→999, <70→1299, <85→1799, иначе 2299

Запуск:
  python3 scripts/price_courses.py            # отчёт по всем живым курсам
  python3 scripts/price_courses.py --apply    # применить цены (PATCH)
"""
import json, os, sys, urllib.request

SB_URL = SB_KEY = None
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if line.startswith("SUPABASE_URL="): SB_URL = line.split("=", 1)[1].strip()
    if line.startswith("SUPABASE_SERVICE_ROLE_KEY="): SB_KEY = line.split("=", 1)[1].strip()


def rest(method, path, payload=None):
    req = urllib.request.Request(f"{SB_URL}/rest/v1/{path}", method=method,
        headers={"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY,
                 "Content-Type": "application/json", "Prefer": "return=representation"})
    if payload is not None:
        req.data = json.dumps(payload).encode()
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def score_course(lesson_count, total_chars, media_count, has_video, category):
    # объём
    if lesson_count <= 5: vol = 10
    elif lesson_count <= 10: vol = 20
    elif lesson_count <= 20: vol = 32
    elif lesson_count <= 35: vol = 42
    else: vol = 50
    # глубина
    avg = total_chars / max(lesson_count, 1)
    if avg < 600: dep = 5
    elif avg < 1500: dep = 10
    elif avg < 3000: dep = 16
    else: dep = 20
    # медиа
    ratio = media_count / max(lesson_count, 1)
    if ratio < 0.30: med = 4
    elif ratio < 0.70: med = 10
    elif ratio < 1.0: med = 15
    else: med = 18
    if has_video: med = min(20, med + 4)
    # категория
    cat = 10 if category == "trenirovki" else 0
    return vol + dep + med + cat, {"vol": vol, "dep": dep, "med": med, "cat": cat}


def price_for_score(s):
    if s < 25: return 499
    if s < 40: return 799
    if s < 55: return 999
    if s < 70: return 1299
    if s < 85: return 1799
    return 2299


def main():
    apply = "--apply" in sys.argv
    slug_arg = None
    if "--slug" in sys.argv:
        i = sys.argv.index("--slug")
        if i + 1 < len(sys.argv):
            slug_arg = sys.argv[i + 1]
    courses = rest("GET", "courses?select=id,slug,title,price,category&order=sort_order")
    if slug_arg:
        courses = [c for c in courses if c.get("slug") == slug_arg]
    else:
        courses = [c for c in courses if c.get("category")]  # только опубликованные (есть категория)
    print(f"{'курс':<22} {'уроков':>6} {'глубина':>8} {'медиа':>6} {'балл':>5} {'было':>6} {'→':>2} {'цена':>6}")
    print("-" * 66)
    for c in courses:
        cid = c["id"]
        mods = rest("GET", f"course_modules?select=id&course_id=eq.{cid}")
        mod_ids = [m["id"] for m in mods]
        lessons = []
        for mid in mod_ids:
            lessons.extend(rest("GET", f"course_lessons?select=content,file_url,video_url&module_id=eq.{mid}"))
        n = len(lessons)
        if n == 0:
            continue
        total_chars = sum(len((l.get("content") or "")) for l in lessons)
        media_count = sum(1 for l in lessons if l.get("file_url"))
        has_video = any(l.get("video_url") for l in lessons)
        score, parts = score_course(n, total_chars, media_count, has_video, c.get("category"))
        price = price_for_score(score)
        avg = total_chars // max(n, 1)
        old = int(c.get("price") or 0)
        mark = "" if price == old else ("↑" if price > old else "↓")
        print(f"{c['slug']:<22} {n:>6} {avg:>8} {media_count}/{n:<4} {score:>5} {old:>6} → {price:>6} {mark}")
        if apply and price != old:
            rest("PATCH", f"courses?id=eq.{cid}", {"price": price})
            print(f"    ✓ цена применена: {old} → {price}")
    print("\n--apply — применить цены. Формула: scripts/price_courses.py (в шапке).")


if __name__ == "__main__":
    main()
