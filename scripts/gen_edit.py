#!/usr/bin/env python3
"""Редактирование muscle-map через google/nano-banana-edit (4 кр).
Сохраняет muscle-map стиль надёжнее nano-banana-2, меньше анатомических артефактов.
Запуск: python3 scripts/gen_edit.py --image-url <url> --prompt "..." --out <path.jpg>
"""
import argparse, json, os, time, urllib.request

API = "https://api.kie.ai"


def key():
    for l in open(os.path.expanduser("~/credentials/kie.env")):
        l = l.strip()
        if "=" in l and not l.startswith("#"):
            return l.split("=", 1)[1].strip()


def gen(image_url, prompt):
    inp = {"prompt": prompt, "image_urls": [image_url]}
    r = urllib.request.Request(API + "/api/v1/jobs/createTask",
        data=json.dumps({"model": "google/nano-banana-edit", "input": inp}).encode(),
        headers={"Authorization": "Bearer " + K, "Content-Type": "application/json"})
    rr = json.loads(urllib.request.urlopen(r, timeout=60).read())
    tid = (rr.get("data") or {}).get("taskId")
    if not tid:
        raise RuntimeError("createTask: " + json.dumps(rr)[:300])
    for _ in range(60):
        time.sleep(7)
        dd = json.loads(urllib.request.urlopen(urllib.request.Request(API + f"/api/v1/jobs/recordInfo?taskId={tid}",
            headers={"Authorization": "Bearer " + K}), timeout=60).read()).get("data", {})
        if dd.get("state") == "success":
            return (dd["response"].get("resultUrls") or [None])[0]
        if dd.get("state") == "fail":
            raise RuntimeError("fail: " + json.dumps(dd)[:300])
    raise RuntimeError("timeout")


def main():
    global K
    K = key()
    ap = argparse.ArgumentParser()
    ap.add_argument("--image-url", required=True)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    url = gen(a.image_url, a.prompt)
    urllib.request.urlretrieve(url, a.out)
    print(a.out)


if __name__ == "__main__":
    main()
