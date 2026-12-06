import json

BASE = "/home/hermes/alina-body"
CLEAN = f"{BASE}/content/keto-recipes-clean.json"

# порядок = приоритет (первое совпадение побеждает)
RULES = [
    ("drink", ["напиток", "смузи", "чай", "буллетпруф"]),
    ("sauce", ["кетчуп", "майонез", "заправка", "соус «", "соус к", "соус без"]),
    ("soup", ["суп"]),
    ("dessert", ["мусс", "мороженое", "печенье", "батончик", "помадка"]),
    ("bakery", ["хлеб", "фокачча", "крекеры", "бейглы", "булочки"]),
    ("fish", ["лосось", "тунц", "рыба", "рыбой", "семг", "креветки", "морепродукт"]),
    ("breakfast", ["завтрак", "бенедикт", "яичн", "яйц", "оладьи", "оладушки", "вафли", "яйца"]),
    ("salad", ["салат", "ролл", "пинчо", "палочки", "жиробомба", "морковь"]),
    ("meat", ["стейк", "отбивн", "котлет", "куриц", "индейк", "говядин", "фарш", "мясо",
              "колбаск", "фрикадельк", "бедрышк", "тушенк", "наггетс", "рулет"]),
    ("veg", ["капуста", "цукини", "кабачок", "брокколи", "баклажан", "гриб", "рис",
             "макароны", "спагетти", "лапша", "овощ", "перц"]),
]


def categorize(title):
    t = title.lower()
    for cat, kws in RULES:
        if any(k in t for k in kws):
            return cat
    return "meat"


def main():
    rs = json.load(open(CLEAN, encoding="utf-8"))
    from collections import Counter
    c = Counter()
    for r in rs:
        r["category"] = categorize(r["title"])
        c[r["category"]] += 1
    json.dump(rs, open(CLEAN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("категории:", dict(c))
    for r in rs:
        print(f"  {r['category']:10s} {r['title']}")


if __name__ == "__main__":
    main()
