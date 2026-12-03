#!/usr/bin/env python3
"""Анонс курса «Свежее лицо» в канал @alinabodyfree (обложка + текст + ссылка)."""
import os, json, urllib.request, urllib.parse

env = {}
for line in open(os.path.expanduser("~/credentials/telegram.env")):
    line = line.strip()
    if line and "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
TOKEN = env["TELEGRAM_BOT_TOKEN"]
CHAT = env["TELEGRAM_CHANNEL_ID"]

CAPTION = (
    "Сделала курс, о котором вы спрашивали чаще всего — про утреннюю отёчность 🌸\n\n"
    "«Свежее лицо» — 5 ежедневных привычек, чтобы просыпаться с лёгким, отдохнувшим лицом. "
    "Без диет и запретов: вода, питание, сон и уход, разложенные по шагам.\n\n"
    "Внутри 14 уроков:\n"
    "— как пить, чтобы не было припухлости\n"
    "— что убрать из вечернего ужина\n"
    "— подушка и поза, которые решают половину вопроса\n"
    "— какие активы в косметике работают и как их наносить\n\n"
    "Доступ навсегда. Программа и подробности — по ссылке 👇\n"
    "https://alina-body.fitness/course/svezhee-litso"
)

COVER = "/home/hermes/alina-body/alina-media/antiotek/cover-2k.jpg"

boundary = "----alina" + os.urandom(4).hex()
body = []
body.append(f"--{boundary}\r\n".encode())
body.append(f'Content-Disposition: form-data; name="chat_id"\r\n\r\n'.encode())
body.append(CHAT.encode())
body.append(b"\r\n")
body.append(f"--{boundary}\r\n".encode())
body.append(f'Content-Disposition: form-data; name="caption"\r\n\r\n'.encode())
body.append(CAPTION.encode("utf-8"))
body.append(b"\r\n")
body.append(f"--{boundary}\r\n".encode())
body.append(f'Content-Disposition: form-data; name="photo"; filename="cover.jpg"\r\n'.encode())
body.append(b"Content-Type: image/jpeg\r\n\r\n")
body.append(open(COVER, "rb").read())
body.append(b"\r\n")
body.append(f"--{boundary}--\r\n".encode())

req = urllib.request.Request(
    f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
    data=b"".join(body),
    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
)
resp = json.loads(urllib.request.urlopen(req, timeout=120).read())
print("ok:", resp.get("ok"), "| message_id:", resp.get("result", {}).get("message_id"),
      "| chat:", resp.get("result", {}).get("chat", {}).get("username"))
