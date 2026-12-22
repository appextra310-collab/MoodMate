"""Сэтгэл зүйчийн Excel (.xlsx) тайлан."""
import base64
import binascii
from io import BytesIO
from typing import Iterable

import pandas as pd
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="EDEAFF")
LEVEL_FILL = {"Улаан": "FDE2E4", "Шар": "FFF3C4", "Ногоон": "E3F5EA"}


def safe_cell(value):
    """Excel томьёо болж ажиллахаас сэргийлнэ (=, +, -, @ эхлэлтэй текст)."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return value


def _sheet(wb: Workbook, title: str, headers: list[str], rows: Iterable[list], level_col: int | None = None):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(vertical="center")
    for row in rows:
        ws.append([safe_cell(v) for v in row])
        if level_col is not None:
            color = LEVEL_FILL.get(row[level_col])
            if color:
                ws.cell(ws.max_row, level_col + 1).fill = PatternFill("solid", fgColor=color)
    for i, header in enumerate(headers, start=1):
        width = max([len(str(header))] + [len(str(c.value or "")) for c in ws[get_column_letter(i)][1:200]])
        ws.column_dimensions[get_column_letter(i)].width = min(max(10, width + 2), 60)
    ws.freeze_panes = "A2"
    return ws


def psychologist_workbook(school: str, results: pd.DataFrame, rows: pd.DataFrame, chat_threads: list[dict]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Тойм", ["Сурагч", "Анги", "Бүлэг", "Түвшин", "z", "Суурь дундаж", "Сүүлийн 7 хоног", "Дараалсан бага өдөр", "Ярилцах хүсэлт", "Шалтгаан"],
           ([r["name"], r["class"], r["group"], r["level"], r.get("z"), r.get("baseline_mean"), r.get("recent_mean"),
             r.get("low_streak"), "Тийм" if r.get("wants_talk") else "", r["reason"]] for r in results.to_dict("records")),
           level_col=3)
    _sheet(wb, "Өдрийн бүртгэл", ["Сурагч", "Анги", "Бүлэг", "Огноо", "Үнэлгээ (1–5)", "Мэдрэмж", "Ярилцах хүсэлт"],
           ([r["name"], r["class"], r["group"], r["date"], r["mood"], r["feeling"], "Тийм" if r["wants_talk"] else ""]
            for r in rows.sort_values(["class", "group", "name", "date"]).to_dict("records")))
    _sheet(wb, "Чат", ["Сурагч", "Анги", "Бүлэг", "Мессежийн тоо", "Уншаагүй", "Яаралтай", "Сүүлийн мессеж"],
           ([t.get("name"), t.get("klass"), t.get("group"), t.get("total"), t.get("unread"),
             "Тийм" if t.get("urgent") else "", t.get("last_at")] for t in chat_threads))
    add_class_sheet(wb, results)
    info = wb.create_sheet("Тайлбар")
    for line in (
        f"MoodMate тайлан · {school}",
        "Энэ файлд сурагчдын хувийн мэдээлэл байна. Зөвхөн ажлын зорилгоор, нууцлалтай хадгална.",
        "Түвшин нь оношилгоо биш: сурагчийг өөрийн өмнөх түвшинтэй харьцуулсан анхааруулах дохио.",
        "Чатын мессежийн агуулга энэ тайланд орохгүй.",
    ):
        info.append([line])
    info.column_dimensions["A"].width = 100
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def student_workbook(name: str, row: dict, rows: pd.DataFrame) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Сурагч", ["Талбар", "Утга"], [
        ["Нэр", name], ["Анги", row.get("class")], ["Бүлэг", row.get("group")], ["Түвшин", row.get("level")],
        ["Шалтгаан", row.get("reason")], ["Суурь дундаж", row.get("baseline_mean")], ["Сүүлийн 7 хоног", row.get("recent_mean")],
    ])
    _sheet(wb, "Өдрийн бүртгэл", ["Огноо", "Үнэлгээ (1–5)", "Мэдрэмж", "Ярилцах хүсэлт"],
           ([r["date"], r["mood"], r["feeling"], "Тийм" if r["wants_talk"] else ""] for r in rows.sort_values("date").to_dict("records")))
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _save(wb: Workbook) -> bytes:
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _notes(wb: Workbook, lines: Iterable[str]) -> None:
    info = wb.create_sheet("Тайлбар")
    for line in lines:
        info.append([line])
    info.column_dimensions["A"].width = 100


def class_summary(results: pd.DataFrame) -> list[list]:
    """Анги, бүлэг тус бүрийн түвшний тоо (сэтгэл зүйчийн тайлангийн "Ангиар" хуудас)."""
    out = []
    for (klass, group), g in results.groupby(["class", "group"], sort=True):
        lv = g["level"].value_counts()
        out.append([klass, group, len(g), int(lv.get("Улаан", 0)), int(lv.get("Шар", 0)), int(lv.get("Ногоон", 0)),
                    int(lv.get("Мэдээлэл дутуу", 0)), round(float(g["recent_mean"].mean()), 2) if g["recent_mean"].notna().any() else "",
                    int(g["wants_talk"].fillna(False).astype(bool).sum())])
    return out


def add_class_sheet(wb: Workbook, results: pd.DataFrame) -> None:
    _sheet(wb, "Ангиар", ["Анги", "Бүлэг", "Сурагч", "Улаан", "Шар", "Ногоон", "Мэдээлэл дутуу", "Сүүлийн 7 хоногийн дундаж", "Ярилцах хүсэлт"],
           class_summary(results))


def student_self_workbook(info: list[list], rows: pd.DataFrame, messages: list[dict],
                          journals: Iterable[dict] = (), sleeps: Iterable[dict] = (),
                          contact: dict | None = None) -> bytes:
    """Сурагч өөрийн бүх мэдээллийг татах."""
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Миний мэдээлэл", ["Талбар", "Утга"], info)
    _sheet(wb, "Өдрийн бүртгэл", ["Огноо", "Үнэлгээ (1–5)", "Мэдрэмж", "Ярилцах хүсэлт"],
           ([r["date"], r["mood"], r["feeling"], "Тийм" if r["wants_talk"] else ""] for r in rows.sort_values("date").to_dict("records")))
    journal_rows = list(journals)
    if journal_rows:
        journal_sheet = _sheet(
            wb, "Миний тэмдэглэл", ["Огноо", "Гарчиг", "Мэдрэмж (1–5)", "Тэмдэглэл", "Зураг"],
            ([entry["entry_date"], entry["title"], entry["mood"], entry["body"],
              "Зураг хавсаргасан" if entry.get("drawing_data") else ""] for entry in journal_rows),
        )
        for row_number, entry in enumerate(journal_rows, start=2):
            drawing = entry.get("drawing_data") or ""
            if not drawing.startswith("data:image/png;base64,"):
                continue
            try:
                image_data = base64.b64decode(drawing.partition(",")[2], validate=True)
            except (binascii.Error, ValueError):
                continue
            if not image_data.startswith(b"\x89PNG\r\n\x1a\n"):
                continue
            try:
                image = XLImage(BytesIO(image_data))
            except OSError:
                continue
            scale = min(180 / image.width, 120 / image.height, 1)
            image.width *= scale
            image.height *= scale
            image.anchor = f"E{row_number}"
            journal_sheet.add_image(image)
            journal_sheet.row_dimensions[row_number].height = max(70, image.height * .75)
        journal_sheet.column_dimensions["E"].width = 28
        journal_sheet.column_dimensions["D"].width = 48
        for row_number in range(2, journal_sheet.max_row + 1):
            journal_sheet.cell(row_number, 4).alignment = Alignment(wrap_text=True, vertical="top")
    sleep_rows = list(sleeps)
    if sleep_rows:
        _sheet(wb, "Нойрны бүртгэл", ["Огноо (сэрсэн)", "Унтсан цаг", "Сэрсэн цаг", "Үргэлжилсэн минут", "Чанар (1–5)"],
               ([entry["sleep_date"], entry["bedtime"], entry["wake_time"], entry["duration_minutes"], entry["quality"]]
                for entry in sleep_rows))
    if contact:
        _sheet(wb, "Итгэлтэй хүн", ["Нэр", "Хамаарал", "Утас"],
               [[contact.get("name"), contact.get("relationship"), contact.get("phone")]])
    who = {"student": "Би", "psychologist": "Сэтгэл зүйч", "system": "Систем"}
    _sheet(wb, "Чат", ["Огноо, цаг", "Хэн", "Мессеж"],
           ([m["created_at"].replace("T", " ")[:16], who.get(m["sender_role"], m["sender_role"]), m["body"]] for m in messages))
    _notes(wb, ["MoodMate · миний мэдээлэл",
                "Энэ файлд таны өөрийн мэдээлэл болон өөрийн оруулсан итгэлтэй хүний холбоо барих мэдээлэл байна. Бусдад бүү дамжуулаарай."])
    return _save(wb)


def teacher_workbook(school: str, klass: str, summary: list[list], daily: list[tuple], families: list[tuple],
                     levels: dict | None) -> bytes:
    """Багшийн ангийн нэгтгэсэн тайлан: сурагчийн нэр ороогүй."""
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Тойм", ["Үзүүлэлт", "Утга"], summary)
    _sheet(wb, "Өдрийн дундаж", ["Огноо", "Ангийн дундаж үнэлгээ", "Бүртгэсэн сурагч"], ([d, m, n] for d, m, n in daily))
    _sheet(wb, "Мэдрэмжийн бүлэг", ["Бүлэг", "Сүүлийн 7 хоногт"], ([f, c] for f, c in families))
    if levels:
        _sheet(wb, "Түвшин", ["Түвшин", "Сурагчийн тоо"], [
            ["Сэтгэл зүйчийн анхаарал хэрэгтэй", levels["attention"]], ["Хэвийн", levels["ok"]], ["Мэдээлэл дутуу", levels["unknown"]]])
    _notes(wb, [f"MoodMate · {school} · {klass} анги · ангийн нэгтгэсэн тайлан",
                "Сурагчийн нэр, хувийн мэдрэмж, чат энэ тайланд орохгүй.",
                "Ангид 5-аас цөөн сурагч бүртгэлтэй бол түвшний тоо орохгүй (хэн болохыг таахаас сэргийлнэ)."])
    return _save(wb)


TRUTH_NAMES = {"severe": "Хүнд эрсдэл", "moderate": "Дунд эрсдэл", "none": "Эрсдэлгүй"}


def algorithm_workbook(rows: list[dict], tp: int, fp: int, fn: int, recall: float, precision: float) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Үр дүн", ["Үзүүлэлт", "Утга"], [
        ["Зөв илрүүлсэн", tp], ["Илүү дохио", fp], ["Алдсан", fn],
        ["Илрүүлэлт (Recall)", f"{recall:.0%}"], ["Нарийвчлал (Precision)", f"{precision:.0%}"]])

    def verdict(r):
        if r["flagged"] and r["actual"]:
            return "Зөв"
        if r["flagged"]:
            return "Илүү дохио"
        if r["actual"]:
            return "Алдсан"
        return "Зөв"
    _sheet(wb, "Сурагчаар", ["Сурагч", "Анги", "Бүлэг", "Бодит байдал", "Алгоритмын түвшин", "z", "Дүгнэлт", "Шалтгаан"],
           ([r["name"], r["class"], r["group"], TRUTH_NAMES.get(r["planted"], r["planted"]), r["level"],
             round(float(r["z"]), 2) if r.get("z") is not None and not pd.isna(r.get("z")) else "", verdict(r), r["reason"]] for r in rows),
           level_col=4)
    _notes(wb, ["MoodMate · алгоритмын шалгалт",
                "Бодит байдал нь туршилтын өгөгдөлд урьдчилан оруулсан эрсдэл (ground_truth.csv).",
                "Recall: эрсдэлтэй сурагчдаас хэдийг нь олсон. Precision: дохио өгсөн сурагчдаас хэд нь үнэхээр эрсдэлтэй байсан."])
    return _save(wb)


def admin_workbook(users: list[dict], schools: list[list], audit: list[dict], resets: list[dict]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Хэрэглэгчид", ["Нэвтрэх нэр", "Үүрэг", "Сургууль", "Анги", "Сурагчийн нэр", "Идэвхтэй", "Үүсгэсэн"],
           ([u["username"], u["role_name"], u.get("school"), u.get("class") or u.get("student_class"), u.get("student_name"),
             "Тийм" if u["active"] else "Үгүй", (u.get("created_at") or "")[:10]] for u in users))
    _sheet(wb, "Сургуулиар", ["Сургууль", "Сурагч", "Бүртгэл", "Улаан", "Шар", "Ногоон", "Мэдээлэл дутуу"], schools)
    _sheet(wb, "Нууц үг сэргээх", ["Огноо", "Нэвтрэх нэр", "Үүрэг", "Сургууль", "Төлөв", "Шийдсэн", "Шийдсэн огноо"],
           ([r["requested_at"].replace("T", " ")[:16], r["username"], r["role"], r.get("school"),
             {"open": "Хүлээгдэж буй", "done": "Түр нууц үг өгсөн", "dismissed": "Хаасан"}.get(r["status"], r["status"]),
             r.get("handled_by"), (r.get("handled_at") or "").replace("T", " ")[:16]] for r in resets))
    _sheet(wb, "Аудитын лог", ["Огноо, цаг", "Хэн", "Үйлдэл", "Дэлгэрэнгүй", "IP"],
           ([a["at"].replace("T", " "), a["actor"], a["action"], a["detail"], a["ip"]] for a in audit))
    _notes(wb, ["MoodMate · админы тайлан",
                "Нууц үг, сэргээх кодын hash энэ файлд орохгүй.",
                "Файлд хэрэглэгчдийн мэдээлэл байгаа тул нууцлалтай хадгална уу."])
    return _save(wb)
