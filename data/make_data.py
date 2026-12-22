"""Зохиомол өгөгдөл үүсгэнэ. Бодит сурагчийн өгөгдөл ЭНД ОРУУЛАХГҮЙ."""
from pathlib import Path
import os
import hashlib
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
OUT = Path(__file__).parent
N, DAYS = 60, 28
END = pd.Timestamp.today().normalize() - pd.Timedelta(days=1)
schools = ["Сургуулийн №1", "Сургуулийн №2"]
classes = ["7А", "9Б", "11В"]
groups = ["A", "Б"]
planted = {3: "severe", 8: "severe", 14: "severe", 5: "moderate", 11: "moderate", 17: "moderate"}

rows, truth = [], []
for sid in range(1, N + 1):
    school = schools[(sid - 1) // 30]
    klass = classes[((sid - 1) % 30) // 10]
    group = groups[((sid - 1) % 10) // 5]
    base = rng.uniform(3.4, 4.3)
    kind = planted.get(sid, "none")
    truth.append({"student_id": sid, "planted": kind})
    for d in range(DAYS):
        date = END - pd.Timedelta(days=DAYS - 1 - d)
        shift = {"severe": -2.0, "moderate": -1.3}.get(kind, 0.0) if d >= DAYS - 7 else 0.0
        mood = int(np.clip(round(base + shift + rng.normal(0, 0.6)), 1, 5))
        if rng.random() < 0.08 and d < DAYS - 3:
            continue
        rows.append({
            "student_id": sid, "name": f"Сурагч {sid:02d}",
            "grade": int(klass[:1]) if klass[0] != "1" else int(klass[:2]),
            "school": school, "class": klass, "group": group,
            "date": date.date(), "mood": mood,
        })
pd.DataFrame(rows).to_csv(OUT / "students.csv", index=False, encoding="utf-8")
pd.DataFrame(truth).to_csv(OUT / "ground_truth.csv", index=False, encoding="utf-8")

checkins = [
    {"student_id": 1, "date": END.date(), "mood": 5, "wants_talk": 0, "feeling": "Эрч хүчтэй"},
    {"student_id": 1, "date": (END + pd.Timedelta(days=1)).date(), "mood": 5, "wants_talk": 0, "feeling": "Итгэлтэй"},
]
pd.DataFrame(checkins).to_csv(OUT / "checkins.csv", index=False, encoding="utf-8")

users = []
for sid in range(1, N + 1):
    school = schools[(sid - 1) // 30]
    salt = os.urandom(16)
    password_hash = hashlib.pbkdf2_hmac("sha256", b"demo1234", salt, 200_000).hex()
    users.append({
        "user_id": f"s{sid:02d}", "username": f"s{sid:02d}",
        "password_hash": password_hash, "salt": salt.hex(),
        "role": "student", "student_id": sid, "school": school,
    })
for index, school in enumerate(schools, start=1):
    salt = os.urandom(16)
    password_hash = hashlib.pbkdf2_hmac("sha256", b"demo1234", salt, 200_000).hex()
    users.append({
        "user_id": f"p{index}", "username": f"p{index}",
        "password_hash": password_hash, "salt": salt.hex(),
        "role": "psychologist", "student_id": "", "school": school,
    })
pd.DataFrame(users).to_csv(OUT / "users.csv", index=False, encoding="utf-8")
print("OK", len(rows), "rows,", len(users), "demo users")
