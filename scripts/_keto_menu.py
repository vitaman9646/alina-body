import pymupdf
import json
import re

SRC = "inbox/swband-keto/[SW.BAND] 01-Кето-меню на 3 недели для трех-, двух- и одноразового питания_2.pdf"


def spans(doc, idx):
    d = doc[idx].get_text("dict")
    out = []
    for block in d["blocks"]:
        for line in block.get("lines", []):
            for s in line["spans"]:
                t = s["text"].strip()
                if t:
                    out.append((s["bbox"][0], s["bbox"][1], s["size"], t))
    return out


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


def parse_3meal_week(doc, pages):
    """3-разовое меню: дни 1-7, колонки завтрак/обед/ужин."""
    # собрать все spans двух страниц, с поправкой y (страница 2 ниже)
    all_ss = []
    for p in pages:
        for x, y, sz, t in spans(doc, p - 1):
            all_ss.append((x, y, sz, t, p))
    # колонки
    z = o = u = None
    for x, y, sz, t, p in all_ss:
        if t == "Завтрак" and sz >= 13:
            z = x
        elif t == "Обед" and sz >= 13:
            o = x
        elif t == "Ужин" and sz >= 13:
            u = x
    # дни: (день, y, страница)
    days = []
    for x, y, sz, t, p in all_ss:
        m = re.match(r"День\s+(\d+)", t)
        if m and sz >= 13:
            days.append((int(m.group(1)), y, p))
    days.sort(key=lambda a: (a[2], a[1]))  # по странице, потом y
    # для каждого дня собрать блюда: y в диапазоне (пред. заголовок, текущий заголовок)
    # граница верха = 160 (после Завтрак/Обед/Ужин на y~155)
    out = []
    day_y = [(d, y, p) for d, y, p in days]
    for i, (dn, dy, dp) in enumerate(day_y):
        # верхняя граница: предыдущий заголовок (если та же страница) или 160
        top = 160
        for j in range(i - 1, -1, -1):
            pd, py, pp = day_y[j]
            if pp == dp:
                top = py
                break
        entry = {"day": dn, "breakfast": [], "lunch": [], "dinner": [], "kbzhu": ""}
        for x, y, sz, t, p in all_ss:
            if p != dp or sz >= 13 or y > 800:
                continue
            if not (top < y < dy):
                continue
            tt = clean(t)
            if not tt or tt in ("(", ")"):
                continue
            if re.match(r"стр\.\s*\d+", tt) or tt == "КБЖУ на день:":
                continue
            if re.match(r"К\s*—", tt):
                entry["kbzhu"] = tt
                continue
            if x < (z + o) / 2:
                entry["breakfast"].append(tt)
            elif x < (o + u) / 2:
                entry["lunch"].append(tt)
            else:
                entry["dinner"].append(tt)
        out.append(entry)
    return out


def main():
    doc = pymupdf.open(SRC)
    menu = parse_3meal_week(doc, [14, 15])
    doc.close()
    with open("content/keto-menu-raw.json", "w", encoding="utf-8") as f:
        json.dump(menu, f, ensure_ascii=False, indent=1)
    for d in menu:
        b = " ".join(d["breakfast"])
        l = " ".join(d["lunch"])
        dn = " ".join(d["dinner"])
        print(f"День {d['day']} [{d['kbzhu']}]\n  З: {b}\n  О: {l}\n  У: {dn}")


if __name__ == "__main__":
    main()
