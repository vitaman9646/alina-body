import json, os, sys, time, urllib.request
import requests

BASE = "/home/hermes/alina-body"
API = "https://api.kie.ai"
MODEL = "nano-banana-2"
DIR = "detox"

# slug -> английское описание блюда (46 уникальных)
PROMPTS = {
 "nezhnye-rikottniki-s-yagodnym-sousom": "cottage cheese syrniki with berry sauce",
 "sochnyy-kurinyy-boul-s-risom-i-ovoschami": "chicken rice bowl with fresh vegetables",
 "belaya-ryba-s-vozdushnym-pyure-i-brokkoli": "white fish fillet with creamy mashed potatoes and broccoli",
 "yabloko-s-hrustyaschim-mindalem": "apple slices with almonds",
 "bananovyy-kefirnyy-krem": "banana kefir smoothie cream in a glass",
 "sochnaya-grusha-s-gretskim-orehom": "pear slices with walnuts",
 "yagodnyy-yogurtovyy-desert": "layered berry yogurt parfait in a glass",
 "shpinatnyy-omlet-rulet-s-syrom-i-tomatami": "spinach omelet roll with cream cheese and cherry tomatoes",
 "slivochnyy-sup-s-indeykoy-i-shampinonami": "creamy turkey and mushroom soup",
 "kurinye-medalony-pod-motsarelloy-s-tsukini": "baked chicken medallions with melted mozzarella and zucchini",
 "shokoladnyy-tvorozhnyy-muss-s-malinoy": "chocolate cottage cheese mousse with raspberries",
 "grusha-s-mindalem": "pear slices with almonds",
 "klubnichnyy-yogurtovyy-krem": "strawberry yogurt cream parfait",
 "yabloko-s-koritsey-i-gretskimi-orehami": "apple slices with cinnamon and walnuts",
 "nezhnaya-tvorozhno-yablochnaya-zapekanka": "cottage cheese apple casserole",
 "pasta-s-indeykoy-v-slivochno-tomatnom-souse": "pasta with turkey in creamy tomato sauce",
 "sochnyy-salat-s-kuritsey-yaytsom-i-yogurtovoy-zapravkoy": "chicken salad with egg and yogurt dressing",
 "klubnichnyy-desert-s-shokoladnoy-kroshkoy": "strawberry yogurt dessert with chocolate shavings",
 "apelsin-s-hrustyaschim-mindalem": "orange segments with almonds",
 "bananovyy-yogurtovyy-desert-s-arahisovoy-pastoy": "banana yogurt dessert with peanut butter swirl",
 "sochnaya-grusha-s-temnym-shokoladom": "pear slices with dark chocolate shavings",
 "bananovo-tvorozhnaya-zapekanka-s-yagodami": "banana cottage cheese casserole with berries",
 "sochnaya-indeyka-s-grechkoy-i-shampinonami": "turkey with buckwheat and mushrooms",
 "belkovyy-salat-s-tuntsom-yaytsom-i-ovoschami": "tuna salad with egg and fresh vegetables",
 "kivi-s-grecheskim-yogurtom": "kiwi with greek yogurt",
 "persikovyy-yogurtovyy-desert": "layered peach yogurt dessert",
 "hrustyaschie-syrnye-konvertiki-s-tvorogom-i-zelenyu": "crispy lavash pockets with cottage cheese and herbs",
 "sochnaya-kuritsa-s-bulgurom-v-tomatnom-souse": "chicken with bulgur in tomato sauce",
 "nezhnyy-salat-s-krevetkami-yaytsom-i-ovoschami": "shrimp salad with egg and vegetables",
 "malinovyy-yogurtovyy-desert-s-shokoladom": "raspberry yogurt dessert with chocolate shavings",
 "yabloko-s-arahisovoy-pastoy": "apple slices with peanut butter",
 "bananovyy-tvorozhnyy-krem": "banana cottage cheese cream",
 "nezhnaya-pshennaya-kasha-s-tykvoy-i-tvorogom": "millet porridge with pumpkin and cottage cheese",
 "tomlenaya-govyadina-s-kartofelem-i-struchkovoy-fasolyu": "braised beef with potatoes and green beans",
 "svezhiy-salat-s-kalmarom-avokado-i-ovoschami": "squid salad with avocado and vegetables",
 "chernichnyy-krem-s-rikottoy": "blueberry ricotta cream",
 "mandariny-s-fistashkami": "mandarin segments with pistachios",
 "persik-s-nezhnym-tvorozhnym-kremom": "peach with cottage cheese cream",
 "vinograd-s-syrom": "grapes with cheese cubes",
 "nezhnyy-ovsyanoblin-s-syrom-vetchinoy-i-ovoschami": "oat pancake with cheese ham and vegetables",
 "sochnye-kurinye-tefteli-s-risom-v-tomatnom-souse": "chicken meatballs with rice in tomato sauce",
 "svezhiy-salat-s-indeykoy-fetoy-i-ovoschami": "turkey salad with feta and vegetables",
 "yogurtovyy-desert-s-mango-i-kokosom": "mango yogurt dessert with coconut flakes",
 "yabloko-s-keshyu": "apple slices with cashews",
 "shokoladno-bananovyy-yogurtovyy-krem": "chocolate banana yogurt cream",
 "kivi-s-gretskimi-orehami": "kiwi slices with walnuts",
}
# урок-дубль -> канонический slug
DUP = {
 "grusha-s-mindalem-2": "grusha-s-mindalem",
 "yabloko-s-mindalem": "yabloko-s-hrustyaschim-mindalem",
 "grusha-s-gretskimi-orehami": "sochnaya-grusha-s-gretskim-orehom",
}

def load_key():
    for line in open(os.path.expanduser("~/credentials/kie.env")):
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
    inp = {"prompt": f"Photoreal food photography of {en}, top-down angle, natural daylight, on a ceramic plate, appetizing, no text, no watermark",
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

    # submit волнами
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
    for _ in range(150):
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
    # сохранить dup-карту
    json.dump(DUP, open(f"{BASE}/content/detox/dup-map.json", "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
