#!/usr/bin/env python3
import numpy as np
from PIL import Image
from collections import deque

SRC = "alina-media/vahva/exercise/supported-front-knee-raise-peak-v3.jpg"
OUT = "alina-media/vahva/exercise/supported-front-knee-raise-peak-final.jpg"
GREIGE = np.array([190, 180, 160])
CORAL = np.array([238, 123, 100])
TOL = 45
SEEDS = [[570, 569], [594, 565], [505, 557]]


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
        q = deque([(sx, sy)]); filled.add((sx, sy))
        while q:
            x, y = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < W and 0 <= ny < H and (nx, ny) not in filled and mask[ny, nx]:
                    filled.add((nx, ny)); q.append((nx, ny))
    for (x, y) in filled:
        arr[y, x] = CORAL
    return filled


arr = np.array(Image.open(SRC).convert("RGB"))
filled = flood(arr, SEEDS)
Image.fromarray(arr).save(OUT, "JPEG", quality=92, optimize=True)
ys = [y for _, y in filled]; xs = [x for x, _ in filled]
print(f"filled {len(filled)} px  bbox x[{min(xs)}..{max(xs)}] y[{min(ys)}..{max(ys)}]")
