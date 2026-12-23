import os, requests
tok = None
for line in open(os.path.expanduser("~/credentials/telegram.env")):
    line = line.strip()
    if line.startswith("TELEGRAM_BOT_TOKEN="):
        tok = line.split("=", 1)[1].strip()
CHAT = "1066756284"  # DM Виталия
CSV = "/home/hermes/alina-body/content/pinterest-perezagruzka-14.csv"
with open(CSV, "rb") as f:
    r = requests.post(
        f"https://api.telegram.org/bot{tok}/sendDocument",
        data={"chat_id": CHAT, "caption": "Пины курса «Перезагрузка» — 46 пинов (доска «Перезагрузка», 4/день, 24.12–04.01). Загрузи через Pinterest Bulk Create Pins."},
        files={"document": ("pinterest-perezagruzka-14.csv", f, "text/csv")},
        timeout=60)
print(r.status_code, r.json().get("ok"), r.json().get("description", ""))
