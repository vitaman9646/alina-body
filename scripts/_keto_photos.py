import io
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error

import requests

BASE = "/home/hermes/alina-body"
CLEAN = f"{BASE}/content/keto-recipes-clean.json"
PROMPTS = f"{BASE}/content/keto-dish-prompts.json"
API = "https://api.kie.ai"
MODEL = "nano-banana-2"
SKIP_CATS = {"sauce", "drink"}

TRANS = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
         "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
         "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
         "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
         "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya"}


def slugify(text):
    out = []
    for ch in text.lower().strip():
        if ch in TRANS:
            out.append(TRANS[ch])
        elif ch.isascii() and ch.isalnum():
            out.append(ch)
        elif ch in " -—–":
            out.append("-")
    return re.sub(r"-+", "-", "".join(out)).strip("-") or "recipe"


def load_key():
    for line in open(os.path.expanduser("~/credentials/kie.env")):
        if "=" in line and not line.startswith("#"):
            return line.split("=", 1)[1].strip()


def load_supa():
    d = {}
    for line in open(os.path.expanduser("~/credentials/threads.env")):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            d[k] = v.strip()
    return d["SUPABASE_URL"].rstrip("/"), d["SUPABASE_SERVICE_ROLE_KEY"]


def main():
    dry = "--dry-run" in sys.argv
    limit = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--limit=")), 0)

    rs = json.load(open(CLEAN, encoding="utf-8"))
    prompts = json.load(open(PROMPTS, encoding="utf-8"))
    targets = [r for r in rs if r["category"] not in SKIP_CATS]
    if limit:
        targets = targets[:limit]

    key = load_key()
    supa_url, supa_key = load_supa()
    H = {"apikey": supa_key, "Authorization": "Bearer " + supa_key, "Content-Type": "application/json"}
    photo_base = f"{supa_url}/storage/v1/object/public/alina-media/keto"

    course_id = "38144535-e946-401c-a627-6dfa1a64e88c"
    mods = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"{supa_url}/rest/v1/course_modules?course_id=eq.{course_id}&select=id", headers=H), timeout=30).read())
    title_to_lesson = {}
    for m in mods:
        ls = json.loads(urllib.request.urlopen(urllib.request.Request(
            f"{supa_url}/rest/v1/course_lessons?module_id=eq.{m['id']}&select=id,title", headers=H), timeout=30).read())
        for l in ls:
            title_to_lesson[l["title"]] = l["id"]
    print(f"уроков: {len(title_to_lesson)}, фото-блюд: {len(targets)}", flush=True)

    def submit(dish_en):
        inp = {"prompt": f"Photoreal food photography of {dish_en}, top-down angle, natural daylight, on a ceramic plate, appetizing, no text, no watermark",
               "aspect_ratio": "1:1", "resolution": "1K", "output_format": "jpg"}
        req = urllib.request.Request(f"{API}/api/v1/jobs/createTask",
            data=json.dumps({"model": MODEL, "input": inp}).encode(),
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=30).read())
            if r.get("code") == 200 and r.get("data", {}).get("taskId"):
                return r["data"]["taskId"]
        except Exception:
            pass
        return None

    def poll(task):
        try:
            info = json.loads(urllib.request.urlopen(urllib.request.Request(
                f"{API}/api/v1/jobs/recordInfo?taskId={task}",
                headers={"Authorization": "Bearer " + key}), timeout=30).read())
            d = info.get("data", {})
            st = d.get("state")
            if st == "success":
                urls = d.get("response", {}).get("resultUrls") or d.get("resultJson", {}).get("resultUrls") or []
                return "done", urls[0] if urls else None
            if st == "fail":
                return "fail", None
        except Exception:
            pass
        return "pending", None

    # что уже есть
    todo = []
    for r in targets:
        slug = slugify(r["title"])
        photo_url = f"{photo_base}/{slug}.jpg"
        exists = False
        try:
            exists = requests.head(photo_url, timeout=15, allow_redirects=True).status_code == 200
        except requests.RequestException:
            pass
        r["_slug"], r["_photo_url"], r["_exists"] = slug, photo_url, exists
        if not exists:
            todo.append(r)

    print(f"уже есть: {len(targets)-len(todo)}, сгенерить: {len(todo)}", flush=True)
    if dry:
        for r in todo:
            print("[dry]", r["title"], "->", r["_slug"])
        return

    # submit волнами
    jobs = {}  # task -> r
    for r in todo:
        dish_en = prompts.get(r["title"], r["title"])
        t = submit(dish_en)
        if t:
            jobs[t] = r
            print("submit", r["title"], flush=True)
        else:
            print("SUBMIT FAIL", r["title"], flush=True)
        time.sleep(3.5)

    print(f"в работе: {len(jobs)} задач, опрос...", flush=True)
    # poll разом
    results = {}
    pending = dict(jobs)
    for _ in range(120):
        if not pending:
            break
        for t, r in list(pending.items()):
            st, url = poll(t)
            if st == "done":
                results[r["title"]] = url
                del pending[t]
            elif st == "fail":
                del pending[t]
        time.sleep(8)

    print(f"готово: {len(results)}, фейл: {len(pending)}", flush=True)

    # загрузка + patch
    done = 0
    for r in targets:
        if r["_exists"]:
            done += 1
            continue
        url = results.get(r["title"])
        if not url:
            print("НЕТ URL:", r["title"], flush=True)
            continue
        try:
            img = requests.get(url, timeout=60).content
            up = requests.post(f"{supa_url}/storage/v1/object/alina-media/keto/{r['_slug']}.jpg",
                               headers={"Authorization": f"Bearer {supa_key}", "apikey": supa_key,
                                        "x-upsert": "true", "Content-Type": "image/jpeg"}, data=img, timeout=120)
            if up.status_code in (200, 201):
                done += 1
        except Exception as e:
            print("загрузка фейл:", r["title"], e, flush=True)
        # patch file_url
        lid = title_to_lesson.get(r["title"])
        if lid:
            try:
                req = urllib.request.Request(f"{supa_url}/rest/v1/course_lessons?id=eq.{lid}",
                                             data=json.dumps({"file_url": r["_photo_url"]}).encode(), headers=H, method="PATCH")
                urllib.request.urlopen(req, timeout=30).read()
            except Exception:
                pass
    print(f"ИТОГО фото с file_url: {done}/{len(targets)}", flush=True)


if __name__ == "__main__":
    main()
