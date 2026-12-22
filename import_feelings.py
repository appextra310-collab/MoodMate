"""Excel-ээс (Zovlomj_shalgah.xlsx) засварласан тайлбар, зөвлөмжийг feelings.py руу буцааж оруулна.

Ажиллуулах:  python import_feelings.py
Дүрэм:
  - 'Эцсийн тайлбар/зөвлөмж' нүдэнд бичсэн бол түүнийг, хоосон бол ноорог текстийг авна.
  - Төлөв нь 'Устгах' байвал тухайн мэдрэмжийг оруулахгүй.
  - 'Оноо' баганыг мөн засварлаж болно (1–5).
Анхаар: feelings.py дарагдана. Өмнө нь хуулбарлаж аваарай (feelings_backup.py үүснэ).
"""
import shutil
import openpyxl

XLSX, PY = "Zovlomj_shalgah.xlsx", "feelings.py"
ws = openpyxl.load_workbook(XLSX)["Зөвлөмжүүд"]
from feelings import FEELINGS  # «Юунаас болж», «Бие махбодод» хэсгийг хадгална
rows = []
for r in ws.iter_rows(min_row=2, values_only=True):
    fam, name, score, exp, adv, status, exp2, adv2 = r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]
    if not name or status == "Устгах":
        continue
    old = FEELINGS.get(name, {})
    rows.append((fam, name, int(score), (exp2 or exp).strip(), old.get("cause", ""), old.get("body", ""), (adv2 or adv).strip()))

src = open(PY, encoding="utf8").read()
head, rest = src.split("_ROWS = [\n", 1)
tail = rest[rest.index("]\n\nFEELINGS"):]
body = "".join(f" {tuple(r)!r},\n" for r in rows)
shutil.copy(PY, "feelings_backup.py")
open(PY, "w", encoding="utf8").write(head + "_ROWS = [\n" + body + tail)
print(f"{len(rows)} мэдрэмж feelings.py-д бичигдлээ (хуулбар: feelings_backup.py)")
