import json, os, sys, time, urllib.request
import requests

BASE = "/home/hermes/alina-body"
API = "https://api.kie.ai"
MODEL = "nano-banana-2"
DIR = "belok"

# slug -> английское описание блюда (51 уникальных)
PROMPTS = {
    "kokteyl-matcha": "green matcha protein smoothie in a tall glass",
    "kokteyl-klubnichka": "strawberry cheesecake protein smoothie in a glass",
    "tykvennyy-kokteyl": "pumpkin spice protein smoothie in a glass topped with seeds",
    "tropicheskiy-kokteyl": "tropical coconut pineapple smoothie in a glass",
    "kunzhutnyy-kokteyl": "green spinach smoothie with sesame in a glass",
    "shokoladnyy-kokteyl": "chocolate berry protein smoothie in a glass",
    "kedrovyy-raf": "sea buckthorn banana protein smoothie in a glass",
    "mindalnoe-moloko": "homemade almond milk in a glass bottle",
    "shot-fistashkovo-konoplyanyy": "green hemp seed protein shot in a small glass",
    "shot-krem-bryule": "creamy egg yolk protein shot in a small glass",
    "shot-shokoladnyy-tryufel": "chocolate cherry protein shot in a small glass",
    "oladi-iz-tvoroga-i-kabachka": "golden zucchini cottage cheese fritters with herbs on a plate",
    "bliny-bez-muki": "thin quinoa pancakes stacked on a plate",
    "bliny-iz-chechevicy": "red lentil pancakes on a plate",
    "indijskie-dosa": "crispy indian dosa crepes folded on a plate",
    "belkovye-krekery": "crispy whole grain crackers on a plate",
    "belkovye-bulochki": "golden gluten-free seeded buns on a wooden board",
    "bulochki-iz-chechevicy": "lentil buns topped with hemp seeds",
    "belkovyy-keks": "beetroot buckwheat loaf cake with prunes sliced",
    "shpinatnye-lepeshki": "green spinach pancakes with melted cheese folded",
    "indijskiy-sup-ragu": "indian lentil rice stew in a bowl with cilantro",
    "tomatnyy-sup": "creamy tomato white bean soup in a bowl",
    "sup-ovoshchnoy": "creamy broccoli spinach soup in a bowl",
    "tykvennyy-sup": "pumpkin cream soup in a bowl",
    "sup-cvetnaya-kapusta": "cauliflower curry soup in a bowl with coconut",
    "fasolevyy-sup-ragu": "red bean soup with ginger and spinach in a bowl",
    "sup-minestrone": "vegetable minestrone soup with lentils in a bowl",
    "salat-svekla-chernosliv": "beetroot salad with prunes and walnuts",
    "salat-chechevichnyy": "lentil salad with tomato and fresh herbs",
    "salat-na-skoruyu-ruku": "arugula salad with roasted peppers and mung beans",
    "teplyy-salat": "warm bean salad with roasted peppers and spinach",
    "bobovyy-boul": "lentil bowl with broccoli and mushrooms",
    "roll-s-humusom": "hummus vegetable wrap cut in half",
    "tykvennaya-ikra": "roasted pumpkin spread dip in a bowl",
    "zapechennaya-tykva": "roasted pumpkin cubes with seeds on spinach",
    "kotleti-iz-chechevicy": "golden lentil patties on a plate",
    "zhivaya-smetana": "creamy sunflower seed sauce in a bowl",
    "farshirovannye-kabachki": "stuffed zucchini boats with rice and cheese",
    "ekspress-boul-laminariya": "quinoa bowl with seaweed and avocado",
    "belkovyy-ratatuy": "ratatouille baked vegetables with white beans",
    "dal-iz-zheltoy-chechevicy": "yellow lentil dal in a bowl",
    "yagodnyy-chia-puding": "berry chia pudding in a glass with mint",
    "belkovyy-brauni": "chocolate brownie squares topped with almonds",
    "mangovyy-puding": "mango coconut pudding in a glass",
    "tykvennyy-puding": "pumpkin chia pudding topped with walnuts",
    "malinovyy-puding": "raspberry yogurt pudding in a glass",
    "konsome-iz-indeyki": "turkey broth soup with mushrooms in a cup",
    "myasnoy-muss-iz-krolchatiny": "rabbit meat pate mousse with baked apple",
    "salat-s-kalmarami": "squid salad with roasted peppers and avocado",
    "omlet-s-kuricey": "chicken spinach omelet on a plate",
    "zapechennaya-skumbriya": "baked mackerel with lemon and herbs",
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
