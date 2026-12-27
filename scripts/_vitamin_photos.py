import json, os, sys, time, urllib.request
import requests

BASE = "/home/hermes/alina-body"
API = "https://api.kie.ai"
MODEL = "nano-banana-2"
DIR = "vitamin"

# slug -> английское описание блюда (8 шт)
PROMPTS = {
    "oblepihovyy-muss": "creamy sea buckthorn coconut mousse dessert in a glass, bright orange, fresh mint garnish",
    "smorodinovoe-parfe": "blackcurrant oat yogurt parfait layered in a glass, purple berry compote layers",
    "marmelad-shipovnik-mango": "orange mango jelly marmalade squares on a white plate, glossy",
    "lnyanoy-puding": "flaxseed pudding topped with baked apple and red viburnum berries in a bowl, cinnamon dust",
    "hlorofill": "fresh vibrant green leafy smoothie in a tall glass, lime wedge",
    "zelenyy-start": "light green drink in a glass with lime wedge, soft morning light",
    "ivan-chay": "herbal tea in a glass teapot with a cup, dried linden thyme and fireweed herbs",
    "zolotoy-start": "warm water with fresh ginger slices in a glass, lemon, morning light",
}


def load_key():
    for line in open(os.path.expanduser("~/credentials/kie.env")):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            return line.split("=", 1)[1].strip()


def load_supa():
    d = {}
    for line in open(os.path.expanduser("~/credentials/threads.env")):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            d[k] = v.strip()
    return d["SUPABASE_URL"].rstrip("/"), d["SUPABASE_SERVICE_ROLE_KEY"]


def balance(key):
    try:
        return json.loads(urllib.request.urlopen(urllib.request.Request(
            f"{API}/api/v1/chat/credit", headers={"Authorization": "Bearer " + key}),
            timeout=20).read()).get("data")
    except Exception:
        return None


def submit(key, en):
    inp = {"prompt": f"Photoreal food photography of {en}, natural daylight, appetizing, no text, no watermark",
           "aspect_ratio": "1:1", "resolution": "1K", "output_format": "jpg"}
    try:
        req = urllib.request.Request(f"{API}/api/v1/jobs/createTask",
            data=json.dumps({"model": MODEL, "input": inp}).encode(),
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        r = json.loads(urllib.request.urlopen(req, timeout=30).read())
        if r.get("code") == 200 and r.get("data", {}).get("taskId"):
            return r["data"]["taskId"]
    except Exception:
        pass
    return None


def poll(key, task):
    try:
        info = json.loads(urllib.request.urlopen(urllib.request.Request(
            f"{API}/api/v1/jobs/recordInfo?taskId={task}",
            headers={"Authorization": "Bearer " + key}), timeout=30).read())
        d = info.get("data", {})
        st = d.get("state")
        if st == "success":
            urls = d.get("response", {}).get("resultUrls") or d.get("resultJson", {}).get("resultUrls") or []
            return "done", urls[0] if urls else None
        if st == "fail":
            return "fail", None
    except Exception:
        pass
    return "pending", None


def main():
    dry = "--dry-run" in sys.argv
    key = load_key()
    supa_url, supa_key = load_supa()
    photo_base = f"{supa_url}/storage/v1/object/public/alina-media/{DIR}"
    b0 = balance(key)
    print(f"баланс до: {b0}", flush=True)

    slugs = list(PROMPTS.keys())
    todo = []
    for s in slugs:
        url = f"{photo_base}/{s}.jpg"
        exists = False
        try:
            exists = requests.head(url, timeout=15, allow_redirects=True).status_code == 200
        except requests.RequestException:
            pass
        if not exists:
            todo.append(s)
    print(f"уже есть: {len(slugs)-len(todo)}, сгенерить: {len(todo)}", flush=True)
    if dry:
        for s in todo:
            print("[dry]", s, "->", PROMPTS[s])
        return

    jobs = {}
    for s in todo:
        t = submit(key, PROMPTS[s])
        if t:
            jobs[t] = s
        else:
            print("SUBMIT FAIL", s, flush=True)
        time.sleep(3.5)
    print(f"в работе: {len(jobs)}, опрос...", flush=True)

    results = {}
    pending = dict(jobs)
    for _ in range(200):
        if not pending:
            break
        for t, s in list(pending.items()):
            st, url = poll(key, t)
            if st == "done":
                results[s] = url
                del pending[t]
            elif st == "fail":
                del pending[t]
        time.sleep(8)

    print(f"готово: {len(results)}, фейл: {len(pending)}", flush=True)

    done = 0
    for s in slugs:
        url = f"{photo_base}/{s}.jpg"
        exists = False
        try:
            exists = requests.head(url, timeout=15).status_code == 200
        except requests.RequestException:
            pass
        if exists:
            done += 1
            continue
        u = results.get(s)
        if not u:
            print("НЕТ URL:", s, flush=True)
            continue
        try:
            img = requests.get(u, timeout=60).content
            up = requests.post(f"{supa_url}/storage/v1/object/alina-media/{DIR}/{s}.jpg",
                               headers={"Authorization": f"Bearer {supa_key}", "apikey": supa_key,
                                        "x-upsert": "true", "Content-Type": "image/jpeg"},
                               data=img, timeout=120)
            if up.status_code in (200, 201):
                done += 1
        except Exception as e:
            print("загрузка фейл:", s, e, flush=True)

    b1 = balance(key)
    print(f"ИТОГО фото: {done}/{len(slugs)} | баланс после: {b1} (потрачено ~{round((b0 or 0)-(b1 or 0),1)} кр)", flush=True)


if __name__ == "__main__":
    main()
