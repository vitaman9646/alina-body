import fitz
d = fitz.open("inbox/detox-2.0/[SWBAND.CO] Detox 2.0. Возвращение .pdf")
out = []
for i in range(2, 10):
    t = d[i].get_text().strip()
    out.append(f"===== PAGE {i} =====")
    out.append(t)
open("/tmp/detox_ocr/intro.txt", "w").write("\n".join(out))
print("страниц интро:", len(out) // 2, "-> /tmp/detox_ocr/intro.txt")
print("символов:", sum(len(x) for x in out))
