#!/usr/bin/env python3
"""Browser-источник трендов Threads: читаем залетевшее без логина → переводим
(англ→рус) → адаптируем под нишу → постим в Threads.

Использует Playwright (headless Chromium) — поиск threads.com/search без логина
отдаёт посты с текстом и счётчиками. Берём топ по реакциям, переводим/адаптируем
через DeepSeek, постим через post_matrix.threads_api.

Безопасность: dedup по URL, lockfile, стоп-фильтр, лимит, лог jsonl.

Запуск:
  python3 scripts/threads_trend.py --profile alina --scrape-only   # только сбор
  python3 scripts/threads_trend.py --profile alina --limit 1        # полный цикл
  python3 scripts/threads_trend.py --profile alina --limit 1 --dry-run
"""
import os
import re
import sys
import json
import time
import hashlib
import fcntl
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import post_matrix as pm
from thread_rewriter import hard_hits, truncate500, load_env
from trend_pipeline import find_deepseek_key, log_entry, save_json, load_json  # переиспользуем

BASE = "/home/hermes/alina-body"
PY = "/home/hermes/alina-body/.venv-tts/bin/python"  # интерпретатор с Playwright

# --- Англоязычные запросы под нишу ---
KEYWORDS = {
    "alina": ["fitness", "weight loss", "workout at home", "glute workout",
              "healthy eating", "pilates", "home workout"],
    "vitaliy": ["gym", "strength training", "muscle building", "deadlift",
                "bench press", "progressive overload"],
}

# --- Голоса «переведи англ→рус + адаптируй под нишу» ---
ALINA_TL = (
    "Ты — редактор. Пост ниже на английском. Сделай из него пост для Threads на РУССКОМ, "
    "голосом Алины — тренер по домашним тренировкам и питанию для девушек 18–28, «на ты», тепло. "
    "Переведи СМЫСЛ, не дословно: сохрани ХУК и ИДЕЮ, но слова/зачин/примеры свои, адаптируй под "
    "нашу нишу (домашние тренировки, питание без диет). "
    "Правила: 1) до 500 символов, один абзац, без хэштегов и ссылок; "
    "2) без обещаний результата, без мед-советов и диагнозов, без выдуманных цифр, "
    "без «жиросжигание/детокс», без «натощак», голодного кардио и пропуска завтрака "
    "(не продвигай их — формулируй нейтрально/безопасно: обычный приём пищи и тренировка в комфортное время); "
    "3) выведи ТОЛЬКО готовый пост на русском, без кавычек и пояснений."
)
VITALIY_TL = (
    "Ты — редактор. Пост ниже на английском. Сделай из него пост для Threads на РУССКОМ, "
    "голосом Виталия — сертифицированный фитнес-тренер, качалка и силовые, «на ты», прямо. "
    "Переведи СМЫСЛ, не дословно: сохрани ХУК и ИДЕЮ, слова/зачин/примеры свои, адаптируй под "
    "нашу нишу (силовые, техника, прогрессия). "
    "Правила: 1) до 500 символов, один абзац, без хэштегов и ссылок; "
    "2) без мед-обещаний, без выдуманных цифр результата, без диагнозов, без «натощак» "
    "и голодного кардио (не продвигай тренировку на голодный желудок); "
    "3) выведи ТОЛЬКО готовый пост на русском, без кавычек и пояснений."
)
TL = {"alina": ALINA_TL, "vitaliy": VITALIY_TL}

STATE_FILE = lambda p: os.path.join(BASE, "content", f"threads_trend_state_{p}.json")
LOG_FILE = lambda p: os.path.join(BASE, "content", f"threads_trend_log_{p}.jsonl")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

# Obscura (Rust headless) — CDP-эндпоинт. Держится systemd-сервисом obscura.service.
OBSCURA_CDP = "http://127.0.0.1:9222"

# JS-извлечение карточек: для каждого уникального поста — текст карточки + счётчики
EXTRACT_JS = """
() => {
  const seen = new Set();
  const cards = [];
  const links = [...document.querySelectorAll('a[href*="/post/"]')];
  for (const a of links) {
    const href = (a.href || '').split('?')[0];
    if (seen.has(href)) continue;
    seen.add(href);
    let n = a, card = null;
    for (let i = 0; i < 12 && n.parentElement; i++) {
      n = n.parentElement;
      const t = (n.innerText || '').trim();
      if (t.length > 40) card = n;
    }
    if (!card) continue;
    const txt = card.innerText.trim();
    if (txt.length > 40) cards.push(txt);
  }
  // дедуп по содержимому (вложенные div'ы дублируют innerText)
  return [...new Set(cards)];
}
"""


def scrape(keyword, scrolls=3, per_keyword=20):
    """Собирает сырые карточки из поиска Threads по ключевому слову.

    Браузер — obscura (Rust headless) через CDP, без процесса Chromium.
    Соединение переиспользует запущенный сервер obscura serve (stealth).
    """
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(OBSCURA_CDP)
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(f"https://www.threads.com/search?q={keyword.replace(' ', '%20')}",
                      wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(3000)
            for _ in range(scrolls):
                page.mouse.wheel(0, 2500)
                page.wait_for_timeout(1200)
            raw = page.evaluate(EXTRACT_JS)
        finally:
            try:
                page.close()
            except Exception:
                pass
            try:
                browser.close()
            except Exception:
                pass
    return raw


def parse_card(txt):
    """Разбирает innerText карточки → {username, text, likes, replies}.

    Структура карточки: username\\nдата\\nТЕКСТ\\nлайки\\nреплаи."""
    lines = [l.strip() for l in txt.split("\n") if l.strip()]
    if len(lines) < 3:
        return None
    username = lines[0]
    if len(username) > 25 or " " in username:
        return None  # это не юзернейм, а утёкший текст
    # последние 2 строки — числа (лайки/просмотры); текст — между ними и username
    tail = []
    while lines and re.fullmatch(r"[0-9.,KM]+", lines[-1]):
        tail.insert(0, lines.pop())
    body = lines[1:]
    # отбрасываем строку-дату (вида "11/14/26" или "4d" или "3 hours ago")
    if body and re.search(r"\d", body[0]) and len(body[0]) < 20 and " " not in body[0]:
        body = body[1:]
    text = " ".join(body).strip()
    if len(text) < 15:
        return None
    likes = tail[-2] if len(tail) >= 2 else (tail[0] if tail else 0)
    views = tail[-1] if len(tail) >= 2 else 0
    return {"username": username, "text": text, "likes": parse_num(likes), "views": parse_num(views)}


def parse_num(v):
    if isinstance(v, int):
        return v
    v = str(v).upper().replace(",", ".")
    if v.endswith("K"):
        return int(float(v[:-1]) * 1000)
    if v.endswith("M"):
        return int(float(v[:-1]) * 1_000_000)
    try:
        return int(float(v))
    except ValueError:
        return 0


def collect(profile):
    out = []
    for kw in KEYWORDS[profile]:
        try:
            cards = scrape(kw)
        except Exception as e:
            print(f"  ⚠️ {kw}: {e}")
            continue
        for c in cards:
            p = parse_card(c)
            if p:
                p["keyword"] = kw
                out.append(p)
        print(f"  {kw}: {len([c for c in cards if parse_card(c)])} постов")
        time.sleep(2)
    out.sort(key=lambda p: -p["likes"])
    return out


def is_good(c):
    """Отсев шума: не-латиница, политика, хэштег-помойки."""
    t = c["text"]
    if re.search(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", t):
        return False
    low = t.lower()
    for w in ("trump", "biden", "election", "president", "administration",
              "democrat", "republican", "congress", "elon", "crypto"):
        if w in low:
            return False
    # маркетплейс / самопромо / «залетай ко мне»
    for w in ("for sale", "selling", "price", "pickup", "self-pickup",
              "dm me", "follow me", "subscribe", "link in bio", "check out my",
              "my page", "my channel", "inbox me"):
        if w in low:
            return False
    words = [w for w in t.split() if not w.startswith("#") and not w.startswith("@")]
    if len(words) < 6:
        return False
    return True


def post_threads(profile, text):
    pm.configure(profile)
    tenv = pm.load_env(pm.CREDS_PATH)
    ttok = tenv.get("THREADS_ACCESS_TOKEN")
    tuid = tenv.get("THREADS_USER_ID") or pm.DEFAULT_USER_ID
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
    ap.add_argument("--limit", type=int, default=1)
    ap.add_argument("--scrape-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.scrape_only:
        print(f"=== threads_trend / {args.profile} / только сбор ===")
        for p in collect(args.profile)[:10]:
            print(f"- [{p['keyword']}] {p['username']} ({p['likes']}❤): {p['text'][:120]}")
        return

    lock = open(f"/tmp/threads_trend_{args.profile}.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Другой запуск threads_trend уже работает — выхожу")
        sys.exit(0)

    key = find_deepseek_key()
    if not key:
        print("DEEPSEEK_API_KEY не найден")
        sys.exit(2)

    state = load_json(STATE_FILE(args.profile), {"seen": []})
    seen = set(state.get("seen", []))

    print(f"=== threads_trend / {args.profile} ===")
    posted = 0
    for c in collect(args.profile):
        if posted >= args.limit:
            break
        h = hashlib.sha256((c["text"] + c["username"]).encode()).hexdigest()[:16]
        if h in seen:
            continue
        if not is_good(c):
            seen.add(h)
            continue
        if "#" in c["text"] or "http" in c["text"] or "@" in c["text"]:
            seen.add(h)
            continue
        from thread_rewriter import deepseek_rewrite
        post, err = deepseek_rewrite(c["text"], key, TL[args.profile])
        if err or not post:
            print(f"  ❌ rewrite ({c['username']}): {err}")
            continue
        post = truncate500(post)
        hits = hard_hits(post)
        if hits:
            print(f"  🚫 стоп-слова {hits} — пропуск")
            seen.add(h)
            continue
        print(f"\n--- кандидат ({c['username']}, {c['likes']}❤) ---")
        print(f"src: {c['text'][:140]}")
        print(f"out: {post}")
        if args.dry_run:
            print("[dry-run] постинг не выполнялся")
            seen.add(h)
            continue
        tid, err = post_threads(args.profile, post)
        if err:
            print(f"  ❌ пост: {err}")
            log_entry(args.profile, {"ts": int(time.time()), "status": "ERROR", "error": err, "username": c["username"]})
            continue
        posted += 1
        seen.add(h)
        print(f"  ✅ Пост: {tid}")
        log_entry(args.profile, {"ts": int(time.time()), "status": "OK", "username": c["username"],
                                 "keyword": c["keyword"], "likes": c["likes"], "thread_id": tid, "text": post})

    state["seen"] = list(seen)[-2000:]
    save_json(STATE_FILE(args.profile), state)
    print(f"\nГотово: запощено {posted}.")


if __name__ == "__main__":
    main()
