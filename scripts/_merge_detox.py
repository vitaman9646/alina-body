import json, glob, os
d = os.path.dirname(os.path.abspath(__file__))
base = os.path.join(d, "..", "content/detox")
recipes = []
for f in sorted(glob.glob(os.path.join(base, "blk-*.json"))):
    with open(f) as fh:
        recipes.extend(json.load(fh))
print("файлов блоков:", len(glob.glob(os.path.join(base, "blk-*.json"))))
print("всего рецептов:", len(recipes))
meals = {}
for r in recipes:
    meals[r["meal"]] = meals.get(r["meal"], 0) + 1
print("по приёмам:", meals)
# уникальные названия (для подсчёта фото)
titles = [r["title"] for r in recipes]
print("уникальных названий:", len(set(titles)))
dup = [t for t in set(titles) if titles.count(t) > 1]
print("дубликаты:", dup)
# проверить, что у всех есть ingredients/steps
bad = [r["title"] for r in recipes if not r.get("ingredients") or not r.get("steps")]
print("без ингредиентов/шагов:", bad)
json.dump(recipes, open(os.path.join(base, "all.json"), "w"), ensure_ascii=False, indent=1)
print("OK -> all.json")
