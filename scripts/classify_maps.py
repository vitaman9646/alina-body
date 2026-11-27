#!/usr/bin/env python3
import numpy as np
from PIL import Image
import glob, os

GREIGE = np.array([190, 180, 160])
CORAL = np.array([238, 123, 100])
files = sorted(glob.glob("alina-media/vahva/exercise/supported-front-knee-raise-*.jpg"))
for f in files:
    a = np.array(Image.open(f).convert("RGB")).astype(int)
    h, w, _ = a.shape
    dg = np.abs(a - GREIGE).sum(axis=2)
    dc = np.abs(a - CORAL).sum(axis=2)
    g = (dg <= 45).mean() * 100
    c = (dc <= 40).mean() * 100
    print(f"{os.path.basename(f):58s} {w}x{h}  greige={g:5.1f}%  coral={c:5.2f}%")
