#!/usr/bin/env python3
"""Строит 2 варианта анимации из иллюстраций muscle map (программно, 0 кр).

Вариант 1 (пульс + стрелка): коралловая подсветка рабочих мышц пульсирует + стрелка движения.
Вариант 2 (цикл движения): кросс-фейд старт ↔ пик (фигура «делает» упражнение).

Выход: GIF (Pillow). Требует numpy.
"""
import json, os, numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/home/hermes/alina-body"
OUT_DIR = f"{ROOT}/alina-media/vahva/animation"
CORAL = (238, 123, 100)  # #EE7B64


def load(img_path):
    return Image.open(img_path).convert("RGB")


def coral_mask(img):
    a = np.asarray(img).astype(int)
    dist = abs(a[..., 0] - CORAL[0]) + abs(a[..., 1] - CORAL[1]) + abs(a[..., 2] - CORAL[2])
    return dist < 140  # допуск по цвету


def variant_pulse(img, frames=30, arrow=True):
    """Пульс подсветки + стрелка движения."""
    a = np.asarray(img).astype(float)
    mask = coral_mask(img)
    # glow = размытая маска (ореол)
    glow = Image.fromarray((mask * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(12))
    glow_a = np.asarray(glow).astype(float) / 255.0
    base = a.copy()
    frames_out = []
    W, H = img.size
    for t in range(frames):
        pulse = (np.sin(t / frames * 2 * np.pi) + 1) / 2  # 0..1
        # усилить коралл + добавить ореол
        out = base.copy()
        # подсветка ярче при pulse
        out[mask] = out[mask] * (0.9 + 0.3 * pulse)
        # ореол: добавить кораллового свечения вокруг мышц
        glow_rgb = np.zeros_like(base)
        glow_rgb[..., 0] = CORAL[0]
        glow_rgb[..., 1] = CORAL[1]
        glow_rgb[..., 2] = CORAL[2]
        alpha = pulse * 0.35
        out = out * (1 - alpha * glow_a[..., None]) + glow_rgb * (alpha * glow_a[..., None])
        fr = Image.fromarray(np.clip(out, 0, 255).astype("uint8"))
        if arrow:
            d = ImageDraw.Draw(fr)
            # стрелка вверх справа (движение), слегка «прыгает»
            x = int(W * 0.82)
            y0 = int(H * 0.30) - int(8 * pulse)
            y1 = int(H * 0.55) - int(8 * pulse)
            d.line([x, y1, x, y0], fill=(40, 30, 20), width=5)
            d.polygon([(x, y0 - 14), (x - 9, y0), (x + 9, y0)], fill=(40, 30, 20))
        frames_out.append(fr)
    return frames_out


def variant_loop(img_start, img_peak, frames=30):
    """Кросс-фейд старт ↔ пик."""
    s = np.asarray(img_start).astype(float)
    p = np.asarray(img_peak).astype(float)
    # чтобы размеры совпали
    if s.shape != p.shape:
        img_peak = img_peak.resize(img_start.size)
        p = np.asarray(img_peak).astype(float)
    frames_out = []
    half = frames // 2
    for t in range(frames):
        if t <= half:
            alpha = t / half  # peak -> start
            out = p * (1 - alpha) + s * alpha
        else:
            alpha = (t - half) / half  # start -> peak
            out = s * (1 - alpha) + p * alpha
        frames_out.append(Image.fromarray(np.clip(out, 0, 255).astype("uint8")))
    return frames_out


def save_gif(frames, path, duration=70):
    frames[0].save(path, save_all=True, append_images=frames[1:],
                   duration=duration, loop=0, optimize=False)
    print("  ✓", path, f"({len(frames)} кадров)")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    res = json.load(open(f"{ROOT}/content/muscle_2pose_results.json"))
    peak = res.get("peak", {}).get("local")
    start = res.get("start", {}).get("local")
    if not peak or not start:
        print("нет поз — скип анимаций")
        return

    img_peak = load(peak)
    img_start = load(start)
    if img_peak.size != img_start.size:
        img_start = img_start.resize(img_peak.size)

    # Вариант 1: пульс + стрелка (на пике)
    f1 = variant_pulse(img_peak)
    save_gif(f1, os.path.join(OUT_DIR, "knee-raise-pulse.gif"))

    # Вариант 2: цикл движения
    f2 = variant_loop(img_start, img_peak)
    save_gif(f2, os.path.join(OUT_DIR, "knee-raise-loop.gif"))


if __name__ == "__main__":
    main()
