import pymupdf
import json
import re

SRC = "inbox/swband-keto/[SW.BAND] 01-Кето-меню на 3 недели для трех-, двух- и одноразового питания_2.pdf"

STOP = ("СКАЧАНО", "Created", "drberg.ru", "Master", "Editor", "PDF",
        "Продолжение рецепта", "Книги Доктора", "Официальное", "используйте",
        "Любое копирование", "иное использование")

STOP_CAPS = {
    "ККАЛ", "БЕЛКА", "ЖИРА", "УГЛЕВОДОВ", "КЛЕТЧАТКИ", "РАЗМЕР", "ПОРЦИИ",
    "ЧИСТЫХ", "ИНГРЕДИЕНТЫ", "ИНСТРУКЦИЯ", "ИНСТРУКЦИЯ ПО", "ПРИГОТОВЛЕНИЮ",
    "ПРИГОТОВЛЕНИЯ", "МЕНЮ", "НА", "НЕДЕЛЮ", "ТРЕХРАЗОВОЕ", "ДВУХРАЗОВОЕ",
    "ОДНОРАЗОВОЕ", "ПИТАНИЕ", "ПИТАНИЯ", "СПИСОК", "ПОКУПОК", "ОБЕД", "УЖИН",
    "ЗАВТРАК", "СТРАНИЦА", "ДЛЯ", "ЗАПИСЕЙ", "ПЛАНИРОВАНИЯ", "ПОДРОБНЕЕ",
    "БЕЗМОЛОЧНОЕ", "ОВОЩИ", "БЕЛКИ", "ЖИРЫ", "УГЛЕВОДЫ", "ИНСУЛИН",
    "СЖИГАНИЕ", "ЗДОРОВОЕ", "КЕТО", "ПОЛЕЗНЫЕ", "СОВЕТЫ", "КАК", "ПОЛЬЗОВАТЬСЯ",
    "КНИГОЙ", "РЕЦЕПТЫ", "РЕКОМЕНДУЕМАЯ", "ДНЕВНАЯ", "КАЛОРИЙНОСТЬ",
    "КОРОТКО", "ИНТЕРВАЛЬНОМ", "ГОЛОДАНИИ", "И", "БЕЗ", "ПЕРЕКУСА",
}

KB = re.compile(r"ККАЛ|БЕЛКА|ЖИРА|УГЛЕВОД|КЛЕТЧАТК|РАЗМЕР|ПОРЦИ|ЧИСТЫХ|Ингредиенты|Инструкция")


def page_rows(doc, idx, y_tol=6):
    d = doc[idx].get_text("dict")
    rows = {}
    for block in d["blocks"]:
        for line in block.get("lines", []):
            xs, txts, sz, y0 = [], [], 0, None
            for span in line["spans"]:
                t = span["text"].strip()
                if not t:
                    continue
                xs.append(span["bbox"][0])
                txts.append(t)
                sz = max(sz, span["size"])
                if y0 is None:
                    y0 = span["bbox"][1]
            if not txts:
                continue
            key = round(y0 / y_tol) * y_tol
            row = rows.setdefault(key, {"y": y0, "x0": min(xs), "size": 0, "parts": []})
            row["parts"].append((min(xs), " ".join(txts)))
            row["size"] = max(row["size"], sz)
    out = []
    for k in sorted(rows):
        r = rows[k]
        r["parts"].sort()
        r["text"] = " ".join(t for _, t in r["parts"])
        r["x0"] = min(x for x, _ in r["parts"])
        out.append(r)
    return out


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


def is_recipe_title(r):
    t = r["text"]
    if r["size"] < 11:
        return False
    if any(s in t for s in STOP):
        return False
    if len(t) < 4 or len(t) > 60:
        return False
    letters = [c for c in t if c.isalpha()]
    if len(letters) < 2:
        return False
    if t != t.upper():
        return False
    if t in STOP_CAPS:
        return False
    if re.fullmatch(r"[0-9\s.,гштстаканмл]+", t):
        return False
    return True


def main():
    doc = pymupdf.open(SRC)
    recipes = []
    for idx in range(28, len(doc)):
        rows = page_rows(doc, idx)
        titles = [r for r in rows if is_recipe_title(r)]
        if not titles:
            continue
        title = clean(titles[0]["text"])
        ingr, steps = [], []
        for r in rows:
            t = clean(r["text"])
            if not t or r["size"] >= 13:
                continue
            if KB.search(t) or any(s in t for s in STOP):
                continue
            if re.match(r"^\d+[\.\)]\s", t):
                steps.append(t)
            elif ("—" in t or "–" in t):
                ingr.append(t)
        kb = [r["text"] for r in rows if KB.search(r["text"]) and r["size"] >= 11]
        recipes.append({
            "page": idx + 1, "title": title,
            "ingredients": ingr, "steps": steps, "kbzhu_raw": kb,
        })
        print(f"[{idx+1}] {title} | ингр={len(ingr)} шаги={len(steps)}")
    doc.close()
    with open("content/keto-recipes-raw.json", "w", encoding="utf-8") as f:
        json.dump(recipes, f, ensure_ascii=False, indent=1)
    print(f"\nВсего: {len(recipes)} -> content/keto-recipes-raw.json")


if __name__ == "__main__":
    main()
