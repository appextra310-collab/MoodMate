"""MoodMate-ийн өгөгдлийн сан (SQLite).

Хэрэглэгч, сурагчийн жагсаалт, өдрийн бүртгэл, хувийн тэмдэглэл, нойр,
уулзалтын хүсэлт болон аудитын лог энд хадгалагдана.

Анх ажиллахад data/ доторх CSV/JSON файлаас өгөгдлийг нэг удаа шилжүүлнэ.
CSV файлууд хөндөгдөхгүй (нөөц болон анхны өгөгдөл болж үлдэнэ).
students.csv доторх өмнөх өдрүүдийн үнэлгээ (туршилтын түүх) CSV-ээс уншигдсаар байна.
"""
import json
import os
import sqlite3
import stat
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

DATA = Path(__file__).parent / "data"
DB_PATH = Path(os.environ.get("MOODMATE_DB", DATA / "moodmate.sqlite3"))

ROLES = ("student", "psychologist", "teacher", "admin")
ROLE_NAMES = {"student": "Сурагч", "psychologist": "Сэтгэл зүйч", "teacher": "Багш", "admin": "Админ"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS schools (
    name TEXT PRIMARY KEY COLLATE NOCASE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS students (
    student_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    grade INTEGER,
    school TEXT NOT NULL,
    class TEXT NOT NULL,
    "group" TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'psychologist', 'teacher', 'admin')),
    student_id INTEGER REFERENCES students(student_id),
    school TEXT,
    class TEXT,
    "group" TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checkins (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    date TEXT NOT NULL,
    mood INTEGER NOT NULL CHECK (mood BETWEEN 1 AND 5),
    wants_talk INTEGER NOT NULL DEFAULT 0,
    feeling TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (student_id, date)
);
CREATE TABLE IF NOT EXISTS avatars (
    student_id INTEGER PRIMARY KEY,
    items TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL COLLATE NOCASE,
    ip TEXT NOT NULL,
    at TEXT NOT NULL,
    ok INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_login_attempts ON login_attempts (username, at);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    ip TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS password_resets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    username TEXT NOT NULL,
    role TEXT NOT NULL,
    school TEXT,
    note TEXT NOT NULL DEFAULT '',
    requested_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    handled_by TEXT,
    handled_at TEXT,
    ip TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS content (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    school TEXT NOT NULL,
    title TEXT NOT NULL,
    kind TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published')),
    body TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    audience TEXT NOT NULL DEFAULT 'all',
    attachment_url TEXT,
    attachment_name TEXT,
    attachment_path TEXT,
    attachment_size INTEGER
);
CREATE INDEX IF NOT EXISTS idx_content_school ON content (school, status);
CREATE TABLE IF NOT EXISTS student_journals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    entry_date TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    mood INTEGER NOT NULL CHECK (mood BETWEEN 1 AND 5),
    body TEXT NOT NULL DEFAULT '',
    drawing_data TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_student_journals_date ON student_journals (student_id, entry_date DESC, id DESC);
CREATE TABLE IF NOT EXISTS sleep_records (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    sleep_date TEXT NOT NULL,
    bedtime TEXT NOT NULL,
    wake_time TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes BETWEEN 60 AND 960),
    quality INTEGER NOT NULL CHECK (quality BETWEEN 1 AND 5),
    created_at TEXT NOT NULL,
    PRIMARY KEY (student_id, sleep_date)
);
CREATE TABLE IF NOT EXISTS trusted_contacts (
    student_id INTEGER PRIMARY KEY REFERENCES students(student_id),
    name TEXT NOT NULL,
    relationship TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    school TEXT NOT NULL,
    appointment_date TEXT NOT NULL,
    slot TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed', 'declined', 'cancelled')),
    created_at TEXT NOT NULL,
    handled_by TEXT,
    handled_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_appointments_school_date ON appointments (school, appointment_date, status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_appointments_active_slot
    ON appointments (school, appointment_date, slot)
    WHERE status IN ('pending', 'confirmed');
CREATE TABLE IF NOT EXISTS appointment_availability (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    school TEXT NOT NULL,
    psychologist_username TEXT NOT NULL,
    appointment_date TEXT NOT NULL,
    slot TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(school, psychologist_username, appointment_date, slot)
);
"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _restrict(path: Path) -> None:
    """Өгөгдлийн файлыг зөвхөн эзэмшигч уншиж бичих эрхтэй болгоно."""
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


@contextmanager
def connect():
    new = not DB_PATH.exists()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.executescript(SCHEMA)
        _add_columns(conn)
        if new:
            _restrict(DB_PATH)
        _migrate_from_files(conn)
        _sync_schools(conn)
        _ensure_staff(conn)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


USER_EXTRA_COLUMNS = {
    "recovery_hash": "TEXT",          # Нууц үг сэргээх кодын hash (код өөрөө хадгалагдахгүй)
    "recovery_salt": "TEXT",
    "recovery_created_at": "TEXT",
    "must_change": "INTEGER NOT NULL DEFAULT 0",  # Түр нууц үгээр орсон бол шинэ нууц үг заавал тохируулна
}


def _add_columns(conn: sqlite3.Connection) -> None:
    """Хуучин өгөгдлийн санд шинэ баганыг нэмнэ (өгөгдөл хөндөгдөхгүй)."""
    have = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    for name, kind in USER_EXTRA_COLUMNS.items():
        if name not in have:
            conn.execute(f"ALTER TABLE users ADD COLUMN {name} {kind}")
    if "group" not in have:
        conn.execute('ALTER TABLE users ADD COLUMN "group" TEXT')
    have = {r[1] for r in conn.execute("PRAGMA table_info(content)").fetchall()}
    if have and "audience" not in have:
        conn.execute("ALTER TABLE content ADD COLUMN audience TEXT NOT NULL DEFAULT 'all'")
    for name, kind in (
        ("attachment_url", "TEXT"),
        ("attachment_name", "TEXT"),
        ("attachment_path", "TEXT"),
        ("attachment_size", "INTEGER"),
    ):
        if have and name not in have:
            conn.execute(f"ALTER TABLE content ADD COLUMN {name} {kind}")
    _repair_legacy_attachment_names(conn)


def _repair_legacy_attachment_names(conn: sqlite3.Connection) -> None:
    """Older uploads could lose their dot/filename (secure_filename + Mongolian names)."""
    have = {r[1] for r in conn.execute("PRAGMA table_info(content)").fetchall()}
    if "attachment_name" not in have or "attachment_path" not in have:
        return
    for row in conn.execute(
        "SELECT id, attachment_name, attachment_path FROM content "
        "WHERE attachment_name IS NOT NULL OR attachment_path IS NOT NULL"
    ).fetchall():
        name = (row["attachment_name"] or "").strip()
        path = (row["attachment_path"] or "")
        if name and "." not in name and path:
            suffix = Path(path).suffix.lower()
            if not suffix:
                base = Path(path).name
                if "_" in base:
                    suffix = "." + base.rsplit("_", 1)[-1].lower()
            if suffix and suffix != ".":
                conn.execute("UPDATE content SET attachment_name=? WHERE id=?", (name + suffix, row["id"]))


def _migrate_from_files(conn: sqlite3.Connection) -> None:
    """CSV/JSON → SQLite. Нэг л удаа ажиллана (meta.migrated)."""
    if conn.execute("SELECT 1 FROM meta WHERE key = 'migrated'").fetchone():
        return
    students = DATA / "students.csv"
    if students.exists():
        roster = pd.read_csv(students, encoding="utf-8").drop_duplicates("student_id")
        conn.executemany(
            'INSERT OR IGNORE INTO students (student_id, name, grade, school, class, "group") VALUES (?, ?, ?, ?, ?, ?)',
            [(int(r["student_id"]), str(r["name"]), int(r["grade"]), str(r["school"]), str(r["class"]), str(r["group"]))
             for r in roster.to_dict("records")],
        )
    users = DATA / "users.csv"
    if users.exists():
        for r in pd.read_csv(users, encoding="utf-8").to_dict("records"):
            sid = None if pd.isna(r.get("student_id")) else int(r["student_id"])
            conn.execute(
                "INSERT OR IGNORE INTO users (user_id, username, password_hash, salt, role, student_id, school, active, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
                (str(r["user_id"]), str(r["username"]), str(r["password_hash"]), str(r["salt"]),
                 r["role"], sid, None if pd.isna(r.get("school")) else r["school"], _now()),
            )
    checkins = DATA / "checkins.csv"
    if checkins.exists():
        c = pd.read_csv(checkins, encoding="utf-8")
        if "feeling" not in c.columns:
            c["feeling"] = ""
        conn.executemany(
            "INSERT OR REPLACE INTO checkins (student_id, date, mood, wants_talk, feeling) VALUES (?, ?, ?, ?, ?)",
            [(int(r.student_id), str(r.date)[:10], int(r.mood), int(r.wants_talk),
              "" if pd.isna(r.feeling) else str(r.feeling)) for r in c.itertuples()],
        )
    avatars = DATA / "avatar_customizations.json"
    if avatars.exists():
        data = json.loads(avatars.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            for sid, value in data.items():
                conn.execute("INSERT OR IGNORE INTO avatars (student_id, items) VALUES (?, ?)",
                             (int(sid), json.dumps(value, ensure_ascii=False)))
    _seed_staff(conn)
    conn.execute("INSERT INTO meta (key, value) VALUES ('migrated', ?)", (_now(),))


def _sync_schools(conn: sqlite3.Connection) -> None:
    """CSV/хуучин DB-аас үлдсэн сургуульүүдийг schools table-д нэг удаа синк хийнэ."""
    names = set()
    names.update(r[0] for r in conn.execute(
        "SELECT DISTINCT school FROM students WHERE school IS NOT NULL AND TRIM(school) <> ''"
    ).fetchall())
    names.update(r[0] for r in conn.execute(
        "SELECT DISTINCT school FROM users WHERE school IS NOT NULL AND TRIM(school) <> ''"
    ).fetchall())
    now = _now()
    conn.executemany(
        "INSERT OR IGNORE INTO schools (name, created_at) VALUES (?, ?)",
        [(str(name).strip(), now) for name in names if str(name).strip()],
    )


_STAFF_CHECKED = set()


def _ensure_staff(conn: sqlite3.Connection) -> None:
    """Өмнөх хувилбараас үлдсэн сан дээр туршилтын багш/админ данс байхгүй бол нэмнэ (байгааг хөндөхгүй)."""
    key = str(DB_PATH)
    if key in _STAFF_CHECKED:
        return
    _seed_staff(conn)
    _seed_content(conn)
    _STAFF_CHECKED.add(key)


def _seed_content(conn: sqlite3.Connection) -> None:
    """Сургууль бүрт нэг жишээ агуулга (шууд сайтын «Амьсгалын дасгал 4-4-4»). Нэг л удаа нэмнэ."""
    if conn.execute("SELECT 1 FROM meta WHERE key = 'content_seeded'").fetchone():
        return
    for school in [r[0] for r in conn.execute("SELECT DISTINCT school FROM students ORDER BY school")]:
        conn.execute(
            "INSERT INTO content (school, title, kind, status, body, author, created_at, updated_at)"
            " VALUES (?, ?, ?, 'published', ?, 'MoodMate', ?, ?)",
            (school, "Амьсгалын дасгал 4-4-4", "Дасгал",
             "Түгшүүр мэдэрсэн үедээ Мүүди-тэй хамт 4-4-4 хэмнэлээр амьсгалын дасгал хийгээд үзээрэй.", _now(), _now()),
        )
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('content_seeded', '1')")


def _seed_staff(conn: sqlite3.Connection) -> None:
    """Туршилтын админ ба багш нарын данс (нууц үг demo1234). Бодит ашиглалтад заавал солино."""
    from auth import make_password_hash
    staff = [
        ("admin", "admin", None, None),
        ("t1", "teacher", "Сургуулийн №1", "7А"),
        ("t2", "teacher", "Сургуулийн №2", "7А"),
        ("Bolormaa", "teacher", "Сургуулийн №1", "11В"),
    ]
    for username, role, school, klass in staff:
        digest, salt = make_password_hash("demo1234")
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id, username, password_hash, salt, role, school, class, active, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (username, username, digest, salt, role, school, klass, _now()),
        )


# ------------------------------------------------------------------ хэрэглэгч
def get_user(username: str) -> Optional[dict]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: str) -> Optional[dict]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def list_users() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT u.user_id, u.username, u.role, u.student_id, u.school, u.class, u.active, u.created_at,"
            " s.name AS student_name, s.class AS student_class, s.\"group\" AS student_group"
            " FROM users u LEFT JOIN students s ON s.student_id = u.student_id"
            " ORDER BY CASE u.role WHEN 'admin' THEN 0 WHEN 'psychologist' THEN 1 WHEN 'teacher' THEN 2 ELSE 3 END,"
            " u.school, u.username"
        ).fetchall()
    return [dict(r) for r in rows]


def schools() -> list[str]:
    with connect() as conn:
        rows = conn.execute("SELECT name FROM schools ORDER BY name COLLATE NOCASE").fetchall()
    return [r[0] for r in rows if r[0]]


def add_school(name: str) -> str:
    name = (name or "").strip()
    if not name or len(name) > 120:
        raise ValueError("Сургуулийн нэр 1–120 тэмдэгт байна.")
    with connect() as conn:
        if conn.execute("SELECT 1 FROM schools WHERE name = ? COLLATE NOCASE", (name,)).fetchone():
            raise ValueError("Ийм нэртэй сургууль аль хэдийн бүртгэлтэй байна.")
        conn.execute("INSERT INTO schools (name, created_at) VALUES (?, ?)", (name, _now()))
    return name


def create_user(username: str, password: str, role: str, school: Optional[str] = None,
                klass: Optional[str] = None, student: Optional[dict] = None) -> dict:
    """Шинэ данс. Сурагч бол student={'name','class','group'} өгнө."""
    from auth import make_password_hash
    username = username.strip()
    if role not in ROLES:
        raise ValueError("Үүрэг буруу байна.")
    if not username or len(username) > 254:
        raise ValueError("Хэрэглэгчийн нэр 1–254 тэмдэгт байна.")
    if len(password) < 8:
        raise ValueError("Нууц үг дор хаяж 8 тэмдэгт байна.")
    if role != "admin" and not school:
        raise ValueError("Сургууль сонгоно уу.")
    if role == "teacher" and not klass:
        raise ValueError("Багшийн ангийг оруулна уу.")
    digest, salt = make_password_hash(password)
    with connect() as conn:
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            raise ValueError("Ийм нэртэй хэрэглэгч аль хэдийн байна.")
        student_id = None
        if role == "student":
            if not student or not student.get("name") or not student.get("class") or not student.get("group"):
                raise ValueError("Сурагчийн нэр, анги, бүлгийг оруулна уу.")
            student_id = (conn.execute("SELECT COALESCE(MAX(student_id), 0) + 1 FROM students").fetchone()[0])
            grade = int("".join(ch for ch in student["class"] if ch.isdigit()) or 0)
            conn.execute('INSERT INTO students (student_id, name, grade, school, class, "group") VALUES (?, ?, ?, ?, ?, ?)',
                         (student_id, student["name"].strip(), grade, school, student["class"].strip(), student["group"].strip()))
        conn.execute(
            "INSERT INTO users (user_id, username, password_hash, salt, role, student_id, school, class, active, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (username, username, digest, salt, role, student_id, None if role == "admin" else school,
             klass if role == "teacher" else None, _now()),
        )
    return get_user(username)


def set_password(user_id: str, password: str) -> None:
    from auth import make_password_hash
    if len(password) < 8:
        raise ValueError("Нууц үг дор хаяж 8 тэмдэгт байна.")
    digest, salt = make_password_hash(password)
    with connect() as conn:
        conn.execute("UPDATE users SET password_hash = ?, salt = ? WHERE user_id = ?", (digest, salt, user_id))


def set_must_change(user_id: str, value: bool) -> None:
    with connect() as conn:
        conn.execute("UPDATE users SET must_change = ? WHERE user_id = ?", (int(value), user_id))


# ------------------------------------------------------------------ нууц үг сэргээх
RECOVERY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # Андуурагддаг 0/O, 1/I/L-гүй
TEMP_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def normalize_code(code: str) -> str:
    return "".join(ch for ch in (code or "").upper() if ch.isalnum())


def new_recovery_code(user_id: str) -> str:
    """Шинэ сэргээх код үүсгэж hash-ийг нь хадгална. Кодыг зөвхөн нэг удаа харуулна."""
    import secrets
    from auth import make_password_hash
    raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(12))
    digest, salt = make_password_hash(raw)
    with connect() as conn:
        conn.execute("UPDATE users SET recovery_hash = ?, recovery_salt = ?, recovery_created_at = ? WHERE user_id = ?",
                      (digest, salt, _now(), user_id))
    return "-".join(raw[i:i + 4] for i in range(0, 12, 4))


def check_recovery_code(username: str, code: str) -> Optional[dict]:
    from auth import verify_password
    user = get_user(username or "")
    raw = normalize_code(code)
    if not user or not user["active"] or not user.get("recovery_hash") or len(raw) != 12:
        return None
    return user if verify_password(raw, user["recovery_hash"], user["recovery_salt"]) else None


def temp_password() -> str:
    import secrets
    raw = "".join(secrets.choice(TEMP_ALPHABET) for _ in range(10))
    return f"{raw[:5]}-{raw[5:]}"


def create_reset_request(username: str, note: str, ip: str) -> bool:
    """Сэтгэл зүйч/админд нууц үг сэргээх хүсэлт. Данс байхгүй бол юу ч хийхгүй (гаднаас ялгагдахгүй)."""
    user = get_user(username or "")
    if not user or not user["active"]:
        return False
    with connect() as conn:
        if conn.execute("SELECT 1 FROM password_resets WHERE user_id = ? AND status = 'open'", (user["user_id"],)).fetchone():
            return True
        conn.execute(
            "INSERT INTO password_resets (user_id, username, role, school, note, requested_at, ip) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user["user_id"], user["username"], user["role"], user.get("school"), (note or "")[:300], _now(), ip),
        )
    return True


def reset_requests(school: Optional[str] = None, roles: Optional[Iterable[str]] = None, status: str = "open") -> list[dict]:
    sql = ("SELECT r.*, s.name AS student_name, s.class AS student_class, s.\"group\" AS student_group"
           " FROM password_resets r LEFT JOIN users u ON u.user_id = r.user_id"
           " LEFT JOIN students s ON s.student_id = u.student_id WHERE 1 = 1")
    args: list = []
    if status != "all":
        sql += " AND r.status = ?"; args.append(status)
    if school is not None:
        sql += " AND r.school = ?"; args.append(school)
    if roles is not None:
        roles = list(roles)
        sql += f" AND r.role IN ({','.join('?' * len(roles))})"; args.extend(roles)
    sql += " ORDER BY r.requested_at DESC"
    with connect() as conn:
        return [dict(r) for r in conn.execute(sql, args).fetchall()]


def get_reset_request(request_id: int) -> Optional[dict]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM password_resets WHERE id = ?", (request_id,)).fetchone()
    return dict(row) if row else None


def close_reset_request(request_id: int, actor: str, status: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE password_resets SET status = ?, handled_by = ?, handled_at = ? WHERE id = ?",
                     (status, actor, _now(), request_id))


def set_username(user_id: str, username: str) -> None:
    """Нэвтрэх нэр солих. Давхардвал ValueError."""
    username = username.strip()
    with connect() as conn:
        taken = conn.execute(
            "SELECT 1 FROM users WHERE username = ? AND user_id <> ?", (username, user_id)
        ).fetchone()
        if taken:
            raise ValueError("Энэ нэвтрэх нэрийг өөр хүн ашиглаж байна.")
        conn.execute("UPDATE users SET username = ? WHERE user_id = ?", (username, user_id))


def set_active(user_id: str, active: bool) -> None:
    with connect() as conn:
        conn.execute("UPDATE users SET active = ? WHERE user_id = ?", (int(active), user_id))


def list_teachers(school: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            'SELECT user_id, username, school, class, "group", active, must_change, created_at FROM users'
            " WHERE role = 'teacher' AND school = ? ORDER BY class, \"group\", username", (school,)).fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------ агуулга
CONTENT_KINDS = ("Зөвлөгөө", "Нийтлэл", "Дасгал", "Тест")
CONTENT_STATUS = {"draft": "Ноорог", "published": "Нийтэлсэн"}
# Хэнд харагдах: all = сурагчид + нийтэд нээлттэй нүүр хуудас, students = зөвхөн сурагчид,
# parents = нүүр хуудасны «Эцэг эхчүүдэд» хэсэг болон /parents хуудас.
CONTENT_AUDIENCE = {"all": "Сурагчид ба нүүр хуудас", "students": "Зөвхөн сурагчид", "parents": "Эцэг эхчүүдэд"}


def list_content(school: str, published_only: bool = False, audiences: Optional[Iterable[str]] = None) -> list[dict]:
    q, args = "SELECT * FROM content WHERE school = ?", [school]
    if published_only:
        q += " AND status = 'published'"
    if audiences is not None:
        aud = list(audiences)
        q += " AND audience IN (%s)" % ",".join("?" * len(aud))
        args += aud
    with connect() as conn:
        items = [dict(r) for r in conn.execute(q + " ORDER BY updated_at DESC, id DESC", args).fetchall()]
    for item in items:
        item["attachment_kind"] = _attachment_kind(item.get("attachment_name") or "")
    return items


def _attachment_kind(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg"}:
        return "image"
    if ext in {".mp4", ".webm", ".mov", ".m4v", ".ogg"}:
        return "video"
    return ""


def attachment_kind(name: str) -> str:
    return _attachment_kind(name)


def public_content(audience: str, limit: int = 6) -> list[dict]:
    """Нийтэд нээлттэй хуудсанд: бүх сургуулийн нийтэлсэн агуулга, ижил гарчиг+агуулгыг нэг удаа."""
    with connect() as conn:
        rows = conn.execute("SELECT kind, title, body, attachment_url, attachment_name, attachment_path, attachment_size,"
                            " MAX(id) AS id, MAX(updated_at) AS updated_at FROM content"
                            " WHERE status = 'published' AND audience = ? GROUP BY kind, title, body,"
                            " attachment_url, attachment_name, attachment_path, attachment_size"
                            " ORDER BY updated_at DESC LIMIT ?", (audience, limit)).fetchall()
        items = [dict(r) for r in rows]
    for item in items:
        item["attachment_kind"] = _attachment_kind(item.get("attachment_name") or "")
    return items


def get_content(content_id: int) -> Optional[dict]:
    with connect() as conn:
        r = conn.execute("SELECT * FROM content WHERE id = ?", (content_id,)).fetchone()
        return dict(r) if r else None


def save_content(school: str, author: str, title: str, kind: str, status: str, body: str,
                 content_id: Optional[int] = None, audience: str = "all",
                 attachment_url: str = "", attachment_name: str = "",
                 attachment_path: str = "", attachment_size: Optional[int] = None) -> int:
    with connect() as conn:
        if content_id:
            conn.execute("UPDATE content SET title=?, kind=?, status=?, body=?, author=?, audience=?, attachment_url=?,"
                         " attachment_name=?, attachment_path=?, attachment_size=?, updated_at=? WHERE id=? AND school=?",
                         (title, kind, status, body, author, audience, attachment_url, attachment_name,
                          attachment_path, attachment_size, _now(), content_id, school))
            return content_id
        cur = conn.execute("INSERT INTO content (school, title, kind, status, body, author, audience, attachment_url,"
                           " attachment_name, attachment_path, attachment_size, created_at, updated_at)"
                           " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (school, title, kind, status, body, author, audience, attachment_url, attachment_name,
                            attachment_path, attachment_size, _now(), _now()))
        return int(cur.lastrowid)


def delete_content(content_id: int, school: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM content WHERE id = ? AND school = ?", (content_id, school))


def set_assignment(user_id: str, school: Optional[str], klass: Optional[str]) -> None:
    with connect() as conn:
        role = conn.execute("SELECT role FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not role:
            raise ValueError("Хэрэглэгч олдсонгүй.")
        if role[0] in ("admin", "student"):
            raise ValueError("Зөвхөн сэтгэл зүйч, багшийн хуваарилалтыг өөрчилнө.")
        if not school:
            raise ValueError("Сургууль сонгоно уу.")
        if role[0] == "teacher" and not klass:
            raise ValueError("Багшийн ангийг оруулна уу.")
        conn.execute("UPDATE users SET school = ?, class = ? WHERE user_id = ?",
                     (school, klass if role[0] == "teacher" else None, user_id))


def set_teacher_group(user_id: str, group: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE users SET \"group\" = ? WHERE user_id = ?", (group, user_id))


# ------------------------------------------------------------------ нэвтрэх оролдлого
LOCK_LIMIT = 5
LOCK_MINUTES = 15


def record_login(username: str, ip: str, ok: bool) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO login_attempts (username, ip, at, ok) VALUES (?, ?, ?, ?)",
                     (username.strip()[:254], ip[:64], _now(), int(ok)))
        cutoff = (datetime.now() - timedelta(days=30)).isoformat(timespec="seconds")
        conn.execute("DELETE FROM login_attempts WHERE at < ?", (cutoff,))


def is_locked(username: str) -> bool:
    """Сүүлийн 15 минутад 5 удаа буруу оролдвол түр түгжинэ (амжилттай нэвтэрснээс хойших)."""
    since = (datetime.now() - timedelta(minutes=LOCK_MINUTES)).isoformat(timespec="seconds")
    with connect() as conn:
        last_ok = conn.execute("SELECT MAX(at) FROM login_attempts WHERE username = ? AND ok = 1",
                               (username.strip(),)).fetchone()[0]
        start = max(since, last_ok or "")
        fails = conn.execute("SELECT COUNT(*) FROM login_attempts WHERE username = ? AND ok = 0 AND at > ?",
                             (username.strip(), start)).fetchone()[0]
    return fails >= LOCK_LIMIT


# ------------------------------------------------------------------ аудит
def audit(actor: str, action: str, detail: str = "", ip: str = "") -> None:
    with connect() as conn:
        conn.execute("INSERT INTO audit_log (at, actor, action, detail, ip) VALUES (?, ?, ?, ?, ?)",
                     (_now(), actor[:64], action[:64], detail[:500], ip[:64]))


def recent_actions(action: str, ip: str, minutes: int) -> int:
    since = (datetime.now() - timedelta(minutes=minutes)).isoformat(timespec="seconds")
    with connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM audit_log WHERE action = ? AND ip = ? AND at > ?",
                            (action, ip, since)).fetchone()[0]


def audit_entries(limit: int = 200) -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------ сурагч, бүртгэл
def roster() -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql_query('SELECT student_id, name, grade, school, class, "group" FROM students', conn)


def checkins_frame() -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql_query("SELECT student_id, date, mood, wants_talk, feeling FROM checkins", conn)


def upsert_checkin(student_id: int, date: str, mood: int, wants_talk: bool, feeling: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO checkins (student_id, date, mood, wants_talk, feeling) VALUES (?, ?, ?, ?, ?)",
            (int(student_id), date[:10], int(mood), int(wants_talk), feeling),
        )


def save_journal_entry(student_id: int, entry_date: str, title: str, mood: int,
                       body: str, drawing_data: str) -> int:
    if not 1 <= int(mood) <= 5:
        raise ValueError("Мэдрэмжийн үнэлгээ сонгоно уу.")
    if len(title) > 120 or len(body) > 2000 or len(drawing_data) > 350_000:
        raise ValueError("Тэмдэглэлийн хэмжээ хэтэрсэн байна.")
    if not body.strip() and not drawing_data:
        raise ValueError("Бичих эсвэл зураг зурах хэсгээ бөглөнө үү.")
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO student_journals (student_id, entry_date, title, mood, body, drawing_data, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (int(student_id), entry_date, title.strip(), int(mood), body.strip(), drawing_data, _now()),
        )
        return int(cur.lastrowid)


def journal_entries(student_id: int, limit: int = 7) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, entry_date, title, mood, body, drawing_data, created_at"
            " FROM student_journals WHERE student_id = ? ORDER BY entry_date DESC, id DESC LIMIT ?",
            (int(student_id), max(1, min(int(limit), 100))),
        ).fetchall()
    return [dict(row) for row in rows]


def journal_counts(student_id: int, month: str) -> tuple[int, int]:
    with connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*), SUM(CASE WHEN substr(entry_date, 1, 7) = ? THEN 1 ELSE 0 END)"
            " FROM student_journals WHERE student_id = ?",
            (month, int(student_id)),
        ).fetchone()
    return int(row[0] or 0), int(row[1] or 0)


def delete_journal_entry(entry_id: int, student_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute(
            "DELETE FROM student_journals WHERE id = ? AND student_id = ?",
            (int(entry_id), int(student_id)),
        )
    return cur.rowcount == 1


def save_sleep_record(student_id: int, sleep_date: str, bedtime: str, wake_time: str,
                      duration_minutes: int, quality: int) -> None:
    if not 60 <= int(duration_minutes) <= 960:
        raise ValueError("Нойрны үргэлжлэх хугацаа 1–16 цагийн хооронд байна.")
    if not 1 <= int(quality) <= 5:
        raise ValueError("Нойрны чанараа сонгоно уу.")
    with connect() as conn:
        conn.execute(
            "INSERT INTO sleep_records (student_id, sleep_date, bedtime, wake_time, duration_minutes, quality, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(student_id, sleep_date) DO UPDATE SET bedtime=excluded.bedtime,"
            " wake_time=excluded.wake_time, duration_minutes=excluded.duration_minutes,"
            " quality=excluded.quality, created_at=excluded.created_at",
            (int(student_id), sleep_date, bedtime, wake_time, int(duration_minutes), int(quality), _now()),
        )


def sleep_record(student_id: int, sleep_date: str) -> Optional[dict]:
    with connect() as conn:
        row = conn.execute(
            "SELECT sleep_date, bedtime, wake_time, duration_minutes, quality"
            " FROM sleep_records WHERE student_id = ? AND sleep_date = ?",
            (int(student_id), sleep_date),
        ).fetchone()
    return dict(row) if row else None


def sleep_history(student_id: int, limit: int = 7) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT sleep_date, bedtime, wake_time, duration_minutes, quality"
            " FROM sleep_records WHERE student_id = ? ORDER BY sleep_date DESC LIMIT ?",
            (int(student_id), max(1, min(int(limit), 100))),
        ).fetchall()
    return [dict(row) for row in rows]


def save_trusted_contact(student_id: int, name: str, relationship: str, phone: str) -> None:
    if not name.strip() or len(name.strip()) > 80:
        raise ValueError("Холбоо барих хүний нэрийг 1–80 тэмдэгтээр оруулна уу.")
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(phone) > 24 or len(digits) < 7 or any(ch not in "+0123456789()- " for ch in phone):
        raise ValueError("Утасны дугаараа зөв оруулна уу.")
    if len(relationship) > 40:
        raise ValueError("Хамаарлын нэр 40 тэмдэгтээс хэтэрч болохгүй.")
    with connect() as conn:
        conn.execute(
            "INSERT INTO trusted_contacts (student_id, name, relationship, phone, updated_at)"
            " VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT(student_id) DO UPDATE SET name=excluded.name,"
            " relationship=excluded.relationship, phone=excluded.phone, updated_at=excluded.updated_at",
            (int(student_id), name.strip(), relationship.strip(), phone.strip(), _now()),
        )


def trusted_contact(student_id: int) -> Optional[dict]:
    with connect() as conn:
        row = conn.execute(
            "SELECT name, relationship, phone, updated_at FROM trusted_contacts WHERE student_id = ?",
            (int(student_id),),
        ).fetchone()
    return dict(row) if row else None


def trusted_contacts_for_school(school: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT c.student_id, c.name, c.relationship, c.phone, c.updated_at,"
            " s.name AS student_name, s.class AS student_class, s.\"group\" AS student_group"
            " FROM trusted_contacts c JOIN students s ON s.student_id = c.student_id"
            " WHERE s.school = ? ORDER BY s.class, s.name",
            (school,),
        ).fetchall()
    return [dict(row) for row in rows]


def delete_trusted_contact(student_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM trusted_contacts WHERE student_id = ?", (int(student_id),))


def booked_appointment_slots(school: str, appointment_date: str) -> set[str]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT slot FROM appointments WHERE school = ? AND appointment_date = ?"
            " AND status IN ('pending', 'confirmed')",
            (school, appointment_date),
        ).fetchall()
    return {str(row[0]) for row in rows}


def create_appointment(student_id: int, school: str, appointment_date: str, slot: str) -> int:
    try:
        with connect() as conn:
            student = conn.execute(
                "SELECT 1 FROM students WHERE student_id = ? AND school = ?",
                (int(student_id), school),
            ).fetchone()
            if not student:
                raise ValueError("Сурагчийн сургуулийн мэдээлэл тохирохгүй байна.")
            cur = conn.execute(
                "INSERT INTO appointments (student_id, school, appointment_date, slot, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (int(student_id), school, appointment_date, slot, _now()),
            )
            return int(cur.lastrowid)
    except sqlite3.IntegrityError:
        if slot in booked_appointment_slots(school, appointment_date):
            raise ValueError("Энэ цаг аль хэдийн хүсэлттэй байна. Өөр цаг сонгоно уу.") from None
        raise


def student_appointments(student_id: int, limit: int = 30) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, appointment_date, slot, status, created_at"
            " FROM appointments WHERE student_id = ? ORDER BY appointment_date DESC, slot DESC LIMIT ?",
            (int(student_id), max(1, min(int(limit), 100))),
        ).fetchall()
    return [dict(row) for row in rows]


def school_appointments(school: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT a.id, a.student_id, a.appointment_date, a.slot, a.status, a.created_at,"
            " a.handled_by, a.handled_at, s.name AS student_name, s.class AS student_class,"
            " s.\"group\" AS student_group"
            " FROM appointments a JOIN students s ON s.student_id = a.student_id"
            " WHERE a.school = ? ORDER BY CASE a.status WHEN 'pending' THEN 0 WHEN 'confirmed' THEN 1 ELSE 2 END,"
            " a.appointment_date, a.slot",
            (school,),
        ).fetchall()
    return [dict(row) for row in rows]


def update_appointment(appointment_id: int, school: str, status: str, handled_by: str) -> bool:
    if status not in ("confirmed", "declined"):
        raise ValueError("Цагийн хүсэлтийн төлөв буруу байна.")
    with connect() as conn:
        cur = conn.execute(
            "UPDATE appointments SET status = ?, handled_by = ?, handled_at = ?"
            " WHERE id = ? AND school = ? AND status = 'pending'",
            (status, handled_by[:64], _now(), int(appointment_id), school),
        )
    return cur.rowcount == 1


def cancel_appointment(appointment_id: int, student_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute(
            "UPDATE appointments SET status = 'cancelled'"
            " WHERE id = ? AND student_id = ? AND status IN ('pending', 'confirmed')",
            (int(appointment_id), int(student_id)),
        )
    return cur.rowcount == 1


def psychologist_availability(school: str, username: str, from_date: Optional[str] = None) -> list[dict]:
    q = ("SELECT id, appointment_date, slot, psychologist_username FROM appointment_availability "
         "WHERE school = ? AND psychologist_username = ?")
    args = [school, username]
    if from_date:
        q += " AND appointment_date >= ?"
        args.append(from_date)
    q += " ORDER BY appointment_date, slot"
    with connect() as conn:
        rows = conn.execute(q, args).fetchall()
    return [dict(r) for r in rows]


def school_availability(school: str, from_date: Optional[str] = None) -> list[dict]:
    q = "SELECT appointment_date, slot FROM appointment_availability WHERE school = ?"
    args = [school]
    if from_date:
        q += " AND appointment_date >= ?"
        args.append(from_date)
    q += " GROUP BY appointment_date, slot ORDER BY appointment_date, slot"
    with connect() as conn:
        rows = conn.execute(q, args).fetchall()
    return [dict(r) for r in rows]


def add_availability(school: str, username: str, appointment_date: str, slot: str) -> bool:
    with connect() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO appointment_availability "
            "(school, psychologist_username, appointment_date, slot, created_at) VALUES (?, ?, ?, ?, ?)",
            (school, username, appointment_date, slot, _now()),
        )
    return cur.rowcount > 0


def add_availability_many(school: str, username: str, dates: Iterable[str], slots: Iterable[str]) -> int:
    added = 0
    with connect() as conn:
        for appointment_date in dates:
            for slot in slots:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO appointment_availability "
                    "(school, psychologist_username, appointment_date, slot, created_at) VALUES (?, ?, ?, ?, ?)",
                    (school, username, appointment_date, slot, _now()),
                )
                added += cur.rowcount
    return added


def delete_availability(school: str, username: str, availability_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute(
            "DELETE FROM appointment_availability WHERE id = ? AND school = ? AND psychologist_username = ?",
            (int(availability_id), school, username),
        )
    return cur.rowcount > 0


def delete_checkins(student_ids: Optional[Iterable[int]] = None) -> None:
    with connect() as conn:
        if student_ids is None:
            conn.execute("DELETE FROM checkins")
        else:
            ids = [int(x) for x in student_ids]
            conn.executemany("DELETE FROM checkins WHERE student_id = ?", [(x,) for x in ids])


def get_avatar(student_id: int) -> Optional[dict]:
    with connect() as conn:
        row = conn.execute("SELECT items FROM avatars WHERE student_id = ?", (int(student_id),)).fetchone()
    return json.loads(row[0]) if row else None


def put_avatar(student_id: int, value: dict) -> None:
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO avatars (student_id, items) VALUES (?, ?)",
                     (int(student_id), json.dumps(value, ensure_ascii=False)))
