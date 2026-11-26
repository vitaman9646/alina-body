#!/usr/bin/env python3
"""Отправка 5 чистовых muscle-map иллюстраций (без надписей)."""
import requests, json

ROOT = "/home/hermes/alina-body"
res = json.load(open(f"{ROOT}/content/first5_clean.json"))

ORDER = [
    ("supported-front-knee-raise", "Подъём колена стоя"),
    ("supported-side-leg-raise", "Отведение ноги в сторону"),
    ("supported-bent-over-leg-raise", "Отведение ноги в наклоне"),
    ("supported-donkey-kick", "Ослиный пинок"),
    ("beginner-jackknife", "Джекнайф"),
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

for i, (slug, title) in enumerate(ORDER, 1):
    path = res[slug]
    with open(path, "rb") as f:
        r = requests.post(f"{BASE}/sendPhoto", data={"chat_id": CHAT, "caption": f"{i}. {title}"},
                          files={"photo": (path.split("/")[-1], f, "image/jpeg")}, timeout=120)
    print(i, slug, r.json().get("ok"))
print("ГОТОВО")
