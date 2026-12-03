#!/usr/bin/env python3
"""Генерация иллюстраций курса «Свежее лицо» (flat + cartoon) + Pillow-схема.

- flat: flux-3/klein-text-to-image (1.6 кр), aspect 1:1
- cartoon: nano-banana-2-lite (4 кр), reference = alina-media/cartoon/lite-master.jpg
- Pillow: шкала цвета мочи (0 кр)
Загружает всё в Supabase alina-media/svezhee-litso/ и пишет mapping lesson-slug -> URL.
"""
import os, io, json, time, urllib.request, urllib.parse

SB_URL = SB_KEY = KIE_KEY = None
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if line.startswith("SUPABASE_URL="): SB_URL = line.split("=", 1)[1].strip()
    if line.startswith("SUPABASE_SERVICE_ROLE_KEY="): SB_KEY = line.split("=", 1)[1].strip()
for line in open(os.path.expanduser("~/credentials/kie.env")):
    line = line.strip()
    if "=" in line and not line.startswith("#"): KIE_KEY = line.split("=", 1)[1].strip()

API = "https://api.kie.ai"
PUB = f"{SB_URL}/storage/v1/object/public/alina-media/svezhee-litso"
CART_MASTER_URL = f"{SB_URL}/storage/v1/object/public/alina-media/cartoon/lite-master.jpg"

def kie_get(url):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + KIE_KEY})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())

def kie_post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + KIE_KEY, "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())

def sb_upload(path, data, content_type):
    url = f"{SB_URL}/storage/v1/object/{path}"
    req = urllib.request.Request(url, data=data, method="POST",
        headers={"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY,
                 "Content-Type": content_type, "x-upsert": "true"})
    return urllib.request.urlopen(req, timeout=60).status

def upload_local_file(local, remote_name):
    data = open(local, "rb").read()
    sb_upload(f"alina-media/svezhee-litso/{remote_name}", data, "image/jpeg")
    return f"{PUB}/{remote_name}"

# --- залить cartoon master в Supabase (если ещё нет) ---
def ensure_cart_master():
    local = "/home/hermes/alina-body/alina-media/cartoon/lite-master.jpg"
    if not os.path.exists(local):
        raise SystemExit("нет lite-master.jpg")
    data = open(local, "rb").read()
    sb_upload("alina-media/cartoon/lite-master.jpg", data, "image/jpeg")
    print("cartoon master uploaded:", CART_MASTER_URL)

# --- список шотов: (slug, model, aspect, input) ---
def flat(prompt):
    return ("flux-3/klein-text-to-image", "1:1", {"prompt": prompt, "aspect_ratio": "1:1"})

def cartoon(prompt):
    return ("nano-banana-2-lite", "3:4", {"prompt": prompt, "aspect_ratio": "3:4",
                                          "image_input": [CART_MASTER_URL]})

SHOTS = [
    ("face-otek", *flat("Flat vector illustration of a woman's face in profile with soft flowing lines and a fresh glowing look, before and after subtle contrast, clean minimal line art, soft pastel palette, no text")),
    ("kogda-k-vrachu", *flat("Flat vector illustration of a clipboard with a checklist and a stethoscope, gentle medical care theme, clean minimal line art, soft pastel palette, no text")),
    ("stakan-vody", *flat("Flat vector illustration of a clear glass of warm water with gentle steam on a bedside table in soft morning light, clean minimal line art, soft pastel palette, no text")),
    ("skrytaya-sol", *flat("Flat vector illustration of hidden salt in food: a soy sauce bottle, a jar of pickles and a sausage, with a small crossed-out salt shaker, clean minimal line art, soft pastel palette, no text")),
    ("kaliy-zelen", *flat("Flat vector illustration of potassium-rich foods: fresh parsley and spinach, half an avocado and dried apricots, clean minimal line art, soft pastel palette, no text")),
    ("podushka-sheya", *flat("Flat vector illustration of a pillow with a head and neck aligned in a straight line, side view showing correct spine alignment, clean minimal line art, soft pastel palette, no text")),
    ("kosmetika-aktivy", *flat("Flat vector illustration of skincare serum bottles with a dropper and a green leaf, soft morning light, clean minimal line art, soft pastel palette, no text")),
    ("vecherny-uzhin", *flat("Flat vector illustration of a light evening dinner plate with steamed fish and green vegetables, small moon above, clean minimal line art, soft pastel palette, no text")),
    ("rezhim-vody", *flat("Flat vector illustration of a clock split into day and night halves next to a glass of water, clean minimal line art, soft pastel palette, no text")),
    ("zeleny-chay", *flat("Flat vector illustration of a cup of green tea with cotton pads and loose green tea leaves, spa, clean minimal line art, soft pastel palette, no text")),
    ("poza-sna", *cartoon("Cartoon girl sleeping on her back in bed with a peaceful face, flat vector illustration, consistent cute rounded character, clean minimal line art, soft pastel palette, no text")),
    ("massazh-litsa", *cartoon("Cartoon girl gently pressing her face with fingertips, soft arrows from face center down the neck to the collarbones, flat vector illustration, clean minimal line art, soft pastel palette, no text")),
    ("ritual-v-posteli", *cartoon("Cartoon girl lying in bed with legs slightly elevated on a pillow, hands relaxed on belly, calm face, flat vector illustration, clean minimal line art, soft pastel palette, no text")),
]

def main():
    ensure_cart_master()
    print("balance before:", kie_get(f"{API}/api/v1/chat/credit").get("data"))

    tasks = {}  # slug -> taskId
    for slug, model, aspect, inp in SHOTS:
        r = kie_post(f"{API}/api/v1/jobs/createTask", {"model": model, "input": inp})
        if r.get("code") != 200:
            print(f"  !! {slug}: {json.dumps(r)[:200]}")
            continue
        tasks[slug] = r["data"]["taskId"]
        time.sleep(0.7)
    print(f"submitted {len(tasks)}/{len(SHOTS)}")

    # опрос
    result_urls = {}
    pending = dict(tasks)
    deadline = time.time() + 600
    while pending and time.time() < deadline:
        for slug in list(pending):
            try:
                info = kie_get(f"{API}/api/v1/jobs/recordInfo?taskId={pending[slug]}")
                d = info.get("data", {})
                st = d.get("state")
                if st == "success":
                    urls = d.get("response", {}).get("resultUrls") or d.get("resultJson", {}).get("resultUrls") or []
                    if urls:
                        result_urls[slug] = urls[0]
                        del pending[slug]
                        print(f"  ✓ {slug}")
                elif st == "fail":
                    print(f"  ✗ {slug} FAIL: {json.dumps(d)[:200]}")
                    del pending[slug]
            except Exception as e:
                print(f"  ! {slug} poll err: {e}")
        if pending:
            time.sleep(8)
    print(f"done: {len(result_urls)} success, {len(pending)} pending")

    # скачать + залить
    mapping = {}
    for slug, url in result_urls.items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=60).read()
            sb_upload(f"alina-media/svezhee-litso/{slug}.jpg", data, "image/jpeg")
            mapping[slug] = f"{PUB}/{slug}.jpg"
            print(f"  ↑ {slug}.jpg ({len(data)} bytes)")
        except Exception as e:
            print(f"  !! upload {slug}: {e}")

    json.dump(mapping, open("/tmp/antiotek_mapping.json", "w"), ensure_ascii=False, indent=2)
    print("mapping → /tmp/antiotek_mapping.json")
    print("balance after:", kie_get(f"{API}/api/v1/chat/credit").get("data"))

if __name__ == "__main__":
    main()
