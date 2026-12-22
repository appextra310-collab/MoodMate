"""Өгөгдлийн сангаас хуучин хувилбарын CSV/JSON файл руу буцаан экспортлох.

Хуучин (CSV дээр ажилладаг) код руу буцах шаардлага гарвал ашиглана.
Анхдагчаар data_export/ хавтсанд бичнэ; data/ доторх файлыг дарж бичихгүй.

    python export_to_csv.py              # data_export/ руу
    python export_to_csv.py --to data    # data/ доторх CSV-г шинэчилнэ (өмнөхийг .bak болгож хадгална)
"""
import argparse
import json
import shutil
from pathlib import Path

import pandas as pd

import db

parser = argparse.ArgumentParser()
parser.add_argument("--to", default="data_export")
target = Path(__file__).parent / parser.parse_args().to
target.mkdir(exist_ok=True)

with db.connect() as conn:
    users = pd.read_sql_query(
        "SELECT user_id, username, password_hash, salt, role, student_id, school FROM users"
        " WHERE role IN ('student', 'psychologist') AND active = 1", conn)
    checkins = pd.read_sql_query("SELECT student_id, date, mood, wants_talk, feeling FROM checkins ORDER BY rowid", conn)
    avatars = {str(r[0]): json.loads(r[1]) for r in conn.execute("SELECT student_id, items FROM avatars")}

users["student_id"] = users["student_id"].astype("Int64")
outputs = {
    "users.csv": lambda p: users.to_csv(p, index=False, encoding="utf-8"),
    "checkins.csv": lambda p: checkins.to_csv(p, index=False, encoding="utf-8"),
    "avatar_customizations.json": lambda p: p.write_text(json.dumps(avatars, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"),
}
for name, write in outputs.items():
    path = target / name
    if path.exists() and target.name == "data":
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    write(path)
    print("бичсэн:", path)
print("Анхаар: багш, админ, идэвхгүй данс хуучин хувилбарт байхгүй тул экспортлогдоогүй.")
print("Анхаар: админ шинээр нэмсэн сурагчийн өмнөх түүх students.csv-д байхгүй тул хуучин код тэднийг харуулахгүй.")
