#!/usr/bin/env python3
"""Редактирование чистого пика -> чистый старт (нога опускается).
Запуск: python3 scripts/gen_start_edit.py --slug <slug> --peak-url <url> --out <path>
"""
import argparse, json, os, time, urllib.request

API = "https://api.kie.ai"


def key():
    for l in open(os.path.expanduser("~/credentials/kie.env")):
        l = l.strip()
        if "=" in l and not l.startswith("#"):
            return l.split("=", 1)[1].strip()


def gen(images, prompt):
    inp = {"prompt": prompt, "image_input": images, "aspect_ratio": "3:4", "resolution": "1K", "output_format": "jpg"}
    r = urllib.request.Request(API + "/api/v1/jobs/createTask", data=json.dumps({"model": "nano-banana-2", "input": inp}).encode(),
        headers={"Authorization": "Bearer " + K, "Content-Type": "application/json"})
    rr = json.loads(urllib.request.urlopen(r, timeout=60).read())
    tid = (rr.get("data") or {}).get("taskId")
    if not tid:
        raise RuntimeError("createTask: " + json.dumps(rr)[:200])
    for _ in range(60):
        time.sleep(7)
        dd = json.loads(urllib.request.urlopen(urllib.request.Request(API + f"/api/v1/jobs/recordInfo?taskId={tid}",
            headers={"Authorization": "Bearer " + K}), timeout=60).read()).get("data", {})
        if dd.get("state") == "success":
            return (dd["response"].get("resultUrls") or [None])[0]
        if dd.get("state") == "fail":
            raise RuntimeError("gen failed: " + json.dumps(dd)[:200])
    raise RuntimeError("timeout")


def main():
    global K
    K = key()
    ap = argparse.ArgumentParser()
    ap.add_argument("--peak-url", required=True)
    ap.add_argument("--start-pose", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    prompt = (f"{a.start_pose} ONE single full-body figure only, no split panel, no duplicate figure, "
              f"no before/after diptych. Same woman, same outfit, same colors, same background, same "
              f"muscle-map style, NO coral or red anywhere.")
    url = gen([a.peak_url], prompt)
    urllib.request.urlretrieve(url, a.out)
    print(a.out)


if __name__ == "__main__":
    main()
