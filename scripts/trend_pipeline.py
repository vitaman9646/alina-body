#!/usr/bin/env python3
"""Тренд-пайплайн: берём залетевшее в нише → уникализируем → постим в Threads.

Источник (текущий): публичные TG-каналы ниши через веб-превью t.me/s/<channel>.
Это публичная страница — без логина, без API-ключа, без бана (рид-онли).
Берём свежие посты каналов, ранжируем по просмотрам, переписываем в голос
Алины/Виталия (идея+хук сохраняются, формулировки СВОИ) и постим.

Второй источник (планируется): залетевшие ветки Threads через браузер —
добавится сюда же отдельным режимом --source threads.

Безопасность: dedup по хэшу исходника, lockfile, стоп-фильтр, лимит постов
за запуск, лог jsonl. Никакого дословного копирования (правило уникализации).

Запуск:
  python3 scripts/trend_pipeline.py --profile alina --dry-run
  python3 scripts/trend_pipeline.py --profile alina --limit 1
"""
import os
import re
import sys
import json
import time
import html
import hashlib
import fcntl
import argparse
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import post_matrix as pm
from thread_rewriter import deepseek_rewrite, hard_hits, truncate500, load_env

BASE = "/home/hermes/alina-body"

# --- Стартовый список каналов ниши (юзернеймы, без @ и без t.me/). ---
# Алина: женское ЗОЖ / ПП / похудение / тренировки дома / растяжка / йога.
# Виталий: качалка / силовые / теория тренировок.
# Список растёт — дополняй новыми юзернеймами.
CHANNELS = {
    "alina": [
        "pptonya",                 # ПП рецепты
        "PRAVILNOE_PITANIE7",      # правильное питание
        "katerina_dietolog",       # диетолог, питание
        "goodiets",                # питание/диеты
        "pohudeniye_dieta",        # похудение/диета
        "fitnes_trenirovka",       # фитнес-тренировки
        "kolsanovafitnes",         # фитнес
        "mashablinovafit",         # фитнес
        "tanya_healthy",           # тренер, ЗОЖ
        "Dobromil_yourfit",        # фитнес
        "medvedeva_zozh",          # ЗОЖ
        "ketotg",                  # кето (прямо в нашу тему)
        "hochu_shpagat",           # растяжка
        "StretchLab",              # растяжка
        "vivoyoga_larisa",         # йога
        "happywellness",           # wellness
        "tghealthylifestyle",      # ЗОЖ
        "krasotaisgood",           # красота/здоровье
    ],
    "vitaliy": [
        "Max_anti_trainer",        # качалка/силовые
        "sportsmens1",             # спорт
        "bulletfitness",           # фитнес/силовые
        "fiztransform",            # трансформация тела
        "TrenerBrin",              # тренер
    ],
}

# --- Голоса «перепиши на ту же тему своими словами» (уникализация в нише) ---
ALINA_SAME = (
    "Ты — Алина, тренер по домашним тренировкам и питанию для девушек 18–28. "
    "Возьми ИДЕЮ и ХУК поста ниже и напиши СВОЙ пост на ту же тему, своими словами, "
    "голосом Алины («на ты», тепло, без мата, без «братан/бро/жиза/го», без упоминания ИИ). "
    "Не копируй формулировки исходника: перескажи смысл заново, поменяй зачин, структуру и примеры. "
    "Правила: 1) один пост до 500 символов, один абзац, без хэштегов и ссылок; "
    "2) без обещаний результата, без медицинских советов и диагнозов, без выдуманных цифр, "
    "без «жиросжигание/детокс/волшебная таблетка»; "
    "3) выведи ТОЛЬКО готовый пост, без кавычек, пояснений и заголовков."
)
VITALIY_SAME = (
    "Ты — Виталий, сертифицированный фитнес-тренер, мужской голос, «на ты», прямой, качалка и силовые. "
    "Возьми ИДЕЮ и ХУК поста ниже и напиши СВОЙ пост на ту же тему, своими словами, голосом Виталия. "
    "Не копируй формулировки исходника: перескажи смысл заново, поменяй зачин и структуру. "
    "Правила: 1) один пост до 500 символов, один абзац, без хэштегов и ссылок; "
    "2) без мед-обещаний, без выдуманных цифр результата, без диагнозов; "
    "3) выведи ТОЛЬКО готовый пост, без кавычек, пояснений и заголовков."
)
SAME = {"alina": ALINA_SAME, "vitaliy": VITALIY_SAME}

STATE_FILE = lambda p: os.path.join(BASE, "content", f"trend_state_{p}.json")
LOG_FILE = lambda p: os.path.join(BASE, "content", f"trend_log_{p}.jsonl")

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def find_deepseek_key():
    for p in ["~/.hermes/.env", "~/.hermes/profiles/writer/.env", "~/.hermes/profiles/builder/.env"]:
        fp = os.path.expanduser(p)
        if os.path.exists(fp):
            e = load_env(fp)
            if e.get("DEEPSEEK_API_KEY"):
                return e["DEEPSEEK_API_KEY"]
    return None


def load_json(path, default):
    try:
        return json.load(open(path))
    except (OSError, json.JSONDecodeError):
        return default


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def log_entry(profile, entry):
    with open(LOG_FILE(profile), "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def strip_tags(s):
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</p>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()


def parse_views(v):
    """'1.2K' → 1200, '85.3K' → 85300, '123' → 123, '1M' → 1e6."""
    v = (v or "").strip().upper().replace(",", ".")
    if not v:
        return 0
    mult = 1
    if v.endswith("K"):
        mult, v = 1000, v[:-1]
    elif v.endswith("M"):
        mult, v = 1_000_000, v[:-1]
    try:
        return int(float(v) * mult)
    except ValueError:
        return 0


def fetch_channel(username):
    """Скачивает веб-превью канала и возвращает [{text, views, channel}]."""
    url = f"https://t.me/s/{username}"
    try:
        req = urllib.request.Request(url, headers=UA)
        raw = urllib.request.urlopen(req, timeout=12).read().decode("utf-8", "ignore")
    except Exception as e:
        return [], f"fetch: {e}"

    posts = []
    # каждый пост = блок .tgme_widget_message_wrap … до следующего wrap
    blocks = re.split(r'<div class="tgme_widget_message_wrap', raw)[1:]
    for b in blocks:
        mtext = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', b, re.S)
        if not mtext:
            continue
        text = strip_tags(mtext.group(1))
        if not text or len(text) < 15:
            continue
        mviews = re.search(r'class="tgme_widget_message_views">([\d.KM]+)', b)
        views = parse_views(mviews.group(1)) if mviews else 0
        posts.append({"text": text, "views": views, "channel": username})
    return posts, None


def collect_candidates(profile):
    """Собирает свежие посты из каналов профиля, ранжирует по просмотрам."""
    out = []
    for ch in CHANNELS.get(profile, []):
        posts, err = fetch_channel(ch)
        if err:
            print(f"  ⚠️ {ch}: {err}")
            continue
        out.extend(posts)
        print(f"  {ch}: {len(posts)} постов")
        time.sleep(1)  # вежливый темп между каналами
    out.sort(key=lambda p: -p["views"])
    return out


def seen_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def post_threads(profile, text):
    pm.configure(profile)
    tenv = pm.load_env(pm.CREDS_PATH)
    ttok = tenv.get("THREADS_ACCESS_TOKEN")
    tuid = tenv.get("THREADS_USER_ID") or pm.DEFAULT_USER_ID
    if not ttok:
        return None, "нет THREADS_ACCESS_TOKEN"
    resp, err = pm.threads_api(ttok, f"{tuid}/threads", media_type="TEXT", text=text)
    if err:
        return None, f"контейнер: {err}"
    cid = resp.get("id")
    time.sleep(8)
    resp, err = pm.threads_api(ttok, f"{tuid}/threads_publish", creation_id=cid)
    if err:
        return None, f"публикация: {err}"
    return resp.get("id"), None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="alina", choices=["alina", "vitaliy"])
    ap.add_argument("--limit", type=int, default=2, help="макс. постов за запуск")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    lock = open(f"/tmp/trend_pipeline_{args.profile}.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Другой запуск trend_pipeline уже работает — выхожу")
        sys.exit(0)

    key = find_deepseek_key()
    if not key:
        print("DEEPSEEK_API_KEY не найден")
        sys.exit(2)

    state = load_json(STATE_FILE(args.profile), {"seen": [], "last_run": 0})
    seen = set(state.get("seen", []))

    print(f"=== trend_pipeline / {args.profile} ===")
    candidates = collect_candidates(args.profile)
    if not candidates:
        print("  Кандидатов нет.")
        return

    posted = 0
    for c in candidates:
        if posted >= args.limit:
            break
        h = seen_hash(c["text"])
        if h in seen:
            continue
        # лёгкий фильтр мусора: ссылки/спам/слишком длинный исходник
        if "t.me/" in c["text"] or "@" in c["text"]:
            seen.add(h)
            continue
        post, err = deepseek_rewrite(c["text"], key, SAME[args.profile])
        if err or not post:
            print(f"  ❌ rewrite ({c['channel']}): {err}")
            continue
        post = truncate500(post)
        hits = hard_hits(post)
        if hits:
            print(f"  🚫 стоп-слова {hits} — пропуск")
            seen.add(h)
            continue
        print(f"\n--- кандидат ({c['channel']}, views={c['views']}) ---")
        print(f"src: {c['text'][:150]}")
        print(f"out: {post}")
        if args.dry_run:
            print("[dry-run] постинг не выполнялся")
            seen.add(h)
            continue
        tid, err = post_threads(args.profile, post)
        if err:
            print(f"  ❌ пост: {err}")
            log_entry(args.profile, {"ts": int(time.time()), "status": "ERROR",
                                     "error": err, "channel": c["channel"]})
            continue
        posted += 1
        seen.add(h)
        print(f"  ✅ Пост: {tid}")
        log_entry(args.profile, {"ts": int(time.time()), "status": "OK",
                                 "channel": c["channel"], "views": c["views"],
                                 "thread_id": tid, "text": post})

    # ограничиваем хранимый seen (последние 2000)
    state["seen"] = list(seen)[-2000:]
    state["last_run"] = int(time.time())
    save_json(STATE_FILE(args.profile), state)
    print(f"\nГотово: запощено {posted}, кандидатов обработано.")


if __name__ == "__main__":
    main()
