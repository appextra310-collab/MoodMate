"""MoodMate – өөрчлөлт илрүүлэх логик (Гишүүн 2-ийн хариуцах файл).

Зарчим: AI оношлохгүй. Сурагч бүрийг ӨӨРИЙН ӨМНӨХ түвшинтэй (хувийн суурь
үзүүлэлт) харьцуулж, мэдэгдэхүйц буурсан сурагчийг сэтгэл зүйчид анхааруулна.
Эцсийн дүгнэлтийг үргэлж сэтгэл зүйч гаргана.
"""
import json
from pathlib import Path
from typing import Any, Optional
import pandas as pd

import db

DATA = Path(__file__).parent / "data"
AVATAR_FILE = DATA / "avatar_customizations.json"

# ---- Босго утгууд (Гишүүн 1 ба 2 хамтдаа шийднэ) ----
RECENT_DAYS = 7        # "сүүлийн үе" гэж үзэх хоног
MIN_BASELINE = 7       # суурь тооцоход шаардлагатай хамгийн цөөн бүртгэл
MIN_RECENT = 2         # сүүлийн үед шаардлагатай хамгийн цөөн бүртгэл
SD_FLOOR = 0.5         # хэт жижиг хазайлтаас хамгаална
RED_Z, YELLOW_Z = -2.0, -1.0
RED_STREAK, YELLOW_STREAK = 3, 2   # дараалсан "муухай/маш муухай" өдөр

LEVEL_ORDER = {"Улаан": 0, "Шар": 1, "Мэдээлэл дутуу": 2, "Ногоон": 3}


def load_data() -> pd.DataFrame:
    """students.csv-ийн өмнөх түүх + өгөгдлийн сан дахь бүртгэлийг нэгтгэнэ.

    Нэр, анги, бүлгийг өгөгдлийн сангийн сурагчдын жагсаалтаас авна
    (админ шинээр нэмсэн сурагч ч орно).
    """
    cols = ["student_id", "name", "grade", "school", "class", "group", "date", "mood", "wants_talk", "feeling"]
    names = db.roster()
    hist = pd.read_csv(DATA / "students.csv", parse_dates=["date"], encoding="utf-8")[["student_id", "date", "mood"]]
    hist["wants_talk"] = 0
    hist["feeling"] = ""
    c = db.checkins_frame()
    c["date"] = pd.to_datetime(c["date"])
    c["feeling"] = c["feeling"].fillna("")
    df = pd.concat([hist, c], ignore_index=True) if len(c) else hist
    df = df.drop_duplicates(["student_id", "date"], keep="last")
    df = df.merge(names, on="student_id", how="inner")[cols]
    return df.sort_values(["student_id", "date"]).reset_index(drop=True)


def demo_today() -> pd.Timestamp:
    """Keep the demo date moving forward with the real calendar."""
    df = pd.read_csv(DATA / "students.csv", parse_dates=["date"], encoding="utf-8")
    next_demo_day = df["date"].max() + pd.Timedelta(days=1)
    today = pd.Timestamp.today().normalize()
    return max(next_demo_day, today)


def count_checkin_days(student_id: int) -> int:
    """Count distinct dates the student has actually checked in."""
    checkins = db.checkins_frame()
    if checkins.empty:
        return 0
    student_rows = checkins[checkins["student_id"] == student_id]
    dates = pd.to_datetime(
        student_rows["date"].astype(str).str.slice(0, 10),
        format="%Y-%m-%d",
        errors="raise",
    )
    return int(dates.dt.normalize().nunique())


def _normalize_avatar_layout(
    items: list[Any],
    unlocked_ids: Optional[set[str]] = None,
) -> list[dict[str, Any]]:
    if not isinstance(items, list):
        raise ValueError("Avatar customization must be a list.")
    normalized = []
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Each avatar accessory must be an object.")
        accessory_id = item.get("id")
        if not isinstance(accessory_id, str) or not accessory_id:
            raise ValueError("Avatar accessory is missing its ID.")
        if unlocked_ids is not None and accessory_id not in unlocked_ids:
            raise ValueError(f"Avatar accessory is not unlocked: {accessory_id}")
        if accessory_id in seen:
            raise ValueError(f"Duplicate avatar accessory: {accessory_id}")
        normalized.append({"id": accessory_id})
        seen.add(accessory_id)
    return normalized


def load_avatar_customization(student_id: int) -> list[dict]:
    customization = db.get_avatar(student_id) or {}
    if not isinstance(customization, dict):
        raise ValueError(f"Invalid avatar customization for student {student_id}.")
    if "items" in customization:
        return _normalize_avatar_layout(customization["items"])

    legacy_layout = []
    legacy_accessories = (
        ("patch", "acne_patch", 147, 126),
        ("charm", "star_charm", 171, 100),
    )
    for slot, accessory_id, x, y in legacy_accessories:
        if customization.get(slot):
            legacy_layout.append({"id": accessory_id, "x": x, "y": y})
    return legacy_layout


def save_avatar_customization(
    student_id: int,
    items: list[dict[str, Any]],
    unlocked_ids: set[str],
) -> None:
    normalized = _normalize_avatar_layout(items, unlocked_ids)
    db.put_avatar(student_id, {"items": normalized})


def save_checkin(student_id: int, mood: int, wants_talk: bool, feeling: str = "") -> None:
    today = demo_today()
    db.upsert_checkin(int(student_id), today.strftime("%Y-%m-%d"), int(mood), bool(wants_talk), feeling or "")


def reset_checkins(school: Optional[str] = None) -> None:
    """Демо бүртгэлийг устгана. school өгвөл зөвхөн тэр сургуулийн сурагчдынхыг."""
    if school is None:
        db.delete_checkins()
        return
    names = db.roster()
    db.delete_checkins(names.loc[names["school"] == school, "student_id"].tolist())


def analyze(df: pd.DataFrame) -> pd.DataFrame:
    """Сурагч бүрийн хувийн суурь үзүүлэлт, өөрчлөлт, анхааруулгын түвшин."""
    if df.empty:
        return pd.DataFrame(columns=[
            "student_id", "name", "grade", "school", "class", "group", "wants_talk",
            "baseline_mean", "baseline_sd", "recent_mean", "z", "low_streak", "level", "reason",
        ])
    ref = df["date"].max()
    cut = ref - pd.Timedelta(days=RECENT_DAYS - 1)
    rows = []
    for sid, g in df.groupby("student_id"):
        g = g.sort_values("date")
        base = g[g["date"] < cut]["mood"]
        rec = g[g["date"] >= cut]["mood"]
        info = {"student_id": sid, "name": g["name"].iloc[0], "grade": g["grade"].iloc[0],
                "school": g["school"].iloc[0], "class": g["class"].iloc[0],
                "group": g["group"].iloc[0],
                "wants_talk": int(g[g["date"] >= cut]["wants_talk"].max()) if len(rec) else 0}
        if len(base) < MIN_BASELINE or len(rec) < MIN_RECENT:
            info.update(baseline_mean=None, baseline_sd=None, recent_mean=None, z=None,
                        low_streak=0, level="Мэдээлэл дутуу",
                        reason="Суурь үзүүлэлт тооцоход бүртгэл дутуу байна.")
            rows.append(info)
            continue
        b_mean, b_sd = base.mean(), max(base.std(), SD_FLOOR)
        r_mean = rec.mean()
        z = (r_mean - b_mean) / b_sd
        streak = 0
        for m in reversed(g["mood"].tolist()):
            if m <= 2:
                streak += 1
            else:
                break
        reasons = []
        if z <= YELLOW_Z:
            reasons.append(
                f"Сүүлийн {RECENT_DAYS} хоногийн дундаж үнэлгээ ({r_mean:.1f}) "
                f"суурь түвшинтэй ({b_mean:.1f}) харьцуулахад буурсан"
            )
        if streak >= YELLOW_STREAK:
            reasons.append(
                f"Сэтгэл санааны үнэлгээ {streak} өдөр дараалан 2 ба түүнээс доош байна"
            )
        if z <= RED_Z or streak >= RED_STREAK:
            level = "Улаан"
        elif z <= YELLOW_Z or streak >= YELLOW_STREAK:
            level = "Шар"
        else:
            level = "Ногоон"
            reasons.append("Хувийн суурь түвшинтэй ойролцоо байна")
        info.update(baseline_mean=round(b_mean, 2), baseline_sd=round(b_sd, 2),
                    recent_mean=round(r_mean, 2), z=round(z, 2),
                    low_streak=streak, level=level, reason="; ".join(reasons))
        rows.append(info)
    out = pd.DataFrame(rows)
    out["order"] = out["level"].map(LEVEL_ORDER)
    out = out.sort_values(["order", "z"], na_position="last").drop(columns="order")
    return out.reset_index(drop=True)
