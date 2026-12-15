import fitz, subprocess, os
from PIL import Image, ImageOps
d = fitz.open("inbox/detox-2.0/[SWBAND.CO] Detox 2.0. Возвращение .pdf")
outdir = "/tmp/detox_ocr"
os.makedirs(outdir, exist_ok=True)
for pno in range(10, 40):
    pg = d[pno]
    pix = pg.get_pixmap(dpi=400)
    img = f"{outdir}/g{pno}.png"
    pix.save(img)
    g = ImageOps.grayscale(Image.open(img).convert("RGB"))
    g.save(f"{outdir}/g{pno}_gray.png")
    r = subprocess.run(["tesseract", f"{outdir}/g{pno}_gray.png", "stdout",
                        "-l", "rus", "--psm", "6"], capture_output=True, text=True)
    with open(f"{outdir}/g{pno}.txt", "w") as f:
        f.write(r.stdout)
    print(f"p{pno}: {len(r.stdout)} ch")
print("done")
