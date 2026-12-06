import json
import os
import re
import sys
import time
import urllib.request
import urllib.error

BASE = "/home/hermes/alina-body"
CLEAN = f"{BASE}/content/keto-recipes-clean.json"
OUT = f"{BASE}/content/keto-dish-prompts.json"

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
            {"role": "system", "content": "Ты переводишь названия блюд в краткие английские описания для food-photography промпта. Верни СТРОГО JSON."},
            {"role": "user", "content": user},
        ],
        "temperature": 0.3,
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=data,
                                 headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    for a in range(4):
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=120).read())
            return r["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5 * (a + 1)); continue
            return None
        except Exception:
            time.sleep(3)
    return None


def main():
    rs = json.load(open(CLEAN, encoding="utf-8"))
    titles = [r["title"] for r in rs]
    # батчами по 30
    result = {}
    for i in range(0, len(titles), 30):
        batch = titles[i:i+30]
        user = ("Для каждого названия блюда дай короткое английское описание того, что должно быть на фото "
                "(само блюдо, без людей). Верни JSON-объект: {\"русское название\": \"english description\"}.\n\n"
                + json.dumps(batch, ensure_ascii=False))
        content = ds(user)
        if content:
            m = re.search(r"\{.*\}", content, re.S)
            if m:
                try:
                    result.update(json.loads(m.group(0)))
                except Exception:
                    pass
        time.sleep(0.5)
    # фолбэк: название как есть
    for t in titles:
        result.setdefault(t, t)
    json.dump(result, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"промптов: {len(result)} -> {OUT}")
    for t in titles:
        print(f"  {t} -> {result.get(t)}")


if __name__ == "__main__":
    main()
