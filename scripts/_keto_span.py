import pymupdf
import sys

SRC = "inbox/swband-keto/[SW.BAND] 01-Кето-меню на 3 недели для трех-, двух- и одноразового питания_2.pdf"
doc = pymupdf.open(SRC)
idx = int(sys.argv[1]) - 1
page = doc[idx]
print("page rect width:", page.rect.width)
d = page.get_text("dict")
for block in d["blocks"]:
    for line in block.get("lines", []):
        for span in line["spans"]:
            t = span["text"].strip()
            if t:
                print(f"x0={span['bbox'][0]:7.1f} y0={span['bbox'][1]:7.1f} sz={span['size']:5.1f} | {t}")
doc.close()
