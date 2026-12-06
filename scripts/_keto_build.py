#!/usr/bin/env python3
"""Сборка курса «Кето с умом» в Supabase: courses + course_modules + course_lessons.
Идемпотентно: удаляет прежний курс с slug keto-plan. file_url (фото) проставляется позже.
"""
import os
import re
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone

BASE = "/home/hermes/alina-body"
RECIPES = f"{BASE}/content/keto-recipes-clean.json"
MENU = f"{BASE}/content/keto-menu-raw.json"

env = {}
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k] = v.strip()
SUPA = env["SUPABASE_URL"].rstrip("/")
SKEY = env["SUPABASE_SERVICE_ROLE_KEY"]
H = {"apikey": SKEY, "Authorization": "Bearer " + SKEY,
     "Content-Type": "application/json", "Prefer": "return=representation"}

SLUG = "keto-plan"

# Названия модулей по категориям
CAT_MODULES = [
    ("breakfast", "Завтраки", "Яйца, оладьи, вафли и другие блюда для первого приёма пищи."),
    ("meat", "Мясо и птица", "Говядина, курица, индейка и фарш — сытные основные блюда."),
    ("fish", "Рыба и морепродукты", "Лосось, тунец и другие источники белка и омега-3."),
    ("veg", "Овощи и гарниры", "Капуста, цукини и «заменители» круп и пасты — гарниры без крахмала."),
    ("salad", "Салаты и закуски", "Свежие салаты и закуски к основному блюду."),
    ("soup", "Супы", "Густые супы-пюре и сытные бульоны."),
    ("bakery", "Выпечка и хлеб", "Кето-хлеб, булочки, крекеры и вафли без зерновой муки."),
    ("sauce", "Соусы и заправки", "Кетчуп, майонез и заправки без сахара."),
    ("dessert", "Десерты", "Сладости без сахара: муссы, печенье и мороженое."),
    ("drink", "Напитки", "Электролитный напиток, смузи и чай для жирового топлива."),
]

DISCLAIMER = ("При болях, хронических заболеваниях, беременности или кормлении — сначала "
              "консультация врача. Это не лечение.")


def req(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(f"{SUPA}/rest/v1/{path}", data=data, headers=H, method=method)
    try:
        body = urllib.request.urlopen(r, timeout=60).read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Supabase {method} {path} -> {e.code}: {e.read().decode()[:300]}")
    return json.loads(body) if body else []


def delete_course(slug):
    rows = req("GET", f"courses?slug=eq.{slug}&select=id")
    for c in rows:
        mods = req("GET", f"course_modules?course_id=eq.{c['id']}&select=id")
        for m in mods:
            req("DELETE", f"course_lessons?module_id=eq.{m['id']}")
            req("DELETE", f"course_modules?id=eq.{m['id']}")
        req("DELETE", f"courses?id=eq.{c['id']}")
        print(f"удалён прежний курс {slug}")


def clean_menu_name(s):
    s = re.sub(r"\(\s*стр\.\s*\d+\s*\)", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = s.strip("()")
    return s


def kbzhu_str(kb):
    if not kb:
        return ""
    def v(k):
        return kb.get(k, "")
    parts = []
    if v("ККАЛ"):
        parts.append(f"{v('ККАЛ')} ккал")
    for label, key in [("Б", "БЕЛКА"), ("Ж", "ЖИРА"), ("У", "УГЛЕВОДОВ")]:
        if v(key):
            parts.append(f"{label} {v(key)}")
    s = " · ".join(parts)
    if v("ЧИСТЫХ УГЛЕВОДОВ"):
        s += f" (чистых углеводов {v('ЧИСТЫХ УГЛЕВОДОВ')})"
    return s


def recipe_html(r):
    h = ["<h3>Ингредиенты</h3>", "<ul>"]
    for i in r["ingredients"]:
        h.append(f"<li>{i}</li>")
    h.append("</ul>")
    h.append("<h3>Приготовление</h3><ol>")
    for s in r["steps"]:
        h.append(f"<li>{s}</li>")
    h.append("</ol>")
    kb = kbzhu_str(r["kbzhu"])
    if kb:
        h.append(f"<p><strong>КБЖУ на порцию:</strong> {kb}</p>")
    return "".join(h)


def menu_day_html(day):
    def row(label, items):
        items = [clean_menu_name(x) for x in items if clean_menu_name(x)]
        if not items:
            return ""
        return f"<p><strong>{label}:</strong> {', '.join(items)}</p>"
    h = [f"<h3>День {day['day']}</h3>",
         row("Завтрак", day.get("breakfast", [])),
         row("Обед", day.get("lunch", [])),
         row("Ужин", day.get("dinner", []))]
    if day.get("kbzhu"):
        h.append(f"<p>{day['kbzhu']}</p>")
    return "".join(h)


def main():
    recipes = json.load(open(RECIPES, encoding="utf-8"))
    menu = json.load(open(MENU, encoding="utf-8"))
    delete_course(SLUG)

    course = req("POST", "courses", {
        "slug": SLUG,
        "title": "Кето с умом: 7 дней меню и 90+ рецептов",
        "short_description": "Готовое меню на неделю и книга из 90+ кето-рецептов с КБЖУ — мягкий старт без жёсткого голодания.",
        "description": ("Кето без фанатизма: понятный вход в низкоуглеводный режим. Внутри — меню на 7 дней "
                        "(завтрак, обед, ужин) и библиотека рецептов по категориям, у каждого блюда — ингредиенты, "
                        "пошаговое приготовление и КБЖУ на порцию. Без ОМАД и жёсткого голодания: начинаем с трёх "
                        "приёмов в день. Отдельно — кому кето не подходит и с чего начать без срывов. " + DISCLAIMER),
        "cover_url": None,
        "price": 1499,
        "currency": "RUB",
        "duration_days": 7,
        "level": "beginner",
        "target_audience": "Девушки 18–28, кето-старт и готовое меню",
        "status": "review",
        "is_free": False,
        "sort_order": 5,
        "seo_title": "Кето с умом: меню на 7 дней и 90+ рецептов",
        "seo_description": "Кето-план для начинающих: меню на неделю и библиотека рецептов с КБЖУ. Без жёсткого голодания.",
        "published_at": datetime.now(timezone.utc).isoformat(),
    })[0]
    cid = course["id"]
    print(f"курс создан id={cid}")

    # модуль введения
    intro = req("POST", "course_modules", {"course_id": cid, "title": "Старт", "sort_order": 1,
                                            "description": "Что такое кето, как устроен курс и кому он не подходит."})[0]
    intro_lessons = [
        ("Как устроен курс", "Меню на 7 дней + рецепты с КБЖУ. Меню — что есть и когда, рецепты — как готовить. "
         "Начинаем с трёх приёмов в день и убираем перекусы. Углеводов 20–50 г в день, основное топливо — жир, "
         "овощи и зелень в каждом приёме.", "Начинай с раздела «Меню» — там готовый план на день. Блюда из меню готовь по рецептам из этой книги. Первая неделя — адаптация, возможна лёгкая слабость, она проходит."),
        ("Кому кето не подходит", "Беременность и кормление, диабет 1 типа, болезни почек, печени, желчного пузыря, "
         "нарушения пищевого поведения в анамнезе. Если сомневаешься — сначала к врачу. " + DISCLAIMER, "Это материал о режиме питания, а не лечение. Диагноз и дозировки — только врач."),
    ]
    for j, (t, desc, body) in enumerate(intro_lessons):
        req("POST", "course_lessons", {"module_id": intro["id"], "title": t, "description": desc,
                                        "lesson_type": "text", "content": f"<p>{body}</p>",
                                        "duration_minutes": 3, "is_preview": (j == 0), "sort_order": j + 1})
    print("модуль 'Старт' готов")

    # модуль меню
    menumod = req("POST", "course_modules", {"course_id": cid, "title": "Меню на 7 дней", "sort_order": 2,
                                              "description": "Готовый план на неделю: завтрак, обед и ужин на каждый день."})[0]
    for i, day in enumerate(menu):
        req("POST", "course_lessons", {"module_id": menumod["id"], "title": f"День {day['day']}",
                                        "description": "Завтрак, обед и ужин на день — из рецептов этой книги.",
                                        "lesson_type": "text", "content": menu_day_html(day),
                                        "duration_minutes": 1, "is_preview": False, "sort_order": i + 1})
    print(f"модуль 'Меню' готов ({len(menu)} дней)")

    # модули рецептов
    so = 3
    for cat, mod_title, mod_desc in CAT_MODULES:
        items = [r for r in recipes if r["category"] == cat]
        if not items:
            continue
        mod = req("POST", "course_modules", {"course_id": cid, "title": mod_title, "sort_order": so,
                                              "description": mod_desc})[0]
        for j, r in enumerate(items):
            desc = r["portions"] or ""
            req("POST", "course_lessons", {"module_id": mod["id"], "title": r["title"],
                                            "description": desc, "lesson_type": "text",
                                            "content": recipe_html(r), "file_url": None,
                                            "duration_minutes": 10, "is_preview": False, "sort_order": j + 1})
        print(f"модуль '{mod_title}' готов ({len(items)} рецептов)")
        so += 1
    print(f"\nГОТОВО. Курс {SLUG} собран. Далее: python3 scripts/price_courses.py --slug {SLUG} --apply")


if __name__ == "__main__":
    main()
