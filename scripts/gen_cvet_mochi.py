#!/usr/bin/env python3
"""Pillow: шкала цвета мочи (0 кр) для урока «Ориентир — цвет мочи»."""
import os, io, urllib.request
from PIL import Image, ImageDraw, ImageFont

SB_URL = SB_KEY = None
for line in open(os.path.expanduser("~/credentials/threads.env")):
    line = line.strip()
    if line.startswith("SUPABASE_URL="): SB_URL = line.split("=", 1)[1].strip()
    if line.startswith("SUPABASE_SERVICE_ROLE_KEY="): SB_KEY = line.split("=", 1)[1].strip()

W = H = 1000
img = Image.new("RGB", (W, H), "#F7F2EA")
d = ImageDraw.Draw(img)

def font(sz, bold=False):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else "")
    return ImageFont.truetype(p, sz)

# заголовок
d.text((W//2, 70), "Твой ориентир — цвет мочи", font=font(42, True), fill="#3A312C", anchor="mm")

items = [
    ("#F2E29B", "Светло-соломенный", "Баланс в норме — жидкости хватает"),
    ("#FCF6E0", "Почти прозрачный", "Пьёшь слишком много — соли вымываются"),
    ("#D9A13E", "Насыщенный тёмно-жёлтый", "Воды не хватает — ткани её задерживают"),
]
y0 = 170
h = 240
for i, (color, name, desc) in enumerate(items):
    y = y0 + i * (h + 20)
    # круглый цветовой индикатор
    r = 64
    cx, cy = 140, y + h//2
    d.ellipse([cx-r, cy-r, cx+r, cy+r], fill=color, outline="#E0D5C6", width=3)
    # подписи
    d.text((240, y + 30), name, font=font(34, True), fill="#3A312C")
    d.text((240, y + 85), desc, font=font(26), fill="#6B5D52")

d.text((W//2, H - 40), "Пей по ощущению, ориентируйся на цвет", font=font(26), fill="#9A8A7C", anchor="mm")

buf = io.BytesIO()
img.save(buf, "JPEG", quality=88)
data = buf.getvalue()

url = f"{SB_URL}/storage/v1/object/alina-media/svezhee-litso/cvet-mochi.jpg"
req = urllib.request.Request(url, data=data, method="POST",
    headers={"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY,
             "Content-Type": "image/jpeg", "x-upsert": "true"})
resp = urllib.request.urlopen(req, timeout=60)
print("upload:", resp.status, len(data), "bytes")
print(f"{SB_URL}/storage/v1/object/public/alina-media/svezhee-litso/cvet-mochi.jpg")
