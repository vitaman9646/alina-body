#!/usr/bin/env python3
"""Отправка исходных muscle-map картинок Виталию пачками по 10 (sendMediaGroup + подпись).
Запуск: .venv-tts/bin/python scripts/send_src_images.py [--chat <id>] [--chunk 10] [--dry-run]
"""
import json, os, argparse, requests, time

ROOT = "/home/hermes/alina-body"
SRC_DIR = f"{ROOT}/alina-media/vahva/src"
CHAT_ID = "1066756284"


def env():
    tok = None
    for l in open(os.path.expanduser("~/credentials/telegram.env")):
        l = l.strip()
        if l.startswith("TELEGRAM_BOT_TOKEN="):
            tok = l.split("=", 1)[1].strip()
    return tok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chat", default=CHAT_ID)
    ap.add_argument("--chunk", type=int, default=10)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    tok = env()
    shots = json.load(open(f"{ROOT}/content/shots.json"))
    st = json.load(open(f"{ROOT}/content/src_gen_state.json"))
    done = st["done"]
    ready = [s for s in shots if s["slug"] in done and os.path.exists(f"{SRC_DIR}/{s['slug']}.jpg")]
    print(f"готово к отправке: {len(ready)}", flush=True)

    sent_log = f"{ROOT}/content/src_sent_log.json"
    sent = json.load(open(sent_log)) if os.path.exists(sent_log) else {}
    todo = [s for s in ready if s["slug"] not in sent]

    if a.dry_run:
        print("DRY-RUN: отправил бы", len(todo), "шт:", flush=True)
        for s in todo[:20]:
            print("  ", s["ru"], "->", f"{SRC_DIR}/{s['slug']}.jpg", flush=True)
        return

    chunks = [todo[i:i + a.chunk] for i in range(0, len(todo), a.chunk)]
    print(f"отправляю {len(todo)} шт в {len(chunks)} пачек…", flush=True)

    for ci, chunk in enumerate(chunks):
        media = []
        files = {}
        for i, s in enumerate(chunk):
            key = f"file{i}"
            media.append({"type": "photo", "media": f"attach://{key}",
                          "caption": s["ru"]})
            files[key] = (os.path.basename(f"{SRC_DIR}/{s['slug']}.jpg"),
                          open(f"{SRC_DIR}/{s['slug']}.jpg", "rb"), "image/jpeg")
        try:
            r = requests.post(f"https://api.telegram.org/bot{tok}/sendMediaGroup",
                              data={"chat_id": a.chat, "media": json.dumps(media)}, files=files, timeout=300)
        finally:
            for f in files.values():
                f[1].close()
        if r.status_code == 200:
            for s in chunk:
                sent[s["slug"]] = True
            json.dump(sent, open(sent_log, "w"), ensure_ascii=False, indent=1)
            print(f"  ✓ пачка {ci+1}/{len(chunks)}: {len(chunk)} шт", flush=True)
        else:
            print(f"  ❌ пачка {ci+1}: HTTP {r.status_code} {r.text[:200]}", flush=True)
        time.sleep(2)

    print(f"отправлено: {len(sent)} / {len(ready)}", flush=True)


if __name__ == "__main__":
    main()
