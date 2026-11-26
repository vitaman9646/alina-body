#!/usr/bin/env python3
"""Этап 3 прототипа: программная заливка целевой мышечной панели кораллом.

Flood-fill из seed-точек по greige-панелям (#C9BFAC), ограниченный тёмным контуром (#2B1E12).
Seed-точки подставляет субагент (vision) по анатомии.
Запуск: .venv-tts/bin/python scripts/highlight_panels.py
"""
import json, os
import numpy as np
from PIL import Image
from collections import deque

ROOT = "/home/hermes/alina-body"
GREIGE = np.array([190, 180, 160])
CORAL = np.array([238, 123, 100])
TOL = 45  # суммарное манхэттенское расстояние (JPEG сдвигает greige к ~188,177,157)


def flood(arr, seeds, tol=TOL):
    H, W = arr.shape[:2]
    dist = np.abs(arr.astype(int) - GREIGE).sum(axis=2)
    mask = dist <= tol
    filled = set()
    for (sx, sy) in seeds:
        sx, sy = int(sx), int(sy)
        if not (0 <= sx < W and 0 <= sy < H):
            continue
        if (sx, sy) in filled or not mask[sy, sx]:
            continue
        q = deque([(sx, sy)])
        filled.add((sx, sy))
        while q:
            x, y = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < W and 0 <= ny < H and (nx, ny) not in filled and mask[ny, nx]:
                    filled.add((nx, ny))
                    q.append((nx, ny))
    for (x, y) in filled:
        arr[y, x] = CORAL
    return len(filled)


def main():
    cfg = json.load(open(f"{ROOT}/content/nocoral_seeds.json"))
    for ex in cfg:
        src = ex["nocoral"]
        out = ex["out"]
        arr = np.array(Image.open(src).convert("RGB"))
        n = flood(arr, ex["seeds"])
        Image.fromarray(arr).save(out, "JPEG", quality=92, optimize=True)
        print(f"✓ {ex['slug']}: залито {n} px → {out}")


if __name__ == "__main__":
    main()
