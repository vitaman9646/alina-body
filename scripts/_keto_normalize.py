import json
import os
import re
import sys
import time
import urllib.request
import urllib.error

BASE = "/home/hermes/alina-body"
RAW = f"{BASE}/content/keto-recipes-raw.json"
OUT = f"{BASE}/content/keto-recipes-clean.json"

# ключ deepseek
KEY = None
for p in ["~/.hermes/profiles/writer/.env", "~/.hermes/profiles/builder/.env", "~/.hermes/.env"]:
    fp = os.path.expanduser(p)
    if os.path.exists(fp):
        for line in open(fp):
            if line.startswith("DEEPSEEK_API_KEY="):
                KEY = line.split("=", 1)[1].strip()
                break
    if KEY:
        break
if not KEY:
    sys.exit("нет DEEPSEEK_API_KEY")


def ds(user):
    data = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "Ты — ассистент кулинарного редактора. Получаешь перемешанный текст рецепта. Верни СТРОГО JSON без пояснений и без markdown."},
            {"role": "user", "content": user},
        ],
        "temperature": 0.2,
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=data,
                                 headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    for attempt in range(4):
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=120).read())
            return r["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5 * (attempt + 1))
                continue
            return None
        except Exception:
            time.sleep(3)
    return None


CATEGORY_RULES = [
    ("soup", ["суп"]),
    ("sauce", ["соус", "кетчуп", "майонез", "заправка"]),
    ("drink", ["напиток", "смузи", "чай", "буллетпруф"]),
    ("dessert", ["мусс", "мороженое", "печенье", "батончик", "помадка"]),
    ("bakery", ["хлеб", "фокачча", "крекеры", "бейглы", "булочки", "вафли", "оладьи", "оладушки"]),
    ("breakfast", ["завтрак", "бенедикт", "яично", "яйца", "яичный", "яичная"]),
    ("fish", ["лосось", "тунец", "рыба", "семги", "семг", "креветки"]),
    ("salad", ["салат", "ролл", "пинчо", "палочки", "жиробомба", "морковь"]),
    ("veg", ["капуста", "цукини", "кабачок", "кабачковые", "брокколи", "баклажан", "грибы",
             "рис", "макароны", "спагетти", "лапша", "овощ", "перцы", "перца"]),
    ("meat", ["стейк", "отбивная", "отбивные", "котлет", "курица", "куриный", "куриные",
              "индейки", "говядин", "говяжьим", "фарш", "мясо", "колбаски", "фрикадельки",
              "бедрышки", "тушенка", "наггетсы", "рулет"]),
]


def categorize(title):
    t = title.lower()
    for cat, kws in CATEGORY_RULES:
        if any(k in t for k in kws):
            return cat
    return "meat"


def title_case(s):
    s = s.replace("«", " ").replace("»", " ").replace("–", " ").replace("-", " ")
    words = re.sub(r"\s+", " ", s).strip().split()
    lower = {"и", "на", "в", "с", "из", "по", "для", "к", "о", "об", "от", "до", "за", "у", "без", "со"}
    out = []
    for i, w in enumerate(words):
        if i > 0 and w.lower() in lower:
            out.append(w.lower())
        else:
            out.append(w[:1].upper() + w[1:].lower())
    return " ".join(out)


def main():
    recipes = json.load(open(RAW, encoding="utf-8"))
    clean = []
    for i, r in enumerate(recipes):
        title = title_case(r["title"])
        cat = categorize(title)
        prompt = (
            "Восстанови рецепт из перемешанного текста (ингредиенты и шаги смешаны, есть служебный мусор).\n"
            "1) ingredients — список строк формата «ингредиент — количество», в правильном порядке. "
            "Склей переносы строк (напр. «консервированный» + «тунец — 85 г» → «консервированный тунец — 85 г»). "
            "Убери «( стр. N )» и пустые скобки. СОХРАНИ числа, граммовки и единицы ТОЧНО как в тексте.\n"
            "2) steps — шаги приготовления, нумерованный список полными предложениями, в правильном порядке, без «N.» номеров.\n"
            "Верни СТРОГО JSON: {\"ingredients\": [\"...\"], \"steps\": [\"...\"]}\n\n"
            f"Текст рецепта:\n{r['ingredients']}\n\nШАГИ (перемешано):\n{r['steps']}"
        )
        content = ds(prompt)
        ing, steps = [], []
        if content:
            try:
                m = re.search(r"\{.*\}", content, re.S)
                j = json.loads(m.group(0))
                ing = j.get("ingredients", [])
                steps = j.get("steps", [])
            except Exception:
                pass
        if not ing and not steps:
            # фолбэк: сырой текст
            ing = [r["ingredients"]]
            steps = [r["steps"]]
        clean.append({
            "title": title,
            "orig_title": r["title"],
            "category": cat,
            "portions": r["portions"],
            "kbzhu": r["kbzhu"],
            "ingredients": ing,
            "steps": steps,
        })
        print(f"[{i+1}/{len(recipes)}] {cat:8s} {title} | ингр={len(ing)} шаги={len(steps)}", flush=True)
        time.sleep(0.4)
    json.dump(clean, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\nСохранено {len(clean)} -> {OUT}")


if __name__ == "__main__":
    main()
