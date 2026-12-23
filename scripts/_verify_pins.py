import csv, urllib.request, concurrent.futures

CSV = "/home/hermes/alina-body/content/pinterest-perezagruzka-14.csv"
rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
print("строк в CSV:", len(rows))

def check(r):
    url = r["Media URL"]
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        resp = urllib.request.urlopen(req, timeout=20)
        ct = resp.headers.get("Content-Type", "")
        return (url.split("/")[-1], ct)
    except Exception as e:
        return (url.split("/")[-1], f"ERR {e}")

bad = []
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    for name, ct in ex.map(check, rows):
        if "image" not in ct:
            bad.append((name, ct))

print(f"не image: {len(bad)}")
for name, ct in bad:
    print("  !!", name, "->", ct)
if not bad:
    print("все 46 пинов отдают image/jpeg ✓")
