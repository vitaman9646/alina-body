import os, requests
tok = None
for line in open(os.path.expanduser("~/credentials/telegram.env")):
    line = line.strip()
    if line.startswith("TELEGRAM_BOT_TOKEN="):
        tok = line.split("=", 1)[1].strip()
CHAT = "1066756284"

jobs = [
    ("/home/hermes/alina-body/content/pinterest-perezagruzka-14.csv",
     "pinterest-perezagruzka-14.csv",
     "Пины «Перезагрузка» — ПЕРЕДЕЛАЛ (46 пинов, новый путь pins3 — это чинит «кривые» картинки: Pinterest закэшировал старые битые URL). Доска «Перезагрузка», 4/день, 24.12–04.01. Загрузи через Pinterest Bulk Create Pins."),
    ("/home/hermes/alina-body/content/pinterest-belok.csv",
     "pinterest-belok.csv",
     "Пины курса «Сила белка» — 51 пин (доска «Сила белка», 4/день, 24.12–05.01). Загрузи через Pinterest Bulk Create Pins."),
]
for path, fname, cap in jobs:
    with open(path, "rb") as f:
        r = requests.post(
            f"https://api.telegram.org/bot{tok}/sendDocument",
            data={"chat_id": CHAT, "caption": cap},
            files={"document": (fname, f, "text/csv")},
            timeout=60)
    print(fname, "→", r.status_code, r.json().get("ok"), r.json().get("description", ""))
