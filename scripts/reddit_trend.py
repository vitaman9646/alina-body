#!/usr/bin/env python3
"""Reddit-источник трендов: залетевшие посты фитнес-сабов через Arctic Shift.

Источник — публичный архив Arctic Shift (без логина, без API-ключа, без бана).
Берём свежие посты фитнес-сабов, ранжируем по score, переводим англ→рус и
адаптируем в голос Алины/Виталия (TL-промты из threads_trend.py), постим в Threads.

Безопасность: dedup по хэшу исходника, lockfile, стоп-фильтр, лимит за запуск,
лог jsonl, паузы между сабами (Arctic Shift троттлит).

Запуск:
  python3 scripts/reddit_trend.py --profile alina --dry-run
  python3 scripts/reddit_trend.py --profile alina --limit 1
"""
import os
import re
import sys
import json
import time
import hashlib
import fcntl
import argparse
import urllib.request
import urllib.parse
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import post_matrix as pm  # noqa: E402
from trend_pipeline import find_deepseek_key, load_json, save_json, post_threads  # noqa: E402
from thread_rewriter import deepseek_rewrite, hard_hits, truncate500  # noqa: E402
from threads_trend import ALINA_TL, VITALIY_TL  # noqa: E402

BASE = "/home/hermes/alina-body"
AS = "https://arctic-shift.photon-reddit.com/api/posts/search"
TL = {"alina": ALINA_TL, "vitaliy": VITALIY_TL}

# Сабы: Алина — женское ЗОЖ/похудение/фитнес, Виталий — качалка/силовые.
SUBS = {
    "alina": ["xxfitness", "PetiteFitness", "loseit", "weightlossadvice",
              "1500isplenty", "progresspics", "CICO"],
    "vitaliy": ["fitness30plus", "bodyweightfitness", "beginnerfitness",
                "gym", "naturalbodybuilding", "leangains", "homefitness"],
}

STATE_FILE = lambda p: os.path.join(BASE, "content", f"reddit_trend_state_{p}.json")
LOG_FILE = lambda p: os.path.join(BASE, "content", f"reddit_trend_log_{p}.jsonl")

MIN_SCORE = 20      # берём только реально залетевшее
DAYS = 14           # окно свежести
UA = {"User-Agent": "Mozilla/5.0 (alina-body research)"}

# Чувствительные/нецелевые темы в ИСХОДНИКЕ — не берём вообще (РПП, суицид, порно-промо).
BLOCK_RE = re.compile(
    r"anorexia|bulimia|eating disorder|disordered eating|starving|starved|"
    r"purging|binge eating|self.?harm|suicid|kill myself|onlyfans|\bporn\b|nsfw|"
    r"cerebral palsy|\bcancer\b|\bchemo\b|wheelchair|disability|paralysis|amputat|"
    r"\bterminal\b|hospice",
    re.IGNORECASE,
)


def fetch_sub(sub, limit=100):
    after = time.strftime("%Y-%m-%d", time.gmtime(time.time() - DAYS * 86400))
    q = urllib.parse.urlencode({"subreddit": sub, "limit": limit, "after": after,
                                "sort": "desc", "sort_type": "created_utc"})
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(f"{AS}?{q}", headers=UA)
            d = json.loads(urllib.request.urlopen(req, timeout=30).read())
            return d.get("data") or []
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 422:  # Arctic Shift rate-limit — пауза и ретрай
                time.sleep(3 + attempt * 2)
                continue
            raise
        except Exception:
            raise
    raise last


def collect(profile):
    out = []
    for sub in SUBS.get(profile, []):
        try:
            posts = fetch_sub(sub)
        except Exception as e:
            print(f"  ⚠️ r/{sub}: {e}")
            time.sleep(2)
            continue
        n = 0
        for p in posts:
            if p.get("removed_by_category") or p.get("_meta", {}).get("removal_type"):
                continue  # удалён модератором — не берём
            title = (p.get("title") or "").strip()
            selftext = (p.get("selftext") or "").strip()
            if not selftext or len(selftext) < 15:
                continue  # картинка/ссылка без текста — не наш формат
            if BLOCK_RE.search(title + " " + selftext):
                continue  # РПП/суицид/порно — чувствительное, не берём
            score = p.get("score") or 0
            if score < MIN_SCORE:
                continue
            out.append({
                "text": (title + "\n" + selftext).strip(),
                "title": title,
                "score": score,
                "comments": p.get("num_comments") or 0,
                "sub": sub,
                "url": "https://www.reddit.com" + (p.get("permalink") or ""),
            })
            n += 1
        print(f"  r/{sub}: {n} кандидатов")
        time.sleep(1.5)  # Arctic Shift троттлит — вежливый темп
    out.sort(key=lambda p: -p["score"])
    return out


def seen_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def log_entry(profile, entry):
    with open(LOG_FILE(profile), "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="alina", choices=["alina", "vitaliy"])
    ap.add_argument("--limit", type=int, default=1, help="макс. постов за запуск")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    lock = open(f"/tmp/reddit_trend_{args.profile}.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Другой запуск reddit_trend уже работает — выхожу")
        sys.exit(0)

    key = find_deepseek_key()
    if not key:
        print("DEEPSEEK_API_KEY не найден")
        sys.exit(2)

    state = load_json(STATE_FILE(args.profile), {"seen": [], "last_run": 0})
    seen = set(state.get("seen", []))

    print(f"=== reddit_trend / {args.profile} ===")
    candidates = collect(args.profile)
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
        post, err = deepseek_rewrite(c["text"], key, TL[args.profile])
        if err or not post:
            print(f"  ❌ rewrite (r/{c['sub']}): {err}")
            continue
        post = truncate500(post)
        hits = hard_hits(post)
        if hits:
            print(f"  🚫 стоп-слова {hits} — пропуск")
            seen.add(h)
            continue
        print(f"\n--- кандидат (r/{c['sub']}, {c['score']}↑ {c['comments']}💬) ---")
        print(f"src: {c['text'][:180]}")
        print(f"out: {post}")
        if args.dry_run:
            print("[dry-run] постинг не выполнялся")
            seen.add(h)
            continue
        tid, err = post_threads(args.profile, post)
        if err:
            print(f"  ❌ пост: {err}")
            log_entry(args.profile, {"ts": int(time.time()), "status": "ERROR",
                                     "error": err, "sub": c["sub"]})
            continue
        posted += 1
        seen.add(h)
        print(f"  ✅ Пост: {tid}")
        log_entry(args.profile, {"ts": int(time.time()), "status": "OK",
                                 "sub": c["sub"], "score": c["score"],
                                 "thread_id": tid, "text": post})

    state["seen"] = list(seen)[-2000:]
    state["last_run"] = int(time.time())
    save_json(STATE_FILE(args.profile), state)
    print(f"\nГотово: запощено {posted}.")


if __name__ == "__main__":
    main()
