#!/usr/bin/env python3
"""Шлёт сгенерированные фото упражнений Виталию на аппрув (медиа-группы по 2 фото).

Файлы шлются multipart (локально), а НЕ по URL — Supabase за Cloudflare,
Telegram не тянет URL (WEBPAGE_CURL_FAILED).

Запуск: python3 scripts/send_exercise_approval.py [--count 10]
"""
import json, os, sys, argparse, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_exercise_batch import build_exercise_list

ROOT = "/home/hermes/alina-body"
STATE_FILE = f"{ROOT}/content/exercise_photos_state.json"

env = {}
for line in open(os.path.expanduser("~/credentials/telegram.env")):
    line = line.strip()
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

TOKEN = env["TELEGRAM_BOT_TOKEN"]
CHAT = int(env.get("VITALIY_CHAT_ID", "1066756284"))


def send_group(rec, idx, total):
    files = {}
    media = []
    for i, label in enumerate(["start", "dead"]):
        path = rec[label]["local"]
        key = f"photo{i}"
        files[key] = (f"{key}.jpg", open(path, "rb"), "image/jpeg")
        cap = (f"{idx}. {rec['ru']}\n1 — старт · 2 — мёртвая точка\n({rec.get('target','')})"
               if i == 0 else "")
        media.append({"type": "photo", "media": f"attach://{key}", "caption": cap})
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMediaGroup",
                          data={"chat_id": CHAT, "media": json.dumps(media)},
                          files=files, timeout=120)
        j = r.json()
        if j.get("ok"):
            print(f"[{idx}/{total}] ✓ {rec['ru'][:36]}")
        else:
            print(f"[{idx}/{total}] ✗ {rec['ru'][:36]}: {j.get('description')}")
    except Exception as e:
        print(f"[{idx}/{total}] ✗ {rec['ru'][:36]}: {e}")
    finally:
        for f in files.values():
            f[1].close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=10)
    args = ap.parse_args()

    state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    exercises = build_exercise_list()
    batch = exercises[:args.count]

    sent = skipped = 0
    for i, ex in enumerate(batch, 1):
        rec = state.get(ex["slug"])
        if not rec or not rec.get("done"):
            skipped += 1
            continue
        rec = dict(rec, target=ex.get("target", ""))
        send_group(rec, i, len(batch))
        sent += 1
        import time; time.sleep(1)

    print(f"\nотправлено групп: {sent}, пропущено: {skipped}")


if __name__ == "__main__":
    main()
