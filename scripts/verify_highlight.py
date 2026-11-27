#!/usr/bin/env python3
import numpy as np
from PIL import Image
a = np.array(Image.open("alina-media/vahva/exercise/supported-front-knee-raise-peak-highlight.jpg").convert("RGB"))
coral = np.abs(a.astype(int) - np.array([238, 123, 100])).sum(axis=2) <= 30
ys, xs = np.where(coral)
if len(xs):
    inside = ((xs >= 464) & (xs <= 567) & (ys >= 661) & (ys <= 818)).sum()
    print(f"coral bbox: x[{xs.min()}..{xs.max()}] y[{ys.min()}..{ys.max()}]")
    print(f"centroid=({xs.mean():.0f},{ys.mean():.0f})  px={len(xs)}")
    print(f"inside target panel: {inside}/{len(xs)}  outside: {len(xs)-inside}")
else:
    print("coral NOT found")
