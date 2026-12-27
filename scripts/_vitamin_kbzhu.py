#!/usr/bin/env python3
"""Пересчёт КБЖУ курса «Витаминный заряд» по ингредиентам (оценка ±10–15%)."""
import json, re, os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "content/vitamin-course.json")

UNIT_W = {
    "яйц": 50, "банан": 120, "яблок": 150, "финик": 15,
    "манго": 200, "лимон": 90, "лайм": 60, "апельсин": 130,
}

# стем -> (ккал, б, ж, у) на 100 г
NUTR = {
    # ягоды/фрукты
    "облепих": (82, 1.2, 5.4, 5.7),
    "смородин": (44, 1.0, 0.4, 7.3),
    "калин": (26, 0.4, 0.2, 6.5),
    "манго": (60, 0.8, 0.4, 15),
    "банан": (89, 1.1, 0.3, 22.8),
    "яблок": (47, 0.4, 0.4, 11.7),
    "финик": (282, 2.5, 0.4, 75),
    # семена/орехи/крупы
    "чиа": (486, 16.5, 30.7, 42),
    "гречк": (329, 12.6, 3.3, 62),
    "овсяные хлоп": (352, 12.3, 6.1, 62),
    "овсян": (352, 12.3, 6.1, 62),
    "лён": (534, 18.3, 42, 28.9),
    # сладкое/молочное/жидкое
    "кокосовый йогурт": (75, 1.0, 4.5, 6.0),
    "йогурт": (60, 4.3, 2, 6.4),
    "кокосовые сливки": (170, 1.8, 17, 4.0),
    "кокосовое молоко": (197, 2.3, 21.3, 2.8),
    "овсяное молоко": (44, 1.0, 1.5, 7.0),
    "миндальное молоко": (25, 0.5, 2.2, 0.5),
    "кедровое молоко": (50, 1.0, 2.5, 5.0),
    "растительное молоко": (38, 1.0, 2.0, 4.0),
    "настой шиповника": (7, 0.1, 0.0, 1.5),
    "мёд": (304, 0.3, 0, 82.4),
    "мед": (304, 0.3, 0, 82.4),
}

IGNORE = ["вода", "соль", "спец", "перец", "кориц", "ванил", "агар",
          "имбир", "кинз", "петрушк", "укроп", "чеснок", "зелень",
          "уксус", "лимон", "лайм", "апельсин", "цедр", "шпинат",
          "салат", "крапив", "одуванчик", "липов", "чабрец", "тимьян",
          "иван-чай", "кипрей", "ростк", "капуст", "сироп", "топинамбур"]

FRACS = {"½": 0.5, "¼": 0.25, "¾": 0.75}


def extract_num(a):
    toks = re.findall(r"(\d+(?:[.,]\d+)?|[½¼¾])", a.replace(",", "."))
    if not toks:
        return None
    vals = [FRACS[t] if t in FRACS else float(t) for t in toks]
    if len(vals) == 1:
        return vals[0]
    if re.search(r"[–—-]", a):
        return (vals[0] + vals[1]) / 2.0
    return vals[0]


def to_grams(name, amount):
    if not amount:
        return 0
    a = amount.replace(",", ".").strip().lower()
    if any(x in a for x in ["по вкусу", "по желанию", "по необходимости",
                            "на глаз", "по объёму", "по объему"]):
        return 0
    num = extract_num(a)
    if num is None:
        return 0
    if "дес. л" in a or "дес.л" in a:
        return num * 10
    if "ст. л" in a or "ст.л" in a:
        return num * 15
    if "ч. л" in a or "ч.л" in a:
        return num * 5
    if re.search(r"\bмл\b", a):
        return num
    if re.search(r"\bкг\b", a):
        return num * 1000
    if re.search(r"\bг\b", a):
        return num
    if re.search(r"\bл\b", a):
        return num * 1000

    low = name.lower().replace("ё", "е")
    if (re.search(r"\bшт\b", a) or re.search(r"средн", a)
            or re.search(r"небольш", a)):
        w = 100
        for stem, ww in UNIT_W.items():
            if stem in low:
                w = ww
                break
        return num * w
    return num  # fallback: граммы


def lookup(name):
    low = name.lower().replace("ё", "е")
    # лён — по исходному имени и границе слова («льна» != стем «лён»)
    if re.search(r"\bлён\b", name) or re.search(r"\bльна\b", name):
        return (534, 18.3, 42, 28.9)
    # точные фразы первыми (longest)
    for stem in sorted(NUTR, key=len, reverse=True):
        if stem in low:
            return NUTR[stem]
    for w in IGNORE:
        if re.search(r"\b" + w, low):
            return (0, 0, 0, 0)
    return None


def calc(lesson):
    if not lesson.get("ingredients"):
        return None
    total = [0.0, 0.0, 0.0, 0.0]
    for name, amount in lesson["ingredients"]:
        g = to_grams(name, amount)
        if g <= 0:
            continue
        v = lookup(name)
        if not v:
            continue
        for i in range(4):
            total[i] += v[i] * g / 100.0
    portions = lesson.get("portions") or 1
    per = [x / portions for x in total]
    return {"kcal": int(round(per[0])), "protein": round(per[1], 1),
            "fat": round(per[2], 1), "carbs": round(per[3], 1),
            "per": "порция", "estimated": True}


def main():
    data = json.load(open(SRC))
    missed = []
    done = 0
    for m in data["modules"]:
        for les in m["lessons"]:
            if les.get("type") != "recipe":
                continue
            kb = calc(les)
            if kb:
                les["kbzhu"] = kb
                done += 1
            for name, amount in les.get("ingredients", []):
                g = to_grams(name, amount)
                if g > 0 and lookup(name) is None:
                    missed.append(name)
    json.dump(data, open(SRC, "w"), ensure_ascii=False, indent=2)
    print(f"КБЖУ посчитано: {done}")
    print("нераспознанные:", sorted(set(missed)))
    for m in data["modules"]:
        for les in m["lessons"]:
            if les.get("type") == "recipe":
                print(f"  {les['slug']}: {les.get('kbzhu')}")


if __name__ == "__main__":
    main()
