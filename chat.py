"""Сурагч ↔ сургуулийн сэтгэл зүйчийн чат (SQLite).

Сурагч бүр өөрийн сургуулийн сэтгэл зүйчтэй НЭГ урсгалтай (thread = student_id).
Яаралтай үг илэрвэл урсгалыг "urgent" гэж тэмдэглэж, сэтгэл зүйчийн жагсаалтын
хамгийн дээр гаргана. Энэ нь оношилгоо биш, зөвхөн анхааруулах дохио.
"""
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent / "data" / "chat.sqlite3"
MAX_LENGTH = 1000

# Яаралтай дохио. Сэтгэл зүйч заавал хянаж, жагсаалтаа баталгаажуулна.
URGENT_PATTERNS = [
    r"амиа\s*(хорло|егүүтг)",
    r"өөрийгөө\s*(гэмтээ|алах|зүс)",
    r"үхмээр",
    r"үхэх\s*(гэж|хүсэл|юм\s*сан)",
    r"амьдрах\s*хүсэл\s*алга",
    r"амьдармааргүй",
    r"зодуул",
    r"хүчирх",
    r"намайг\s*(цохи|зод)",
]
_URGENT_RE = re.compile("|".join(URGENT_PATTERNS), re.IGNORECASE)

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    sender_role TEXT NOT NULL CHECK (sender_role IN ('student', 'psychologist', 'system')),
    sender_name TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL,
    urgent INTEGER NOT NULL DEFAULT 0,
    read_by_student INTEGER NOT NULL DEFAULT 0,
    read_by_psychologist INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_messages_student ON messages (student_id, id);
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def is_urgent(text: str) -> bool:
    return bool(_URGENT_RE.search(text or ""))


def clean_body(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    if not text:
        raise ValueError("Мессеж хоосон байна.")
    if len(text) > MAX_LENGTH:
        raise ValueError(f"Мессеж {MAX_LENGTH} тэмдэгтээс урт байна.")
    return text


def add_message(student_id: int, sender_role: str, sender_name: str, body: str) -> dict:
    body = body if sender_role == "system" else clean_body(body)
    urgent = int(sender_role == "student" and is_urgent(body))
    now = datetime.now().isoformat(timespec="seconds")
    with closing(_connect()) as conn, conn:
        cur = conn.execute(
            "INSERT INTO messages (student_id, sender_role, sender_name, body, created_at, urgent,"
            " read_by_student, read_by_psychologist) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                student_id, sender_role, sender_name, body, now, urgent,
                int(sender_role == "student"), int(sender_role == "psychologist"),
            ),
        )
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def messages_for(student_id: int, after_id: int = 0) -> list[dict]:
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE student_id = ? AND id > ? ORDER BY id",
            (student_id, after_id),
        ).fetchall()
    return [dict(r) for r in rows]


def mark_read(student_id: int, reader_role: str) -> None:
    column = {"student": "read_by_student", "psychologist": "read_by_psychologist"}[reader_role]
    with closing(_connect()) as conn, conn:
        conn.execute(f"UPDATE messages SET {column} = 1 WHERE student_id = ? AND {column} = 0", (student_id,))


def peer_read_upto(student_id: int, my_role: str) -> int:
    """Миний илгээсэн мессежүүдээс нөгөө тал уншсан хамгийн сүүлийн id (0 = алга)."""
    peer_column = {"student": "read_by_psychologist", "psychologist": "read_by_student"}[my_role]
    with closing(_connect()) as conn:
        row = conn.execute(
            f"SELECT MAX(id) FROM messages WHERE student_id = ? AND sender_role = ? AND {peer_column} = 1",
            (student_id, my_role),
        ).fetchone()
    return int(row[0] or 0)


def unread_count_student(student_id: int) -> int:
    with closing(_connect()) as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM messages WHERE student_id = ? AND read_by_student = 0",
            (student_id,),
        ).fetchone()[0]


def unread_count_psychologist(student_ids) -> int:
    ids = [int(i) for i in student_ids]
    if not ids:
        return 0
    marks = ",".join("?" * len(ids))
    with closing(_connect()) as conn:
        return conn.execute(
            f"SELECT COUNT(*) FROM messages WHERE read_by_psychologist = 0 AND student_id IN ({marks})",
            ids,
        ).fetchone()[0]


def threads_for(student_ids) -> list[dict]:
    """Сэтгэл зүйчийн жагсаалт: яаралтай → уншаагүй → сүүлийн мессежээр эрэмбэлнэ."""
    ids = [int(i) for i in student_ids]
    if not ids:
        return []
    marks = ",".join("?" * len(ids))
    with closing(_connect()) as conn:
        rows = conn.execute(
            f"""
            SELECT m.student_id,
                   MAX(m.id) AS last_id,
                   SUM(CASE WHEN m.read_by_psychologist = 0 THEN 1 ELSE 0 END) AS unread,
                   -- Яаралтай: сэтгэл зүйч сүүлд хариулснаас хойш яаралтай мессеж ирсэн бол
                   MAX(CASE WHEN m.urgent = 1 AND m.id > COALESCE((
                       SELECT MAX(r.id) FROM messages r
                       WHERE r.student_id = m.student_id AND r.sender_role = 'psychologist'
                   ), 0) THEN 1 ELSE 0 END) AS urgent
            FROM messages m
            WHERE m.student_id IN ({marks})
            GROUP BY m.student_id
            """,
            ids,
        ).fetchall()
        threads = []
        for r in rows:
            last = conn.execute("SELECT * FROM messages WHERE id = ?", (r["last_id"],)).fetchone()
            threads.append({
                "student_id": r["student_id"],
                "unread": r["unread"],
                "urgent": r["urgent"],
                "last_body": last["body"],
                "last_role": last["sender_role"],
                "last_at": last["created_at"],
                "last_id": r["last_id"],
            })
    threads.sort(key=lambda t: (-t["urgent"], -(t["unread"] > 0), -t["last_id"]))
    return threads


def delete_for_students(student_ids: Optional[list] = None) -> None:
    with closing(_connect()) as conn, conn:
        if student_ids is None:
            conn.execute("DELETE FROM messages")
        else:
            ids = [int(i) for i in student_ids]
            if ids:
                marks = ",".join("?" * len(ids))
                conn.execute(f"DELETE FROM messages WHERE student_id IN ({marks})", ids)
