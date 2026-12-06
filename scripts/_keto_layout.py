import pymupdf

SRC = "inbox/swband-keto/[SW.BAND] 01-Кето-меню на 3 недели для трех-, двух- и одноразового питания_2.pdf"

def page_lines(doc, idx, y_tol=6):
    words = doc[idx].get_text("words")
    lines = {}
    for w in words:
        x0, y0, x1, y1, txt = w[0], w[1], w[2], w[3], w[4]
        key = round(y0 / y_tol) * y_tol
        lines.setdefault(key, []).append((x0, txt))
    out = []
    for y in sorted(lines):
        ws = sorted(lines[y])
        out.append((y, " ".join(t for _, t in ws)))
    return out


if __name__ == "__main__":
    import sys
    doc = pymupdf.open(SRC)
    pno = int(sys.argv[1]) if len(sys.argv) > 1 else 33
    for y, line in page_lines(doc, pno - 1):
        print(f"{y:4d} | {line}")
    doc.close()
