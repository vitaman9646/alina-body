import json, os, urllib.request
SB_URL = SB_KEY = None
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if line.startswith("SUPABASE_URL="):
        SB_URL = line.split("=", 1)[1].strip()
    if line.startswith("SUPABASE_SERVICE_ROLE_KEY="):
        SB_KEY = line.split("=", 1)[1].strip()
req = urllib.request.Request(
    f"{SB_URL}/rest/v1/course_purchases?select=*&order=created_at.desc",
    headers={"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY})
d = json.loads(urllib.request.urlopen(req, timeout=30).read())
print("всего записей:", len(d))
paid = [p for p in d if p.get("status") == "paid"]
print("оплаченных (paid):", len(paid))
for p in d:
    print(p.get("created_at", "")[:19], "|", p.get("status"), "|",
          p.get("amount"), p.get("currency", ""), "|",
          "course", str(p.get("course_id"))[:8], "|", "user", str(p.get("user_id"))[:8])
