import pymupdf

def dump(src, dst):
    doc = pymupdf.open(src)
    with open(dst, "w", encoding="utf-8") as out:
        for i, page in enumerate(doc):
            out.write("\n===== PAGE %d =====\n" % (i + 1))
            out.write(page.get_text())
    doc.close()

dump("inbox/swband-keto/[SW.BAND] 01-Кето-меню на 3 недели для трех-, двух- и одноразового питания_2.pdf",
     "inbox/swband-keto/keto-menu.txt")
dump("inbox/swband-keto/[SW.BAND] 02-Бонус Что можно на кето.pdf",
     "inbox/swband-keto/keto-chto-mozhno.txt")
print("ok")
