import json, os, urllib.request
SB_URL = SB_KEY = None
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if line.startswith("SUPABASE_URL="):
        SB_URL = line.split("=", 1)[1].strip()
    if line.startswith("SUPABASE_SERVICE_ROLE_KEY="):
        SB_KEY = line.split("=", 1)[1].strip()

def get(url):
    req = urllib.request.Request(url, headers={"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())

all_users = []
page = 1
while True:
    us = get(f"{SB_URL}/auth/v1/admin/users?per_page=100&page={page}")
    us = us.get("users", us)
    if not us:
        break
    all_users.extend(us)
    if len(us) < 100:
        break
    page += 1

print("всего пользователей:", len(all_users))
for u in sorted(all_users, key=lambda x: x.get("created_at", "")):
    print(u.get("created_at", "")[:19], "|", "confirmed" if u.get("email_confirmed_at") else "НЕ подтверждён", "|", u.get("email"))
