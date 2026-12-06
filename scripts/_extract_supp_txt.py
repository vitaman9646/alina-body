import fitz

def dump(src, dst):
    doc = fitz.open(src)
    with open(dst, "w", encoding="utf-8") as out:
        for i, page in enumerate(doc):
            out.write("\n===== PAGE %d =====\n" % (i + 1))
            out.write(page.get_text())
    doc.close()

dump("inbox/swbandco-supplements/[SWBAND.CO] Дорожная карта_compressed .pdf",
     "inbox/swbandco-supplements/dorozhnaya-karta.txt")
dump("inbox/swbandco-supplements/[SWBAND.CO] Где покупать добавки .pdf",
     "inbox/swbandco-supplements/gde-pokupat.txt")
print("ok")
