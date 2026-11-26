#!/usr/bin/env python3
"""Отправка 5 пар (старт + пик с аннотациями) в DM Виталия."""
import requests, json

ROOT = "/home/hermes/alina-body"
res = json.load(open(f"{ROOT}/content/first5_pairs.json"))

ORDER = [
    ("supported-front-knee-raise", "Подъём колена стоя"),
    ("supported-side-leg-raise", "Отведение ноги в сторону"),
    ("supported-bent-over-leg-raise", "Отведение ноги в наклоне"),
    ("supported-donkey-kick", "Ослиный пинок"),
    ("beginner-jackknife", "Джекнайф (складка)"),
]

env = {}
for line in open("/home/hermes/credentials/telegram.env"):
    line = line.strip()
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
TOKEN = env["TELEGRAM_BOT_TOKEN"]
CHAT = int(env.get("VITALIY_CHAT_ID", "1066756284"))
BASE = f"https://api.telegram.org/bot{TOKEN}"


def send(path, caption):
    with open(path, "rb") as f:
        r = requests.post(f"{BASE}/sendPhoto", data={"chat_id": CHAT, "caption": caption},
                          files={"photo": (path.split("/")[-1], f, "image/jpeg")}, timeout=120)
    return r.json().get("ok")


for i, (slug, title) in enumerate(ORDER, 1):
    start = res["starts"][slug]
    annot = res["annot"][slug]
    send(start, f"{i}. {title} — ИСХОДНОЕ положение")
    send(annot, f"{i}. {title} — ПИК, рабочие мышцы")
    print("sent", i, slug)
print("ГОТОВО")
