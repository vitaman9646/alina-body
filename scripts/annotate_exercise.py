#!/usr/bin/env python3
"""Аннотации v2: изогнутая стрелка + подписи мышц + 4 куи.

На вход — перегенерённая иллюстрация (правильные мышцы). Запуск: .venv-tts/bin/python scripts/annotate_exercise.py
"""
import math
from PIL import Image, ImageDraw, ImageFont

ROOT = "/home/hermes/alina-body"
SRC = f"{ROOT}/alina-media/vahva/exercise/supported-front-knee-raise-map-v3.jpg"
OUT = f"{ROOT}/alina-media/vahva/exercise/supported-front-knee-raise-annotated-v2.jpg"

FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

CORAL = (238, 123, 100)   # рабочая зона
PALE = (231, 190, 172)    # стабилизатор
INK = (43, 30, 18)
CREAM = (242, 241, 237)
TAUPE = (214, 203, 190)

TITLE = "Подъём колена стоя"
CUES = [
    "Держи корпус в тонусе и стабильно",
    "Поднимай колено без рывков",
    "Не прогибайся в пояснице, не отклоняй корпус назад",
    "Опускай подконтрольно",
]
MUSCLES = [("Сгибатели бедра", CORAL), ("Кор — стабилизация", PALE)]


def draw_curved_arrow(d, p0, p1, ctrl, color, width=9):
    pts = []
    for i in range(41):
        t = i / 40
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * ctrl[0] + t ** 2 * p1[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * ctrl[1] + t ** 2 * p1[1]
        pts.append((x, y))
    d.line(pts, fill=color, width=width, joint="curve")
    # наконечник по направлению последнего сегмента
    (ax, ay), (bx, by) = pts[-2], pts[-1]
    ang = math.atan2(by - ay, bx - ax)
    L = 30
    a1 = ang + math.radians(150)
    a2 = ang - math.radians(150)
    d.polygon([(bx, by),
               (bx + L * math.cos(a1), by + L * math.sin(a1)),
               (bx + L * math.cos(a2), by + L * math.sin(a2))], fill=color)


def main():
    img = Image.open(SRC).convert("RGB")
    W, H = img.size
    BAND = 260
    canvas = Image.new("RGB", (W, H + BAND), CREAM)
    canvas.paste(img, (0, 0))
    d = ImageDraw.Draw(canvas)
    d.line([0, H, W, H], fill=TAUPE, width=2)

    # изогнутая стрелка: колено идёт вверх-вперёд
    draw_curved_arrow(d, (int(W * 0.78), int(H * 0.55)), (int(W * 0.80), int(H * 0.24)), (int(W * 0.86), int(H * 0.40)), CORAL)

    title_f = ImageFont.truetype(FONT_B, 30)
    cue_f = ImageFont.truetype(FONT_R, 26)
    muscle_f = ImageFont.truetype(FONT_B, 24)

    d.text((48, H + 30), TITLE, font=title_f, fill=INK)

    # куи
    y = H + 78
    for c in CUES:
        d.ellipse([44, y + 6, 56, y + 18], fill=CORAL)
        d.text((74, y), c, font=cue_f, fill=INK)
        y += 40

    # подписи мышц
    mx = 48
    d.line([mx, y + 2, W - 48, y + 2], fill=TAUPE, width=1)
    y += 14
    for name, col in MUSCLES:
        d.ellipse([mx, y + 4, mx + 14, y + 18], fill=col)
        d.text((mx + 24, y), name, font=muscle_f, fill=INK)
        tw = d.textlength(name, font=muscle_f)
        mx += 24 + tw + 34

    canvas.save(OUT, "JPEG", quality=90, optimize=True)
    print("✓", OUT, canvas.size)


if __name__ == "__main__":
    main()
