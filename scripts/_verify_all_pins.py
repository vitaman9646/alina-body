import csv, urllib.request, concurrent.futures

CSVS = [
    "/home/hermes/alina-body/content/pinterest-perezagruzka-14.csv",
    "/home/hermes/alina-body/content/pinterest-belok.csv",
]

bad = []
total = 0
for csvpath in CSVS:
    rows = list(csv.DictReader(open(csvpath, encoding="utf-8")))
    total += len(rows)

    def check(r):
        url = r["Media URL"]
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
            resp = urllib.request.urlopen(req, timeout=20)
            return (url.split("/")[-1], resp.headers.get("Content-Type", ""))
        except Exception as e:
            return (url.split("/")[-1], f"ERR {e}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for name, ct in ex.map(check, rows):
            if "image" not in ct:
                bad.append((csvpath.split("/")[-1], name, ct))

print(f"проверено пинов: {total}")
print(f"не image: {len(bad)}")
for c, name, ct in bad:
    print("  !!", c, name, "->", ct)
if not bad:
    print("ВСЕ пины отдают image/* ✓")
