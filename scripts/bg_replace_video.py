#!/usr/bin/env python3
"""Постобработка: вырезать девушку из видео (rembg) → наложить на кремовый фон.

Кремовый фон = как на иллюстрации: стена #F2F1ED (~80%) + пол #CCBFAE (~20%).
Запуск: .venv-tts/bin/python scripts/bg_replace_video.py
"""
import os, subprocess, numpy as np
from PIL import Image
from rembg import remove, new_session

ROOT = "/home/hermes/alina-body"
SRC = f"{ROOT}/alina-media/vahva/animation/knee-raise-seedance-mini.mp4"
OUT = f"{ROOT}/alina-media/vahva/animation/knee-raise-cream-bg.mp4"
WORK = "/tmp/bgwork"
FPS = 12

WALL = (242, 241, 237)   # #F2F1ED
FLOOR = (204, 191, 174)  # #CCBFAE
WALL_H = 0.80


def make_bg(size):
    w, h = size
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    split = int(h * WALL_H)
    arr[:split] = WALL
    arr[split:] = FLOOR
    return Image.fromarray(arr).convert("RGBA")


def main():
    os.makedirs(WORK, exist_ok=True)
    frames_dir = os.path.join(WORK, "in")
    out_dir = os.path.join(WORK, "out")
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    # 1. извлечь кадры
    subprocess.run(["ffmpeg", "-y", "-i", SRC, "-vf", f"fps={FPS}",
                    os.path.join(frames_dir, "f%04d.png")], check=True, capture_output=True)
    frames = sorted(f for f in os.listdir(frames_dir) if f.endswith(".png"))
    print(f"кадров: {len(frames)}")

    # 2. вырезать фон + наложить кремовый (лёгкая модель u2netp — bria 1ГБ OOM-ится на 3.8ГБ VPS)
    session = new_session("u2netp")
    for i, f in enumerate(frames):
        img = Image.open(os.path.join(frames_dir, f)).convert("RGB")
        fg = remove(img, session=session)  # RGBA с прозрачным фоном
        bg = make_bg(img.size)
        result = Image.alpha_composite(bg, fg.convert("RGBA"))
        result.convert("RGB").save(os.path.join(out_dir, f))
        if (i + 1) % 10 == 0:
            print(f"  {i+1}/{len(frames)}")

    # 3. собрать mp4
    subprocess.run(["ffmpeg", "-y", "-framerate", str(FPS),
                    "-i", os.path.join(out_dir, "f%04d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", OUT],
                   check=True, capture_output=True)
    print("✓", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
