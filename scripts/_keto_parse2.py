import pymupdf
import json
import re

SRC = "inbox/swband-keto/[SW.BAND] 01-Кето-меню на 3 недели для трех-, двух- и одноразового питания_2.pdf"

STOP = ("СКАЧАНО", "Created", "Master", "Editor", "PDF", "drberg.ru",
        "Книги Доктора", "Официальное", "Любое копирование")

LEFT_X = 250  # граница колонок: <250 ингредиенты, >=250 шаги


def spans(doc, idx):
    d = doc[idx].get_text("dict")
    out = []
    for block in d["blocks"]:
        for line in block.get("lines", []):
            for s in line["spans"]:
                t = s["text"].strip()
                if t:
                    out.append((s["bbox"][0], s["bbox"][1], s["size"], t))
    return out


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


def is_title(t, sz):
    if sz < 13.5:
        return False
    if any(x in t for x in STOP):
        return False
    if len(t) < 4 or len(t) > 60:
        return False
    if not any(c.isalpha() for c in t):
        return False
    if t != t.upper():
        return False
    return True


def parse_kbzhu(ss):
    """Значения КБЖУ: (x0, sz, text) в верхней зоне 100<y<330, sz>=12."""
    kb = [(x, y, sz, t) for x, y, sz, t in ss if 100 < y < 330 and sz >= 12]
    if not kb:
        return None
    labels = [(x, y, sz, t) for x, y, sz, t in ss if 100 < y < 330 and 9 <= sz < 12 and t in
              ("ККАЛ", "БЕЛКА", "ЖИРА", "УГЛЕВОДОВ", "КЛЕТЧАТКИ", "ЧИСТЫХ", "РАЗМЕР", "ПОРЦИИ", "НА")]
    res = {}
    for x, y, sz, t in kb:
        lab = ""
        for lx, ly, lsz, lt in labels:
            if abs(lx - x) < 28:
                lab += " " + lt
        res[lab.strip()] = t
    return res


def parse_recipe(doc, idx):
    ss = spans(doc, idx)
    # название
    title = None
    for x, y, sz, t in sorted(ss, key=lambda a: (a[1], a[0])):
        if is_title(t, sz):
            title = clean(t)
            break
    if not title:
        return None
    # порции
    portions = ""
    for x, y, sz, t in ss:
        if re.match(r"На\s+\d+", t) and sz <= 9:
            portions = clean(t)
    # ингредиенты: левая колонка, sz<=9, y>360
    ing = [t for x, y, sz, t in ss if x < LEFT_X and sz <= 9 and y > 360
           and not any(s in t for s in STOP)]
    ing = [clean(t) for t in ing if clean(t)]
    # склейка по y (порядок чтения)
    ing_by_y = sorted([(y, x, t) for x, y, sz, t in ss if x < LEFT_X and sz <= 9 and y > 360],
                      key=lambda a: (a[0], a[1]))
    ingredients_text = " ".join(t for _, _, t in ing_by_y)
    # шаги: правая колонка, sz>=10, y>360; + номера sz~7
    step_spans = sorted([(y, x, t) for x, y, sz, t in ss if x >= LEFT_X and y > 360
                         and not any(s in t for s in STOP)],
                        key=lambda a: (a[0], a[1]))
    steps_text = " ".join(t for _, _, t in step_spans)
    kb = parse_kbzhu(ss)
    return {
        "page": idx + 1, "title": title, "portions": portions,
        "ingredients": ingredients_text, "steps": steps_text, "kbzhu": kb,
    }


def main():
    doc = pymupdf.open(SRC)
    recipes = []
    for idx in range(28, len(doc)):
        r = parse_recipe(doc, idx)
        if r:
            recipes.append(r)
    doc.close()
    # объединить продолжения (одинаковый title подряд)
    merged = []
    for r in recipes:
        if merged and merged[-1]["title"] == r["title"]:
            prev = merged[-1]
            prev["ingredients"] = (prev["ingredients"] + " " + r["ingredients"]).strip()
            prev["steps"] = (prev["steps"] + " " + r["steps"]).strip()
            prev["kbzhu"] = prev["kbzhu"] or r["kbzhu"]
        else:
            merged.append(dict(r))
    with open("content/keto-recipes-raw.json", "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=1)
    print(f"Рецептов (после склейки): {len(merged)}")
    for r in merged:
        kb = r["kbzhu"] or {}
        print(f"[{r['page']}] {r['title']} | порции={r['portions']!r} | кбжу={kb}")


if __name__ == "__main__":
    main()
