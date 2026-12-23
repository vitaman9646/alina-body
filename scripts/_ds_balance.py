import json, os, urllib.request
key = None
for line in open(os.path.expanduser("~/.hermes/.env")):
    line = line.strip()
    if line.startswith("DEEPSEEK_API_KEY="):
        key = line.split("=", 1)[1].strip()
req = urllib.request.Request("https://api.deepseek.com/user/balance",
                             headers={"Authorization": "Bearer " + key})
d = json.loads(urllib.request.urlopen(req, timeout=20).read())
for b in d.get("balance_infos", []):
    print(b.get("currency"), "=", b.get("total_balance"))
