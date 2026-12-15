import json, os, time, urllib.request
import requests
from PIL import Image
import io

API = "https://api.kie.ai"
MODEL = "nano-banana-2"
BASE = "/home/hermes/alina-body"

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

def main():
    key = load_key()
    supa_url, supa_key = load_supa()
    prompt = ("Photoreal top-down flat lay of a healthy light meal plan spread: colorful salad bowls, "
              "grilled chicken, fresh vegetables, berries, yogurt parfait, on a bright marble table, "
              "soft natural daylight, editorial food photography, fresh and appetizing, no text, no watermark")
    inp = {"prompt": prompt, "aspect_ratio": "4:3", "resolution": "2K", "output_format": "jpg"}
    req = urllib.request.Request(f"{API}/api/v1/jobs/createTask",
        data=json.dumps({"model": MODEL, "input": inp}).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    r = json.loads(urllib.request.urlopen(req, timeout=30).read())
    task = r["data"]["taskId"]
    print("task:", task, flush=True)
    url = None
    for _ in range(60):
        info = json.loads(urllib.request.urlopen(urllib.request.Request(
            f"{API}/api/v1/jobs/recordInfo?taskId={task}",
            headers={"Authorization": "Bearer " + key}), timeout=30).read())
        d = info.get("data", {})
        if d.get("state") == "success":
            urls = d.get("response", {}).get("resultUrls") or d.get("resultJson", {}).get("resultUrls") or []
            url = urls[0] if urls else None
            break
        if d.get("state") == "fail":
            print("FAIL", d.get("errMsg"))
            return
        time.sleep(8)
    if not url:
        print("нет URL")
        return
    img = requests.get(url, timeout=60).content
    # сжать до 1200px
    im = Image.open(io.BytesIO(img)).convert("RGB")
    im.thumbnail((1200, 1200))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    up = requests.post(f"{supa_url}/storage/v1/object/alina-media/detox/cover.jpg",
                       headers={"Authorization": f"Bearer {supa_key}", "apikey": supa_key,
                                "x-upsert": "true", "Content-Type": "image/jpeg"},
                       data=buf.getvalue(), timeout=120)
    print("cover upload:", up.status_code, flush=True)
    # локальная копия
    open(f"{BASE}/alina-media/detox-cover.jpg", "wb").write(buf.getvalue())
    print("OK cover.jpg", flush=True)

if __name__ == "__main__":
    main()
