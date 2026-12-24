import base64
import binascii
import hmac
import os
import mimetypes
import re
import secrets
import uuid
from urllib.parse import urlparse
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
import pandas as pd
from PIL import Image
from werkzeug.utils import secure_filename
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    Response,
    send_from_directory,
    jsonify,
    session,
    url_for,
)

import chat
import db
import export
from auth import authenticate
from charts import mood_chart
from feelings import FAMILIES, FEELINGS, feelings_of
from logic import (
    DATA,
    analyze,
    count_checkin_days,
    demo_today,
    load_avatar_customization,
    load_data,
    reset_checkins,
    save_avatar_customization,
    save_checkin,
)
from mascot import (
    ACCESSORY_CATALOG,
    FAMILY_COLOR,
    FAMILY_EXPR,
    FEELING_EXPR,
    EXPRESSION_SPRITES,
    SLOT_LABELS,
    anim_for,
    mascot_inline,
    wardrobe_items,
)


BASE_DIR = Path(__file__).resolve().parent
app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
)
UPLOAD_ROOT = BASE_DIR / "data" / "uploads"
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
SPRITE_DIR = BASE_DIR / "assets" / "mudi" / "expressions"
SECRET_FILE = BASE_DIR / "data" / ".secret_key"


def _safe_upload_filename(filename: str) -> str:
    filename = Path(filename or "").name.replace("\\", "_").replace("/", "_").strip()
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", filename)
    filename = re.sub(r"\s+", " ", filename).strip(" .")
    return filename[:180] or "file"


def _load_secret_key() -> str:
    """MOODMATE_SECRET_KEY байвал түүнийг, үгүй бол санамсаргүй түлхүүр үүсгэж хадгална."""
    env_key = os.environ.get("MOODMATE_SECRET_KEY")
    if env_key:
        return env_key
    if SECRET_FILE.exists():
        return SECRET_FILE.read_text(encoding="utf-8").strip()
    key = secrets.token_hex(32)
    SECRET_FILE.write_text(key, encoding="utf-8")
    try:
        os.chmod(SECRET_FILE, 0o600)
    except OSError:
        pass
    return key


app.secret_key = _load_secret_key()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # PythonAnywhere HTTPS-ээр ажилладаг. Локал http дээр туршихдаа MOODMATE_SECURE_COOKIES=0 болгоно.
    SESSION_COOKIE_SECURE=os.environ.get("MOODMATE_SECURE_COOKIES", "1") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=1024 * 1024 * 1024,
)
WEEKDAY_SHORT = ["Дав", "Мяг", "Лха", "Пүр", "Баа", "Бям", "Ням"]
ROLE_HOME = {"student": "student", "psychologist": "psychologist", "teacher": "teacher", "admin": "admin"}
APPOINTMENT_SLOTS = ("08:50", "09:50", "10:50", "13:50", "14:50", "16:50")
JOURNAL_MOOD_LABELS = {
    1: "Маш муу",
    2: "Муу",
    3: "Дунд зэрэг",
    4: "Сайн",
    5: "Маш сайн",
}
SLEEP_QUALITY = {
    1: "Маш муу",
    2: "Муу",
    3: "Дундаж",
    4: "Сайн",
    5: "Маш сайн",
}


def client_ip() -> str:
    return (request.headers.get("X-Real-IP") or request.remote_addr or "")[:64]


def log(action: str, detail: str = "") -> None:
    user = current_user()
    db.audit(user["username"] if user else "-", action, detail, client_ip())


def current_user():
    return session.get("user")


def csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


def school_students(school: str) -> pd.DataFrame:
    students = db.roster()
    cols = ["student_id", "name", "class", "group"]
    return students[students["school"] == school][cols].drop_duplicates("student_id")


def with_unrecorded(res: pd.DataFrame, school: str) -> pd.DataFrame:
    """Нэг ч бүртгэлгүй (жишээ нь шинээр нэмсэн) сурагчдыг "Мэдээлэл дутуу" гэж нэмнэ."""
    roster = db.roster()
    roster = roster[roster["school"] == school]
    missing = roster[~roster["student_id"].isin(res["student_id"] if len(res) else [])]
    if missing.empty:
        return res
    extra = missing.assign(wants_talk=0, baseline_mean=None, baseline_sd=None, recent_mean=None, z=None,
                           low_streak=0, level="Мэдээлэл дутуу", reason="Одоогоор бүртгэл алга.")
    return pd.concat([res, extra[[c for c in res.columns if c in extra.columns]]], ignore_index=True)


def student_name(student_id: int) -> str:
    students = db.roster()
    rows = students[students["student_id"] == student_id]
    return rows["name"].iloc[0] if len(rows) else f"Сурагч {student_id}"


@app.context_processor
def inject_chat_unread():
    user = current_user()
    if not user:
        return {}
    try:
        if user["role"] == "student":
            count = chat.unread_count_student(int(user["student_id"]))
        elif user["role"] == "psychologist":
            count = chat.unread_count_psychologist(school_students(user["school"])["student_id"])
        else:
            count = 0
    except Exception:  # чат ажиллахгүй байсан ч бусад хуудас унахгүй
        count = 0
    resets_open = 0
    try:
        if user["role"] in RESET_ROLES:
            resets_open = len(db.reset_requests(school=user["school"] if user["role"] == "psychologist" else None,
                                                roles=RESET_ROLES[user["role"]]))
    except Exception:
        resets_open = 0
    appointment_requests_open = 0
    if user and user["role"] == "psychologist":
        try:
            appointment_requests_open = sum(
                1 for item in db.school_appointments(user["school"]) if item["status"] == "pending"
            )
        except Exception:
            appointment_requests_open = 0
    return {"chat_unread": count, "reset_count": resets_open,
            "appointment_request_count": appointment_requests_open}


def sprite_url(name: str) -> str:
    return url_for("mudi_sprite", name=name)


def mascot(expr, color, size, css_class="", accessories=()):
    return mascot_inline(expr, color, size, css_class, accessories, sprite_url)


@app.before_request
def check_csrf_and_login():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        if not hmac.compare_digest(sent, session.get("csrf_token", "")):
            abort(400, "CSRF token буруу байна. Хуудсаа дахин ачаалаад оролдоно уу.")
    user = current_user()
    if user is not None:
        # Данс идэвхгүй болсон эсвэл үүрэг/сургууль өөрчлөгдсөн бол шууд мөрдөгдөнө.
        fresh = db.get_user_by_id(str(user.get("user_id", "")))
        if not fresh or not fresh["active"]:
            session.clear()
            user = None
        else:
            latest = {k: fresh.get(k) for k in ("user_id", "username", "role", "student_id", "school", "class")}
            # Өөрчлөгдсөн үед л бичнэ: тэгэхгүй бол зураг, sw.js зэрэг зэрэгцээ хүсэлт бүр
            # cookie-г дахин бичиж, шинэ CSRF токеныг хуучин cookie-гоор дарж болзошгүй.
            if session.get("user") != latest:
                session["user"] = latest
    public = {"login", "landing", "parents", "register", "privacy", "static", "mudi_sprite", "manifest",
              "service_worker", "forgot", "content_attachment"}
    if request.endpoint not in public and user is None:
        return redirect(url_for("login"))
    # Түр нууц үгээр нэвтэрсэн бол шинэ нууц үгээ тохируулах хүртэл бусад хуудас нээгдэхгүй.
    if user is not None and fresh.get("must_change") and request.endpoint not in public | {"account", "logout", "recovery_code"}:
        flash("Түр нууц үгээр нэвтэрсэн тул эхлээд шинэ нууц үгээ тохируулна уу.")
        return redirect(url_for("account"))


@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
    )
    if current_user() is not None and response.mimetype == "text/html":
        response.headers["Cache-Control"] = "no-store"
    return response


def require_role(*roles):
    user = current_user()
    if user["role"] not in roles:
        abort(403)
    return user


def _validated_drawing_data(value: str) -> str:
    if not value:
        return ""
    if len(value) > 350_000 or not value.startswith("data:image/png;base64,"):
        raise ValueError("Зургийн хэмжээ эсвэл формат буруу байна.")
    try:
        payload = base64.b64decode(value.partition(",")[2], validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("Зургийн өгөгдөл буруу байна.") from None
    if len(payload) > 260_000 or not payload.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Зургийн хэмжээ эсвэл формат буруу байна.")
    if len(payload) < 24 or payload[12:16] != b"IHDR":
        raise ValueError("Зургийн өгөгдөл буруу байна.")
    width = int.from_bytes(payload[16:20], "big")
    height = int.from_bytes(payload[20:24], "big")
    if not 1 <= width <= 900 or not 1 <= height <= 320:
        raise ValueError("Зургийн хэмжээ эсвэл формат буруу байна.")
    try:
        with Image.open(BytesIO(payload)) as image:
            if image.format != "PNG":
                raise ValueError("Зургийн өгөгдөл буруу байна.")
            image.verify()
    except (OSError, SyntaxError):
        raise ValueError("Зургийн өгөгдөл буруу байна.") from None
    return value


@app.route("/manifest.webmanifest")
def manifest():
    return send_from_directory(
        app.static_folder, "manifest.webmanifest", mimetype="application/manifest+json", max_age=3600
    )


@app.route("/sw.js")
def service_worker():
    # Root хаягаас өгснөөр service worker бүх хуудсыг хамарна.
    response = send_from_directory(app.static_folder, "sw.js", mimetype="text/javascript", max_age=0)
    response.headers["Service-Worker-Allowed"] = "/"
    return response


@app.route("/mudi/<name>.png")
def mudi_sprite(name):
    return send_from_directory(SPRITE_DIR, f"{name}.png", max_age=60 * 60 * 24 * 7)


@app.route("/", methods=["GET"])
def landing():
    """Нийтэд нээлттэй нүүр хуудас: апп юу болохыг таниулж, эцэг эхчүүдэд зөвлөмж харуулна."""
    if current_user():
        return redirect(url_for("dashboard"))
    if request.args.get("role"):
        return redirect(url_for("login", role=request.args.get("role")))
    return render_template("landing.html", tips=db.public_content("all"), parent_posts=db.public_content("parents", 3))


@app.route("/parents")
def parents():
    return render_template("parents.html", posts=db.public_content("parents", 20))


@app.route("/", methods=["POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))
    error = None
    role = request.form.get("role") or request.args.get("role") or "student"
    if request.method == "POST":
        username = request.form.get("username", "").strip()[:254]
        if db.is_locked(username):
            error = f"Олон удаа буруу оролдсон тул {db.LOCK_MINUTES} минут түр түгжигдлээ."
            db.audit(username or "-", "login_locked", "", client_ip())
            return render_template("login.html", error=error, role=role), 429
        user = authenticate(username, request.form.get("password", ""))
        if user is not None and user["role"] != role:
            user = None  # Сонгосон үүрэг дансны үүрэгтэй таарахгүй
        db.record_login(username, client_ip(), user is not None)
        if user is None:
            error = "Нэр, нууц үг эсвэл сонгосон үүрэг буруу байна."
            db.audit(username or "-", "login_failed", f"role={role}", client_ip())
        else:
            session.clear()
            session["user"] = user
            session.permanent = True
            csrf_token()  # нэвтрэх мөчид үүсгэнэ: зэрэгцээ хүсэлтүүд токенгүй cookie буцаахгүй
            db.audit(user["username"], "login", user["role"], client_ip())
            return redirect(url_for("dashboard"))
    return render_template("login.html", error=error, role=role)


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
REGISTER_LIMIT_PER_HOUR = 5


@app.route("/register", methods=["GET", "POST"])
def register():
    """Сурагч өөрөө бүртгүүлэх. Зөвхөн системд байгаа сургуульд бүртгэнэ."""
    if current_user():
        return redirect(url_for("dashboard"))
    form, error = {}, None
    schools = db.schools()
    if request.method == "POST":
        form = {k: (request.form.get(k) or "").strip() for k in ("school", "class_name", "group_name", "surname", "name", "username", "email")}
        form["consent"] = request.form.get("consent") == "1"
        password = request.form.get("password") or ""
        email = form["email"].lower()
        if db.recent_actions("register", client_ip(), 60) >= REGISTER_LIMIT_PER_HOUR:
            error = "Энэ төхөөрөмжөөс хэт олон бүртгэл үүсгэсэн байна. Түр хүлээгээд дахин оролдоно уу."
        elif not all(form[k] for k in ("school", "class_name", "group_name", "surname", "name")):
            error = "Бүх талбарыг бөглөнө үү."
        elif form["school"] not in schools:
            error = "Сургуулийн нэрийг жагсаалтаас сонгоно уу."
        elif not USERNAME_RE.match(form["username"]):
            error = "Нэвтрэх нэр 2–64 тэмдэгт, зөвхөн англи латин үсэг, тоо болон . _ @ + - байна."
        elif email and (not EMAIL_RE.match(email) or len(email) > 254):
            error = "И-мэйл хаяг буруу байна."
        elif len(password) < 8:
            error = "Нууц үг дор хаяж 8 тэмдэгт байх ёстой."
        elif password != request.form.get("confirm_password"):
            error = "Нууц үг таарахгүй байна."
        elif not form["consent"]:
            error = "Мэдээллийн ашиглалтыг зөвшөөрнө үү."
        else:
            try:
                user = db.create_user(form["username"], password, "student", school=form["school"], student={
                    "name": f"{form['surname']} {form['name']}"[:120],
                    "class": form["class_name"].upper()[:10], "group": form["group_name"].upper()[:10],
                })
            except ValueError as exc:
                error = str(exc)
            else:
                db.audit(email or form["username"], "register", f"{form['school']} {form['class_name'].upper()}", client_ip())
                session.clear()
                session["user"] = {k: user.get(k) for k in ("user_id", "username", "role", "student_id", "school", "class")}
                session.permanent = True
                csrf_token()
                session["recovery_code"] = db.new_recovery_code(user["user_id"])
                flash("Бүртгэл амжилттай үүслээ. Тавтай морил!")
                return redirect(url_for("recovery_code"))
    return render_template("register.html", form=form, error=error, schools=schools,
                           mascot=mascot("love", "#81C784", 180, "mm-float")), (400 if error else 200)


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/logout")
def logout():
    if current_user():
        log("logout")
    session.clear()
    return redirect(url_for("login"))


FORGOT_LIMIT_PER_HOUR = 10


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    """Нууц үгээ мартсан үед: (1) сэргээх кодоор өөрөө, (2) сэтгэл зүйч/админаас тусламж хүсэх."""
    if current_user():
        return redirect(url_for("account"))
    tab = request.values.get("tab", "code")
    errors, form, done = {}, {}, None
    if request.method == "POST":
        action = request.form.get("action")
        username = (request.form.get("username") or "").strip()[:254]
        form = {"username": username}
        if action == "code":
            tab = "code"
            new, confirm = request.form.get("new_password", ""), request.form.get("confirm_password", "")
            if db.is_locked(username):
                errors["code"] = f"Олон удаа буруу оролдсон тул {db.LOCK_MINUTES} минут түр түгжигдлээ."
            elif len(new) < 8:
                errors["code"] = "Шинэ нууц үг дор хаяж 8 тэмдэгт байх ёстой."
            elif new != confirm:
                errors["code"] = "Шинэ нууц үг таарахгүй байна."
            else:
                user = db.check_recovery_code(username, request.form.get("code", ""))
                if user is None:
                    db.record_login(username, client_ip(), False)
                    db.audit(username or "-", "recovery_failed", "", client_ip())
                    errors["code"] = "Нэвтрэх нэр эсвэл сэргээх код буруу байна."
                else:
                    db.set_password(user["user_id"], new)
                    db.set_must_change(user["user_id"], False)
                    db.audit(user["username"], "recovery_used", "", client_ip())
                    # Ашигласан код хүчингүй болж, шинэ код гарна.
                    return render_template("recovery_code.html", code=db.new_recovery_code(user["user_id"]),
                                           username=user["username"], after_reset=True)
        elif action == "request":
            tab = "request"
            if db.recent_actions("reset_request", client_ip(), 60) >= FORGOT_LIMIT_PER_HOUR:
                errors["request"] = "Энэ төхөөрөмжөөс хэт олон хүсэлт илгээсэн байна. Түр хүлээгээд дахин оролдоно уу."
            elif not username:
                errors["request"] = "Нэвтрэх нэр эсвэл и-мэйлээ бичнэ үү."
            else:
                found = db.create_reset_request(username, request.form.get("note", ""), client_ip())
                db.audit(username, "reset_request", "found" if found else "unknown", client_ip())
                done = "request"  # Данс байгаа эсэхийг илчлэхгүйн тулд ижил хариу
        else:
            abort(400)
    return render_template("forgot.html", tab=tab, errors=errors, form=form, done=done), (400 if errors else 200)


@app.route("/recovery-code")
def recovery_code():
    """Бүртгүүлсний дараа сэргээх кодыг нэг удаа харуулна."""
    code = session.pop("recovery_code", None)
    if not code:
        return redirect(url_for("dashboard"))
    return render_template("recovery_code.html", code=code, username=current_user()["username"], after_reset=False)


RESET_ROLES = {"psychologist": ("student",), "admin": ("student", "psychologist", "teacher", "admin")}


@app.route("/resets", methods=["GET", "POST"])
def resets():
    """Нууц үг сэргээх хүсэлтүүд: сэтгэл зүйч өөрийн сургуулийн сурагчдынх, админ бүгдийнх."""
    user = require_role("psychologist", "admin")
    school = user["school"] if user["role"] == "psychologist" else None
    roles = RESET_ROLES[user["role"]]
    issued = None
    if request.method == "POST":
        req = db.get_reset_request(request.form.get("request_id", type=int) or 0)
        if not req or req["status"] != "open" or req["role"] not in roles or (school is not None and req["school"] != school):
            abort(403)
        if request.form.get("action") == "issue":
            target = db.get_user_by_id(req["user_id"])
            if not target or not target["active"]:
                db.close_reset_request(req["id"], user["username"], "dismissed")
                flash("Энэ данс идэвхгүй эсвэл устсан байна.")
                return redirect(url_for("resets"))
            temp = db.temp_password()
            db.set_password(target["user_id"], temp)
            db.set_must_change(target["user_id"], True)
            db.close_reset_request(req["id"], user["username"], "done")
            log("password_temp_issued", target["username"])
            issued = {"username": target["username"], "password": temp,
                      "name": req.get("username")}
        elif request.form.get("action") == "dismiss":
            db.close_reset_request(req["id"], user["username"], "dismissed")
            log("reset_request_dismissed", req["username"])
            flash(f"{req['username']}-ийн хүсэлтийг хаалаа.")
            return redirect(url_for("resets"))
        else:
            abort(400)
    open_requests = db.reset_requests(school=school, roles=roles)
    history = [r for r in db.reset_requests(school=school, roles=roles, status="all") if r["status"] != "open"][:20]
    return render_template("resets.html", requests=open_requests, history=history, issued=issued,
                           role_names=db.ROLE_NAMES), 200


@app.route("/content", methods=["GET", "POST"])
def content():
    """Сэтгэл зүйч өөрийн сургуулийн сурагчдад зөвлөмж, нийтлэл, дасгал, тест бичиж нийтэлнэ."""
    user = require_role("psychologist")
    school = user["school"]
    errors, form = {}, {}
    if request.method == "POST":
        action = request.form.get("action", "")
        cid = request.form.get("content_id", type=int)
        if cid:
            item = db.get_content(cid)
            if not item or item["school"] != school:
                abort(403)
        if action == "delete" and cid:
            db.delete_content(cid, school)
            log("content_delete", str(cid))
            flash("Агуулга устгагдлаа.")
            return redirect(url_for("content"))
        if action == "toggle" and cid:
            new = "draft" if item["status"] == "published" else "published"
            db.save_content(school, user["username"], item["title"], item["kind"], new, item["body"], cid,
                            item["audience"], item.get("attachment_url") or "", item.get("attachment_name") or "",
                            item.get("attachment_path") or "", item.get("attachment_size"))
            log("content_toggle", f"{cid} {new}")
            flash(f"«{item['title']}» нийтлэгдлээ." if new == "published" else f"«{item['title']}» ноорог боллоо. Хэнд ч харагдахгүй.")
            return redirect(url_for("content", _anchor=f"ct-{cid}"))
        if action not in ("create", "update"):
            abort(400)
        form = {k: request.form.get(k, "").strip() for k in ("title", "kind", "status", "body", "audience", "attachment_url")}
        form["audience"] = form["audience"] or "all"
        parsed_url = urlparse(form["attachment_url"])
        if form["attachment_url"] and parsed_url.scheme not in ("http", "https") or (
                form["attachment_url"] and not parsed_url.netloc):
            errors["attachment_url"] = "Линк http:// эсвэл https://-ээр эхлэх ёстой."
        if form["audience"] not in db.CONTENT_AUDIENCE:
            errors["audience"] = "Хэнд харагдахыг сонгоно уу."
        if not form["title"] or len(form["title"]) > 120:
            errors["title"] = "Гарчиг 1–120 тэмдэгт байна."
        if form["kind"] not in db.CONTENT_KINDS:
            errors["kind"] = "Төрлөө сонгоно уу."
        if form["status"] not in db.CONTENT_STATUS:
            errors["status"] = "Төлвөө сонгоно уу."
        uploaded = request.files.get("attachment")
        attachment_name = ""
        attachment_path = ""
        attachment_size = None
        if action == "update" and cid:
            attachment_name = item.get("attachment_name") or ""
            attachment_path = item.get("attachment_path") or ""
            attachment_size = item.get("attachment_size")
        if uploaded and uploaded.filename:
            original_name = _safe_upload_filename(uploaded.filename)
            if not original_name or original_name == "file" and "." not in original_name:
                errors["attachment"] = "Файлын нэр буруу байна."
            else:
                safe_school = re.sub(r"[^\w.-]", "_", secure_filename(school) or "school", flags=re.UNICODE)
                target_dir = UPLOAD_ROOT / safe_school
                target_dir.mkdir(parents=True, exist_ok=True)
                stored_name = f"{uuid.uuid4().hex}_{_safe_upload_filename(original_name).replace(' ', '_')}"
                target = target_dir / stored_name
                size = 0
                try:
                    with target.open("xb") as output:
                        while True:
                            chunk = uploaded.stream.read(1024 * 1024)
                            if not chunk:
                                break
                            size += len(chunk)
                            if size > 1024 * 1024 * 1024:
                                raise ValueError("Файл 1GB-аас их байж болохгүй.")
                            output.write(chunk)
                except ValueError as exc:
                    try:
                        target.unlink(missing_ok=True)
                    except OSError:
                        pass
                    errors["attachment"] = str(exc)
                else:
                    attachment_name = original_name
                    attachment_path = f"{safe_school}/{stored_name}"
                    attachment_size = size
        if len(form["body"]) > 5000:
            errors["body"] = "Агуулга хамгийн ихдээ 5000 тэмдэгт байна."
        elif not form["body"] and not form["attachment_url"] and not attachment_path:
            errors["body"] = "Агуулга бичнэ үү, эсвэл файл/линк оруулна уу."
        if not errors:
            new_id = db.save_content(school, user["username"], form["title"], form["kind"], form["status"],
                                     form["body"], cid if action == "update" else None, form["audience"],
                                     form["attachment_url"], attachment_name, attachment_path, attachment_size)
            log("content_" + action, f"{new_id} {form['status']}")
            where = {"all": "Сурагчдын нүүр болон нийтэд нээлттэй нүүр хуудсанд",
                     "students": "Зөвхөн сурагчдын нүүр хуудсанд",
                     "parents": "Нүүр хуудасны «Эцэг эхчүүдэд» хэсэгт"}[form["audience"]]
            flash(f"Нийтэлсэн. {where} харагдана." if form["status"] == "published"
                  else "Ноорог хадгалагдлаа. Хэнд ч харагдахгүй.")
            return redirect(url_for("content"))
        if action == "update":
            form["id"] = cid
    return render_template("content.html", items=db.list_content(school), kinds=db.CONTENT_KINDS,
                           statuses=db.CONTENT_STATUS, audiences=db.CONTENT_AUDIENCE, errors=errors, form=form)


@app.route("/content/<int:content_id>/attachment")
def content_attachment(content_id):
    item = db.get_content(content_id)
    if not item or not item.get("attachment_path"):
        abort(404)
    user = current_user()
    if user:
        if user["role"] == "psychologist" or user["role"] == "student":
            if item["school"] != user["school"]:
                abort(403)
        elif user["role"] not in ("teacher", "admin"):
            abort(403)
    elif item["status"] != "published" or item["audience"] not in ("all", "parents"):
        abort(403)
    directory = UPLOAD_ROOT
    relative = Path(item["attachment_path"])
    if relative.is_absolute() or ".." in relative.parts:
        abort(404)
    kind = db.attachment_kind(item.get("attachment_name") or "")
    if kind in ("image", "video"):
        mime = mimetypes.guess_type(item.get("attachment_name") or relative.name)[0]
        return send_from_directory(directory, str(relative), as_attachment=False, mimetype=mime)
    return send_from_directory(directory, str(relative), as_attachment=True,
                               download_name=item.get("attachment_name") or relative.name)


USERNAME_RE = re.compile(r"^[A-Za-z0-9._@+-]{2,64}$")
ROLE_LABELS = {"student": "Сурагч", "psychologist": "Сэтгэл зүйч", "teacher": "Багш", "admin": "Админ"}
TEACHER_GROUPS = ("А", "Б", "В", "Г", "Д", "Е", "Ё")


@app.route("/account", methods=["GET", "POST"])
def account():
    """Бүх үүрэгт: нэвтрэх нэр болон нууц үгээ солих. Одоогийн нууц үгээр баталгаажуулна."""
    user = current_user()
    errors, form = {}, {}
    if request.method == "POST":
        action = request.form.get("action")
        current = request.form.get("current_password", "")
        if db.is_locked(user["username"]):
            errors[action] = f"Олон удаа буруу оролдсон тул {db.LOCK_MINUTES} минут түр түгжигдлээ."
        elif authenticate(user["username"], current) is None:
            db.record_login(user["username"], client_ip(), False)
            errors[action] = "Одоогийн нууц үг буруу байна."
        elif action == "username":
            new = (request.form.get("username") or "").strip()
            form["username"] = new
            if new.lower() == user["username"].lower():
                errors[action] = "Шинэ нэр одоогийнхоос өөр байх ёстой."
            elif not USERNAME_RE.match(new):
                errors[action] = "Нэр 2–64 тэмдэгт, зөвхөн латин үсэг, тоо болон . _ @ + - байна."
            else:
                try:
                    db.set_username(user["user_id"], new)
                except ValueError as exc:
                    errors[action] = str(exc)
                else:
                    db.audit(user["username"], "account_username", f"-> {new}", client_ip())
                    session["user"]["username"] = new
                    session.modified = True
                    flash("Нэвтрэх нэр солигдлоо. Дараагийн удаа шинэ нэрээрээ нэвтэрнэ.")
                    return redirect(url_for("account"))
        elif action == "password":
            new, confirm = request.form.get("new_password", ""), request.form.get("confirm_password", "")
            if len(new) < 8:
                errors[action] = "Шинэ нууц үг дор хаяж 8 тэмдэгт байх ёстой."
            elif new != confirm:
                errors[action] = "Шинэ нууц үг таарахгүй байна."
            elif new == current:
                errors[action] = "Шинэ нууц үг одоогийнхоос өөр байх ёстой."
            else:
                db.set_password(user["user_id"], new)
                db.set_must_change(user["user_id"], False)
                db.audit(user["username"], "account_password", "", client_ip())
                flash("Нууц үг амжилттай солигдлоо.")
                return redirect(url_for("account"))
        elif action == "recovery":
            db.audit(user["username"], "recovery_code_new", "", client_ip())
            return render_template("recovery_code.html", code=db.new_recovery_code(user["user_id"]),
                                   username=user["username"], after_reset=False)
        else:
            abort(400)
    status = 400 if errors else 200
    me = db.get_user_by_id(user["user_id"]) or {}
    klass = user.get("class")
    if user["role"] == "student" and user.get("student_id") is not None:
        r = db.roster(); r = r[r["student_id"] == int(user["student_id"])]
        if len(r):
            klass = f'{r["class"].iloc[0]} анги · {r["group"].iloc[0]} бүлэг'
    return render_template("account.html", errors=errors, form=form, klass=klass,
                           role_label=ROLE_LABELS.get(user["role"], user["role"]),
                           must_change=bool(me.get("must_change")),
                           recovery_at=(me.get("recovery_created_at") or "")[:10]), status


@app.route("/avatar", methods=["GET", "POST"])
def avatar():
    """Мүүдиг хувцаслах: ангиллаар, шууд урьдчилан харж, нэг дарж хадгална."""
    user = current_user()
    if user["role"] != "student":
        return redirect(url_for("dashboard"))
    student_id = int(user["student_id"])
    days = count_checkin_days(student_id)
    unlocked = {i["id"] for i in ACCESSORY_CATALOG if days >= i["unlock_days"]}
    if request.method == "POST":
        ids = [i for i in request.form.getlist("accessory") if i]
        try:
            save_avatar_customization(student_id, [{"id": i} for i in ids], unlocked)
        except ValueError:
            flash("Түгжээтэй эсвэл буруу хэрэгсэл сонгогдсон байна.")
        else:
            flash("Мүүди шинэ хувцастай боллоо!")
        return redirect(url_for("avatar"))
    selected = [i["id"] for i in load_avatar_customization(student_id) if i["id"] in unlocked]
    moods = []
    for fam in FAMILIES:
        sprite = EXPRESSION_SPRITES.get(FAMILY_EXPR[fam])
        if sprite:
            moods.append({"name": fam, "src": url_for("mudi_sprite", name=sprite), "color": FAMILY_COLOR[fam]})
    used = {a["slot"] for a in ACCESSORY_CATALOG}
    slots = [{"id": k, "label": v} for k, v in SLOT_LABELS.items() if k in used]
    return render_template("avatar.html", days=days, wardrobe={
        "items": wardrobe_items(unlocked, days), "selected": selected, "moods": moods, "slots": slots,
    })


@app.route("/dashboard")
def dashboard():
    user = current_user()
    return redirect(url_for(ROLE_HOME.get(user["role"], "logout")))


@app.route("/student", methods=["GET", "POST"])
def student():
    user = current_user()
    if user["role"] != "student":
        return redirect(url_for("dashboard"))

    student_id = int(user["student_id"])
    df = load_data()
    mine = df[df["student_id"] == student_id].sort_values("date")
    roster = db.roster()
    roster_rows = roster[roster["student_id"] == student_id]
    name = str(roster_rows["name"].iloc[0]) if len(roster_rows) else f"Сурагч {student_id}"
    display_name = name.strip().split()[-1] if name.strip() else f"Сурагч {student_id}"
    name = display_name
    checkin_days = count_checkin_days(student_id)
    selected_family = request.args.get("family")
    if selected_family not in FAMILIES:
        selected_family = None
    selected_feeling = request.args.get("feeling")
    done_feeling = request.args.get("done")
    confirmation = None
    if done_feeling in FEELINGS:
        confirmation = {**FEELINGS[done_feeling], "name": done_feeling}

    unlocked_ids = {
        item["id"] for item in ACCESSORY_CATALOG if checkin_days >= item["unlock_days"]
    }
    avatar_items = [
        item for item in load_avatar_customization(student_id) if item["id"] in unlocked_ids
    ]
    catalog = [
        {**item, "unlocked": item["id"] in unlocked_ids} for item in ACCESSORY_CATALOG
    ]
    upcoming = [item for item in ACCESSORY_CATALOG if item["unlock_days"] > checkin_days]
    next_unlock = None
    if upcoming:
        next_days = min(item["unlock_days"] for item in upcoming)
        next_unlock = {
            "remaining": next_days - checkin_days,
            "names": [item["name"] for item in upcoming if item["unlock_days"] == next_days],
        }

    # Сүүлийн 7 хоногийн мэдрэмж (шууд сайтын "Таны долоо хоногийн мэдрэмж" хэсэг)
    week = []
    today = demo_today()
    recent = mine[(mine["date"] > today - pd.Timedelta(days=7)) & (mine["date"] <= today)]
    for r in recent.sort_values("date").to_dict("records"):
        fam = FEELINGS.get(r["feeling"], {}).get("family", "Тайван")
        week.append({
            "weekday": WEEKDAY_SHORT[r["date"].weekday()], "day": r["date"].day,
            "label": r["feeling"] or "Мэдрэмж бүртгэгдсэн", "mood": int(r["mood"]),
            "mascot": mascot(FAMILY_EXPR[fam], FAMILY_COLOR[fam], 66, anim_for(FAMILY_EXPR[fam]), avatar_items),
        })

    preview_family = selected_family or "Баяртай"
    preview_feeling = selected_feeling if selected_feeling in FEELINGS else None
    preview_expr = FEELING_EXPR[preview_feeling] if preview_feeling else FAMILY_EXPR[preview_family]
    preview_mascot = mascot(
        preview_expr,
        FAMILY_COLOR[preview_family],
        220,
        anim_for(preview_expr),
        avatar_items,
    )

    family_cards = []
    for family in FAMILIES:
        family_cards.append({
            "name": family,
            "color": FAMILY_COLOR[family],
            "mascot": mascot(FAMILY_EXPR[family], FAMILY_COLOR[family], 100, anim_for(FAMILY_EXPR[family]), avatar_items),
        })

    feeling_cards = []
    if selected_family:
        for feeling in feelings_of(selected_family):
            feeling_cards.append({
                "name": feeling,
                "mascot": mascot(FEELING_EXPR[feeling], FAMILY_COLOR[selected_family], 88, anim_for(FEELING_EXPR[feeling]), avatar_items),
            })

    if request.method == "POST":
        if request.form.get("action") == "save_avatar":
            ids = request.form.getlist("accessory")
            items = [{"id": item_id} for item_id in ids]
            try:
                save_avatar_customization(student_id, items, unlocked_ids)
            except ValueError:
                flash("Түгжээтэй эсвэл буруу хэрэгсэл сонгогдсон байна.")
            else:
                flash("Мүүдигийн өнгө, хэрэгслүүд хадгалагдлаа.")
            return redirect(url_for("student", family=selected_family))
        feeling = request.form.get("feeling", "")
        wants_talk = request.form.get("wants_talk") == "1"
        if feeling not in FEELINGS:
            flash("Мэдрэмж сонгоно уу.")
            return redirect(url_for("student", family=selected_family))
        save_checkin(student_id, int(FEELINGS[feeling]["score"]), wants_talk, feeling)
        if wants_talk:
            chat.add_message(
                student_id, "system", "MoodMate",
                f"Сурагч өнөөдөр «{feeling}» мэдрэмжээ бүртгээд сэтгэл зүйчтэй ярилцах хүсэлт илгээлээ.",
            )
            flash("Сэтгэл зүйчид ярилцах хүсэлтийг чинь дамжууллаа. Чатаар ч бичиж болно.")
        # POST → redirect → GET: хуудсыг refresh хийхэд дахин илгээгдэхгүй.
        return redirect(url_for("student", done=feeling, talk=int(wants_talk)))

    my_school = user.get("school") or (mine["school"].iloc[0] if len(mine) else None)
    published = db.list_content(my_school, published_only=True, audiences=("all", "students")) if my_school else []
    return render_template(
        "student.html",
        published=published,
        name=name,
        families=FAMILIES,
        selected_family=selected_family,
        feelings=FEELINGS,
        selected_feeling=selected_feeling,
        feelings_for_family=feelings_of,
        checkin_days=checkin_days,
        confirmation=confirmation,
        wants_talk=session.get("wants_talk", False),
        talk_requested=request.args.get("talk") == "1",
        preview_mascot=preview_mascot,
        family_cards=family_cards,
        feeling_cards=feeling_cards,
        accessory_catalog=catalog,
        avatar_items=avatar_items,
        next_unlock=next_unlock,
        week=week,
        dress_mascot=mascot("happy", FAMILY_COLOR["Баяртай"], 92, "", avatar_items),
    )


@app.route("/journal", methods=["GET", "POST"])
def journal():
    user = require_role("student")
    student_id = int(user["student_id"])
    today = demo_today().date()
    if request.method == "POST":
        action = request.form.get("action", "save")
        if action == "delete":
            entry_id = request.form.get("entry_id", type=int)
            if entry_id and db.delete_journal_entry(entry_id, student_id):
                log("journal_delete", f"entry={entry_id}")
                flash("Тэмдэглэл устгагдлаа.")
            else:
                flash("Тэмдэглэлийг олсонгүй.")
            return redirect(url_for("journal"))
        if action != "save":
            abort(400)
        title = (request.form.get("title") or "").strip()
        body = (request.form.get("body") or "").strip()
        try:
            mood = int(request.form.get("mood", ""))
            drawing = _validated_drawing_data(request.form.get("drawing_data", ""))
            entry_id = db.save_journal_entry(student_id, today.isoformat(), title, mood, body, drawing)
        except ValueError as exc:
            flash(str(exc))
        else:
            log("journal_save", f"entry={entry_id}")
            flash("Тэмдэглэл хадгалагдлаа. Энэ хэсгийг зөвхөн та харах боломжтой.")
            return redirect(url_for("journal"))
    total, month_total = db.journal_counts(student_id, today.strftime("%Y-%m"))
    entries = db.journal_entries(student_id)
    for entry in entries:
        entry["mood_label"] = JOURNAL_MOOD_LABELS.get(entry["mood"], "Мэдрэмж")
    return render_template("journal.html", entries=entries, total=total, month_total=month_total,
                           today=today.isoformat(), today_label=today.strftime("%Y оны %m сарын %d"))


@app.route("/sleep", methods=["GET", "POST"])
def sleep():
    user = require_role("student")
    student_id = int(user["student_id"])
    today = demo_today().date().isoformat()
    if request.method == "POST":
        try:
            bedtime = datetime.strptime(request.form.get("bedtime", ""), "%H:%M")
            wake_time = datetime.strptime(request.form.get("wake_time", ""), "%H:%M")
            quality = int(request.form.get("quality", ""))
        except (ValueError, TypeError):
            flash("Унтсан цаг, сэрсэн цаг болон нойрны чанараа зөв сонгоно уу.")
        else:
            bed_minutes = bedtime.hour * 60 + bedtime.minute
            wake_minutes = wake_time.hour * 60 + wake_time.minute
            duration = (wake_minutes - bed_minutes) % (24 * 60)
            try:
                db.save_sleep_record(student_id, today, bedtime.strftime("%H:%M"),
                                     wake_time.strftime("%H:%M"), duration, quality)
            except ValueError as exc:
                flash(str(exc))
            else:
                log("sleep_save", f"date={today}")
                flash("Нойрны тэмдэглэл хадгалагдлаа.")
                return redirect(url_for("sleep"))
    current = db.sleep_record(student_id, today) or {"bedtime": "22:34", "wake_time": "07:00", "quality": 3}
    current_duration = current.get("duration_minutes")
    current_duration_label = (f"{current_duration // 60} цаг {current_duration % 60} мин"
                              if current_duration is not None else "")
    history = db.sleep_history(student_id)
    history.reverse()
    for record in history:
        record["duration_label"] = f'{record["duration_minutes"] // 60} цаг {record["duration_minutes"] % 60} мин'
        record["quality_label"] = SLEEP_QUALITY.get(record["quality"], "—")
        record["chart_height"] = max(8, min(100, round(record["duration_minutes"] / 720 * 100)))
    average_minutes = round(sum(record["duration_minutes"] for record in history) / len(history)) if history else 0
    average_quality = sum(record["quality"] for record in history) / len(history) if history else 0
    target_nights = sum(1 for record in history if 480 <= record["duration_minutes"] <= 600)
    return render_template("sleep.html", current=current, history=history, qualities=SLEEP_QUALITY,
                           today=today, current_duration_label=current_duration_label,
                           today_label=datetime.strptime(today, "%Y-%m-%d").strftime("%Y оны %m сарын %d"),
                           average_minutes=average_minutes, average_quality=average_quality,
                           target_nights=target_nights)


@app.route("/help", methods=["GET", "POST"])
def help_page():
    user = require_role("student")
    student_id = int(user["student_id"])
    if request.method == "POST":
        action = request.form.get("action", "")
        if action == "delete_contact":
            db.delete_trusted_contact(student_id)
            log("trusted_contact_delete")
            flash("Итгэлтэй хүний мэдээллийг устгалаа.")
            return redirect(url_for("help_page"))
        if action != "save_contact":
            abort(400)
        try:
            db.save_trusted_contact(
                student_id,
                (request.form.get("name") or "").strip(),
                (request.form.get("relationship") or "").strip(),
                (request.form.get("phone") or "").strip(),
            )
        except ValueError as exc:
            flash(str(exc))
        else:
            log("trusted_contact_save")
            flash("Итгэлтэй хүний мэдээлэл хадгалагдлаа.")
            return redirect(url_for("help_page"))
    return render_template("help.html", contact=db.trusted_contact(student_id))


@app.route("/appointments", methods=["GET", "POST"])
def appointments():
    user = current_user()
    if user["role"] == "psychologist":
        if request.method == "POST":
            action = request.form.get("action", "")
            if action in ("availability_add", "availability_delete"):
                if action == "availability_add":
                    dates = request.form.getlist("dates")
                    slots = request.form.getlist("slots")
                    today = demo_today().date()
                    valid_dates = []
                    for value in dates:
                        try:
                            parsed = datetime.strptime(value, "%Y-%m-%d").date()
                        except ValueError:
                            continue
                        if parsed >= today:
                            valid_dates.append(value)
                    valid_slots = [slot for slot in slots if slot in APPOINTMENT_SLOTS]
                    if not valid_dates or not valid_slots:
                        flash("Хэд хэдэн өдөр, цаг сонгоно уу.")
                    else:
                        added = db.add_availability_many(user["school"], user["username"], valid_dates, valid_slots)
                        log("availability_add", f"{len(valid_dates)} days x {len(valid_slots)} slots")
                        flash(f"{added} цагийн хуваарь нэмэгдлээ." if added else "Сонгосон хуваарь аль хэдийн нэмэгдсэн.")
                else:
                    availability_id = request.form.get("availability_id", type=int)
                    if availability_id and db.delete_availability(user["school"], user["username"], availability_id):
                        log("availability_delete", f"id={availability_id}")
                        flash("Цагийн хуваарь устгагдлаа.")
                return redirect(url_for("appointments"))
            appointment_id = request.form.get("appointment_id", type=int)
            if action not in ("confirm", "decline") or not appointment_id:
                abort(400)
            status = "confirmed" if action == "confirm" else "declined"
            if db.update_appointment(appointment_id, user["school"], status, user["username"]):
                log("appointment_" + action, f"id={appointment_id}")
                flash("Цагийн хүсэлтийг шинэчиллээ.")
            else:
                flash("Энэ хүсэлт олдсонгүй эсвэл аль хэдийн шийдвэрлэгдсэн байна.")
            return redirect(url_for("appointments"))
        today = demo_today().date()
        month_offset = max(0, min(request.args.get("month", 0, type=int), 12))
        month_index = today.year * 12 + today.month - 1 + month_offset
        month_year, month_number = divmod(month_index, 12)
        month_start = date(month_year, month_number + 1, 1)
        next_month_start = date(month_year + (month_number + 1) // 12, (month_number + 1) % 12 + 1, 1)
        calendar_start = month_start - timedelta(days=month_start.weekday())
        day_count = (next_month_start - month_start).days
        calendar_length = ((month_start.weekday() + day_count + 6) // 7) * 7
        calendar_dates = [calendar_start + timedelta(days=offset) for offset in range(calendar_length)]
        scheduled_dates = {row["appointment_date"] for row in db.psychologist_availability(
            user["school"], user["username"], today.isoformat()
        )}
        return render_template(
            "appointments_psych.html",
            appointments=db.school_appointments(user["school"]),
            contacts=db.trusted_contacts_for_school(user["school"]),
            availability=db.psychologist_availability(user["school"], user["username"], demo_today().date().isoformat()),
            slots=APPOINTMENT_SLOTS,
            today=demo_today().date().isoformat(),
            calendar_dates=calendar_dates,
            month_label=month_start.strftime("%Y оны %m сар"),
            month_offset=month_offset,
            month_start=month_start,
            current_month=month_start.month,
            scheduled_dates=scheduled_dates,
        )
    if user["role"] != "student":
        return redirect(url_for("dashboard"))

    today = demo_today().date()
    available_rows = db.school_availability(user["school"], today.isoformat())
    available_dates = {row["appointment_date"] for row in available_rows}
    available_slots = {(row["appointment_date"], row["slot"]) for row in available_rows}
    calendar_view = request.args.get("view", "week")
    if calendar_view not in ("week", "month"):
        calendar_view = "week"
    week_offset = max(0, min(request.args.get("week", 0, type=int), 12))
    month_offset = max(0, min(request.args.get("month", 0, type=int), 12))
    if calendar_view == "month":
        month_index = today.year * 12 + today.month - 1 + month_offset
        month_year, month_number = divmod(month_index, 12)
        month_start = date(month_year, month_number + 1, 1)
        next_month_start = date(month_year + (month_number + 1) // 12,
                                (month_number + 1) % 12 + 1, 1)
        calendar_start = month_start - timedelta(days=month_start.weekday())
        day_count = (next_month_start - month_start).days
        calendar_length = ((month_start.weekday() + day_count + 6) // 7) * 7
        calendar_dates = [calendar_start + timedelta(days=offset) for offset in range(calendar_length)]
        allowed_dates = {day.isoformat() for day in calendar_dates
                         if day >= today and day.month == month_start.month and day.isoformat() in available_dates}
        period_label = month_start.strftime("%Y оны %m сар")
        previous_url = url_for("appointments", view="month", month=max(0, month_offset - 1))
        next_url = url_for("appointments", view="month", month=min(12, month_offset + 1))
        calendar_args = {"view": "month", "month": month_offset}
    else:
        week_start = today - timedelta(days=today.weekday()) + timedelta(weeks=week_offset)
        calendar_dates = [week_start + timedelta(days=offset) for offset in range(7)]
        allowed_dates = {day.isoformat() for day in calendar_dates if day >= today and day.isoformat() in available_dates}
        period_label = f"{calendar_dates[0].isoformat()} — {calendar_dates[-1].isoformat()}"
        previous_url = url_for("appointments", view="week", week=max(0, week_offset - 1))
        next_url = url_for("appointments", view="week", week=min(12, week_offset + 1))
        calendar_args = {"view": "week", "week": week_offset}
    first_allowed_date = next((day.isoformat() for day in calendar_dates if day.isoformat() in allowed_dates),
                              today.isoformat())
    selected_date = request.args.get("date", "") or first_allowed_date
    if selected_date not in allowed_dates:
        selected_date = first_allowed_date

    if request.method == "POST":
        appointment_id = request.form.get("appointment_id", type=int)
        action = request.form.get("action", "book")
        if action == "cancel":
            if appointment_id and db.cancel_appointment(appointment_id, int(user["student_id"])):
                log("appointment_cancel", f"id={appointment_id}")
                flash("Цагийн хүсэлтийг цуцаллаа.")
            else:
                flash("Цуцлах боломжтой цагийн хүсэлт олдсонгүй.")
            return redirect(url_for("appointments", **calendar_args, date=selected_date))
        appointment_date = request.form.get("appointment_date", "")
        slot = request.form.get("slot", "")
        if action != "book" or appointment_date not in allowed_dates or (appointment_date, slot) not in available_slots:
            flash("Огноо эсвэл цаг буруу байна.")
        else:
            try:
                appointment_id = db.create_appointment(int(user["student_id"]), user["school"],
                                                       appointment_date, slot)
            except ValueError as exc:
                flash(str(exc))
            else:
                log("appointment_request", f"id={appointment_id}; date={appointment_date}; slot={slot}")
                flash("Хүсэлтийг сэтгэл зүйчид илгээлээ. Баталгаажих хүртэл хүлээгдэж буй төлөвтэй байна.")
                return redirect(url_for("appointments", **calendar_args, date=appointment_date))
        selected_date = appointment_date if appointment_date in allowed_dates else selected_date

    booked = {day.isoformat(): db.booked_appointment_slots(user["school"], day.isoformat())
              for day in calendar_dates}
    days = [{
        "date": day.isoformat(),
        "weekday": WEEKDAY_SHORT[day.weekday()],
        "day": day.day,
        "month": day.strftime("%m"),
        "selected": day.isoformat() == selected_date,
        "past": day < today or (calendar_view == "month" and day.month != month_start.month),
        "outside_month": calendar_view == "month" and day.month != month_start.month,
        "available_count": len(APPOINTMENT_SLOTS) - len(booked.get(day.isoformat(), set())),
    } for day in calendar_dates]
    slots = [{"time": slot, "available": slot not in booked.get(selected_date, set())}
             for slot in APPOINTMENT_SLOTS if (selected_date, slot) in available_slots]
    return render_template(
        "appointments.html",
        days=days,
        slots=slots,
        calendar_view=calendar_view,
        period_label=period_label,
        previous_url=previous_url,
        next_url=next_url,
        month_offset=month_offset,
        week_offset=week_offset,
        weekdays=WEEKDAY_SHORT,
        selected_date=selected_date,
        appointments=db.student_appointments(int(user["student_id"])),
        status_labels={"pending": "Хүлээгдэж байна", "confirmed": "Баталгаажсан",
                       "declined": "Татгалзсан", "cancelled": "Цуцалсан"},
    )


@app.route("/psychologist")
def psychologist():
    user = current_user()
    if user["role"] != "psychologist":
        return redirect(url_for("dashboard"))

    df = load_data()
    df = df[df["school"] == user["school"]].copy()
    selected_level = request.args.get("level", "Сургуулиар")
    selected_class = request.args.get("class")
    selected_group = request.args.get("group")
    selected_id = request.args.get("student_id", type=int)
    # Түвшин сонгосон ч анги/бүлэг ирээгүй бол эхнийхийг авна: дэлгэц дээрх сонголт,
    # харагдаж буй өгөгдөл хоёр үргэлж таарна.
    if selected_level == "Сургуулиар":
        selected_class = selected_group = None
        selected_id = None
    if selected_level in ("Ангиар", "Бүлгээр", "Сурагч тус бүрээр") and not selected_class and len(df):
        selected_class = sorted(df["class"].unique())[0]
    if selected_level == "Ангиар":
        selected_group, selected_id = None, None
    if selected_level in ("Бүлгээр", "Сурагч тус бүрээр") and not selected_group and selected_class:
        groups_here = sorted(df[df["class"] == selected_class]["group"].unique())
        selected_group = groups_here[0] if groups_here else None
    if selected_level == "Бүлгээр":
        selected_id = None
    if selected_level == "Сурагч тус бүрээр" and not selected_id and selected_class:
        here = df[(df["class"] == selected_class) & (df["group"] == selected_group)].sort_values("student_id")
        selected_id = int(here["student_id"].iloc[0]) if len(here) else None

    subset = df.copy()
    if selected_class:
        subset = subset[subset["class"] == selected_class]
    if selected_group:
        subset = subset[subset["group"] == selected_group]
    if selected_id:
        subset = subset[subset["student_id"] == selected_id]

    res = with_unrecorded(analyze(df), user["school"])
    if not (selected_class or selected_group or selected_id):
        res_subset = res
    else:
        ids = subset["student_id"].unique()
        res_subset = res[res["student_id"].isin(ids)]
    period = subset.copy()
    mean_mood = period["mood"].mean() if len(period) else None
    # Бүртгэл байх ёстой (сурагч × өдөр) нийт тооноос бодитоор бүртгэгдсэн хувь.
    # Өмнө нь өдрийн тоог 28-д хуваадаг байсан тул 100%-иас хэтэрч болдог байв.
    if len(period):
        span = (period["date"].max() - period["date"].min()).days + 1
        completion = min(1.0, len(period.drop_duplicates(["student_id", "date"])) / (period["student_id"].nunique() * span))
    else:
        completion = 0
    named_feelings = period[period["feeling"].fillna("") != ""]
    feeling_counts = [
        (family, int(named_feelings["feeling"].isin(feelings_of(family)).sum()))
        for family in FAMILIES
    ]
    max_feeling_count = max([count for _, count in feeling_counts] or [1])
    admin_mascot = mascot("thinking_smart", "#FFB74D", 96, "mm-sway")
    detail = None
    if selected_id and selected_level == "Сурагч тус бүрээр" and len(res_subset):
        row = res_subset.iloc[0].to_dict()
        g = subset.sort_values("date")
        detail = {
            "row": row,
            "chart": mood_chart(
                [(d.strftime("%Y-%m-%d"), int(m)) for d, m in zip(g["date"], g["mood"])],
                row.get("baseline_mean"), row.get("baseline_sd"),
                title=f"{row['name']} — сэтгэл санааны үнэлгээ",
            ),
            "feelings": [f for f in g["feeling"].tolist() if f][-5:],
        }
    daily = period.groupby("date")["mood"].mean().sort_index()
    school_chart = mood_chart([(d.strftime("%Y-%m-%d"), round(float(m), 2)) for d, m in daily.items()],
                              title="Өдрийн дундаж үнэлгээ") if len(daily) else ""
    classes = sorted(df["class"].dropna().unique())
    groups = sorted(df[df["class"] == selected_class]["group"].dropna().unique()) if selected_class else []
    students = subset[["student_id", "name"]].drop_duplicates() if selected_level == "Сурагч тус бүрээр" else pd.DataFrame()

    return render_template(
        "psychologist.html",
        school=user["school"],
        level=selected_level,
        selected_class=selected_class,
        selected_group=selected_group,
        selected_id=selected_id,
        classes=classes,
        groups=groups,
        students=students,
        results=res_subset.to_dict("records"),
        subset=subset.to_dict("records"),
        mean_mood=mean_mood,
        completion=completion,
        feeling_counts=feeling_counts,
        max_feeling_count=max_feeling_count,
        mascot=admin_mascot,
        detail=detail,
        school_chart=school_chart,
    )


@app.route("/psychologist/reset", methods=["POST"])
def psychologist_reset():
    user = current_user()
    if user["role"] != "psychologist":
        return redirect(url_for("dashboard"))
    reset_checkins(user["school"])
    chat.delete_for_students(list(school_students(user["school"])["student_id"]))
    log("psychologist_reset", user["school"])
    flash(f"{user['school']}-ийн демо бүртгэл болон чат устгагдлаа.")
    return redirect(url_for("psychologist"))


@app.route("/algorithm")
def algorithm():
    user = current_user()
    if user["role"] != "psychologist":
        return redirect(url_for("dashboard"))
    return render_template("algorithm.html", **algorithm_stats())


def algorithm_stats() -> dict:
    truth = pd.read_csv(DATA / "ground_truth.csv", encoding="utf-8")
    results = analyze(load_data())
    merged = results.merge(truth, on="student_id")
    merged["flagged"] = merged["level"].isin(["Улаан", "Шар"])
    merged["actual"] = merged["planted"] != "none"
    tp = int((merged["flagged"] & merged["actual"]).sum())
    fp = int((merged["flagged"] & ~merged["actual"]).sum())
    fn = int((~merged["flagged"] & merged["actual"]).sum())
    recall = tp / (tp + fn) if tp + fn else 0
    precision = tp / (tp + fp) if tp + fp else 0
    return {"tp": tp, "fp": fp, "fn": fn, "recall": recall, "precision": precision, "rows": merged.to_dict("records")}


@app.route("/algorithm/export.xlsx")
def algorithm_export():
    require_role("psychologist")
    st = algorithm_stats()
    log("export_algorithm")
    return _xlsx(export.algorithm_workbook(st["rows"], st["tp"], st["fp"], st["fn"], st["recall"], st["precision"]),
                 "moodmate_algorithm.xlsx")


@app.route("/breathing")
def breathing():
    user = current_user()
    if user["role"] != "student":
        return redirect(url_for("dashboard"))
    student_id = int(user["student_id"])
    days = count_checkin_days(student_id)
    unlocked = {item["id"] for item in ACCESSORY_CATALOG if days >= item["unlock_days"]}
    items = [i for i in load_avatar_customization(student_id) if i["id"] in unlocked]
    return render_template("breathing.html", mascot=mascot(FAMILY_EXPR["Тайван"], FAMILY_COLOR["Тайван"], 240, "", items))


# ---------------------------------------------------------------- Excel
def _xlsx(data: bytes, filename: str) -> Response:
    response = Response(data, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/psychologist/export.xlsx")
def psychologist_export():
    user = require_role("psychologist")
    df = load_data()
    df = df[df["school"] == user["school"]].copy()
    res = with_unrecorded(analyze(df), user["school"])
    sid = request.args.get("student_id", type=int)
    if sid:
        if sid not in set(df["student_id"]):
            abort(403)
        row = res[res["student_id"] == sid].iloc[0].to_dict()
        log("export_student", f"student_id={sid}")
        return _xlsx(export.student_workbook(row["name"], row, df[df["student_id"] == sid]), f"moodmate_student_{sid}.xlsx")
    roster = school_students(user["school"]).set_index("student_id").to_dict("index")
    threads = chat.threads_for(list(roster))
    for t in threads:
        info = roster.get(t["student_id"], {})
        t.update(name=info.get("name", ""), klass=info.get("class", ""), group=info.get("group", ""),
                 total=len(chat.messages_for(t["student_id"])))
    log("export_school", user["school"])
    return _xlsx(export.psychologist_workbook(user["school"], res, df, threads), "moodmate_school.xlsx")


@app.route("/account/export.xlsx")
def my_export():
    """Сурагч өөрийн бүх мэдээллийг татна."""
    user = require_role("student")
    sid = int(user["student_id"])
    df = load_data()
    mine = df[df["student_id"] == sid]
    r = db.roster(); r = r[r["student_id"] == sid]
    info = [["Нэвтрэх нэр", user["username"]], ["Нэр", r["name"].iloc[0] if len(r) else ""],
            ["Сургууль", user.get("school") or ""], ["Анги", r["class"].iloc[0] if len(r) else ""],
            ["Бүлэг", r["group"].iloc[0] if len(r) else ""], ["Бүртгэсэн өдөр", int(mine["date"].nunique())],
            ["Дундаж үнэлгээ", round(float(mine["mood"].mean()), 2) if len(mine) else ""],
            ["Мүүдигийн хэрэгсэл", ", ".join(i.get("name", i.get("id", "")) for i in load_avatar_customization(sid))]]
    log("export_self")
    return _xlsx(
        export.student_self_workbook(
            info, mine, chat.messages_for(sid), db.journal_entries(sid, 100),
            db.sleep_history(sid, 100), db.trusted_contact(sid),
        ),
        "moodmate_minii_medeelel.xlsx",
    )


# ---------------------------------------------------------------- багш
MIN_GROUP_FOR_LEVELS = 5  # Цөөн сурагчтай үед түвшний тоо хэн болохыг илчилж болзошгүй


def teacher_stats(user) -> dict | None:
    df = load_data()
    df = df[(df["school"] == user["school"]) & (df["class"] == user["class"])].copy()
    if df.empty:
        return None
    res = analyze(df)
    ref = df["date"].max()
    recent = df[df["date"] > ref - pd.Timedelta(days=7)]
    before = df[(df["date"] <= ref - pd.Timedelta(days=7)) & (df["date"] > ref - pd.Timedelta(days=14))]
    named = recent[recent["feeling"].fillna("") != ""]
    families = [(f, int(named["feeling"].isin(feelings_of(f)).sum())) for f in FAMILIES]
    n_students = int(df["student_id"].nunique())
    by_day = df.groupby("date").agg(mean=("mood", "mean"), n=("student_id", "nunique")).sort_index().tail(28)
    levels = None
    if n_students >= MIN_GROUP_FOR_LEVELS:
        attention = int(res["level"].isin(["Улаан", "Шар"]).sum())
        levels = {"attention": attention, "ok": int((res["level"] == "Ногоон").sum()),
                  "unknown": int((res["level"] == "Мэдээлэл дутуу").sum())}
    return {
        "n_students": n_students,
        "recent_mean": recent["mood"].mean() if len(recent) else None,
        "before_mean": before["mood"].mean() if len(before) else None,
        "completion": (recent.groupby("date")["student_id"].nunique().mean() / n_students) if len(recent) else 0,
        "families": families,
        "daily": [(d.strftime("%Y-%m-%d"), round(float(r["mean"]), 2), int(r["n"])) for d, r in by_day.iterrows()],
        "levels": levels,
    }


@app.route("/teacher")
def teacher():
    user = require_role("teacher")
    st = teacher_stats(user)
    if st is None:
        return render_template("teacher.html", user=user, empty=True)
    families = st["families"]
    return render_template(
        "teacher.html", user=user, empty=False, n_students=st["n_students"],
        recent_mean=st["recent_mean"], before_mean=st["before_mean"], completion=st["completion"],
        families=families, max_family=max([c for _, c in families] or [1]) or 1,
        chart=mood_chart([(d, m) for d, m, _ in st["daily"]], title="Ангийн өдрийн дундаж үнэлгээ"),
        levels=st["levels"], mascot=mascot("calm", "#7FD1A0", 96, "mm-float"),
    )


@app.route("/teacher/export.xlsx")
def teacher_export():
    user = require_role("teacher")
    st = teacher_stats(user)
    if st is None:
        abort(404)
    fmt = lambda v: round(float(v), 2) if v is not None else ""
    summary = [["Сургууль", user["school"]], ["Анги", user["class"]], ["Сурагчийн тоо", st["n_students"]],
               ["Сүүлийн 7 хоногийн дундаж", fmt(st["recent_mean"])], ["Өмнөх 7 хоногийн дундаж", fmt(st["before_mean"])],
               ["Өдөр бүрийн бүртгэл", f'{st["completion"]:.0%}']]
    log("export_teacher", f'{user["school"]} {user["class"]}')
    return _xlsx(export.teacher_workbook(user["school"], user["class"], summary, st["daily"], st["families"], st["levels"]),
                 "moodmate_class.xlsx")


# ---------------------------------------------------------------- админ
# ---------------------------------------------------------------- сэтгэл зүйч: багшийн эрх
def _own_teacher(user, user_id):
    target = db.get_user_by_id(user_id or "")
    if not target or target["role"] != "teacher" or target["school"] != user["school"]:
        raise ValueError("Энэ багш таны сургуульд бүртгэлгүй байна.")
    return target


@app.route("/teachers", methods=["GET", "POST"])
def teachers():
    """Сэтгэл зүйч өөрийн сургуулийн багшид эрх нээж, ангийг нь тохируулж, түр нууц үг өгнө."""
    user = require_role("psychologist")
    school = user["school"]
    classes = sorted(db.roster().query("school == @school")["class"].unique())
    issued, form = None, {}
    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            if action == "create":
                form = {"username": (request.form.get("username") or "").strip(),
                        "class": request.form.get("class") or "",
                        "group": request.form.get("group") or ""}
                if not USERNAME_RE.match(form["username"]):
                    raise ValueError("Нэвтрэх нэр 2–64 тэмдэгт: латин үсэг, тоо болон . _ @ + - байна.")
                if form["class"] not in classes:
                    raise ValueError("Ангиа жагсаалтаас сонгоно уу.")
                if form["group"] not in TEACHER_GROUPS:
                    raise ValueError("Бүлгийг сонгоно уу.")
                password = db.temp_password()
                new = db.create_user(form["username"], password, "teacher", school=school, klass=form["class"])
                conn_group = form["group"]
                db.set_teacher_group(new["user_id"], conn_group)
                db.set_must_change(new["user_id"], True)
                log("teacher_create", f"{new['username']} ({form['class']} {form['group']})")
                issued = {"username": new["username"], "password": password, "new": True}
                form = {}
            elif action == "password":
                target = _own_teacher(user, request.form.get("user_id"))
                password = db.temp_password()
                db.set_password(target["user_id"], password)
                db.set_must_change(target["user_id"], True)
                log("teacher_password", target["username"])
                issued = {"username": target["username"], "password": password, "new": False}
            elif action in ("activate", "deactivate"):
                target = _own_teacher(user, request.form.get("user_id"))
                db.set_active(target["user_id"], action == "activate")
                log("teacher_" + action, target["username"])
                flash(f"{target['username']}: эрх {'нээгдлээ' if action == 'activate' else 'хаагдлаа'}.")
            elif action == "class":
                target = _own_teacher(user, request.form.get("user_id"))
                klass = request.form.get("class") or ""
                group = request.form.get("group") or ""
                if klass not in classes:
                    raise ValueError("Ангиа жагсаалтаас сонгоно уу.")
                if group not in TEACHER_GROUPS:
                    raise ValueError("Бүлгийг сонгоно уу.")
                db.set_assignment(target["user_id"], school, klass)
                db.set_teacher_group(target["user_id"], group)
                log("teacher_class", f"{target['username']} → {klass} {group}")
                flash(f"{target['username']}: {klass} анги {group} бүлэг хариуцна.")
            else:
                raise ValueError("Үйлдэл буруу байна.")
        except ValueError as error:
            flash(str(error))
        if not issued:
            return redirect(url_for("teachers"))
    return render_template("teachers.html", teachers=db.list_teachers(school), classes=classes,
                           groups=TEACHER_GROUPS, issued=issued, form=form)


@app.route("/admin", methods=["GET", "POST"])
def admin():
    user = require_role("admin")
    if request.method == "POST":
        action = request.form.get("action")
        target = request.form.get("user_id", "")
        try:
            if action == "add_school":
                school = db.add_school(request.form.get("school", ""))
                log("school_add", school)
                flash(f"{school} сургууль нэмэгдлээ.")
                return redirect(url_for("admin"))
            if action == "create":
                role = request.form.get("role", "")
                new = db.create_user(
                    request.form.get("username", ""), request.form.get("password", ""), role,
                    school=request.form.get("school") or None, klass=request.form.get("class") or None,
                    student={"name": request.form.get("student_name", ""), "class": request.form.get("class", ""),
                             "group": request.form.get("group", "")} if role == "student" else None,
                )
                log("user_create", f"{new['username']} ({new['role']}, {new.get('school') or '-'})")
                flash(f"{new['username']} данс үүслээ.")
            elif action in ("deactivate", "activate"):
                if target == user["user_id"]:
                    raise ValueError("Өөрийн дансыг идэвхгүй болгох боломжгүй.")
                if not db.get_user_by_id(target):
                    raise ValueError("Хэрэглэгч олдсонгүй.")
                db.set_active(target, action == "activate")
                log("user_" + action, target)
                flash(f"{target}: {'идэвхжүүллээ' if action == 'activate' else 'идэвхгүй болголоо'}.")
            elif action == "password":
                if not db.get_user_by_id(target):
                    raise ValueError("Хэрэглэгч олдсонгүй.")
                db.set_password(target, request.form.get("password", ""))
                log("user_password_reset", target)
                flash(f"{target}-ийн нууц үг шинэчлэгдлээ.")
            elif action == "assign":
                db.set_assignment(target, request.form.get("school") or None, request.form.get("class") or None)
                log("user_assign", f"{target} → {request.form.get('school')} {request.form.get('class') or ''}".strip())
                flash(f"{target}-ийн хуваарилалт шинэчлэгдлээ.")
            else:
                raise ValueError("Үйлдэл буруу байна.")
        except ValueError as error:
            flash(str(error))
        return redirect(url_for("admin", role=request.args.get("role", "")))
    role_filter = request.args.get("role", "")
    users = db.list_users()
    if role_filter in db.ROLES:
        users = [u for u in users if u["role"] == role_filter]
    roster = db.roster()
    return render_template(
        "admin.html", users=users, role_filter=role_filter, roles=db.ROLES, role_names=db.ROLE_NAMES,
        schools=db.schools(), classes=sorted(roster["class"].unique()), me=user["user_id"],
        counts={r: sum(1 for u in db.list_users() if u["role"] == r) for r in db.ROLES},
    )


@app.route("/admin/export.xlsx")
def admin_export():
    require_role("admin")
    users = [dict(u, role_name=db.ROLE_NAMES.get(u["role"], u["role"])) for u in db.list_users()]
    df = load_data()
    roster = db.roster()
    schools = []
    for sch in db.schools():
        sub = df[df["school"] == sch]
        res = with_unrecorded(analyze(sub), sch) if len(sub) else None
        lv = res["level"].value_counts() if res is not None else {}
        schools.append([sch, int((roster["school"] == sch).sum()), int(len(sub)),
                        int(lv.get("Улаан", 0)), int(lv.get("Шар", 0)), int(lv.get("Ногоон", 0)), int(lv.get("Мэдээлэл дутуу", 0))])
    log("export_admin")
    return _xlsx(export.admin_workbook(users, schools, db.audit_entries(5000), db.reset_requests(status="all")),
                 "moodmate_admin.xlsx")


@app.route("/admin/audit")
def admin_audit():
    require_role("admin")
    return render_template("admin_audit.html", entries=db.audit_entries(300))


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="Энэ хуудсанд хандах эрх танд байхгүй."), 403


@app.errorhandler(413)
def request_too_large(_error):
    return render_template("error.html", code=413,
                           message="Файл 1GB-аас их байна. 1GB хүртэлх файл эсвэл бага хэмжээтэй файл сонгоно уу."), 413


# ---------------------------------------------------------------- чат
def _chat_thread_for_request(user, student_id_param):
    """Хэрэглэгч энэ урсгалд хандах эрхтэй эсэхийг шалгаад student_id буцаана."""
    if user["role"] not in ("student", "psychologist"):
        abort(403)  # Багш, админ сурагчийн чатыг уншихгүй
    if user["role"] == "student":
        return int(user["student_id"])
    if student_id_param is None:
        abort(400)
    sid = int(student_id_param)
    if sid not in set(school_students(user["school"])["student_id"]):
        abort(403)
    return sid


def _thread_meta(user, student_id) -> str:
    """Сэтгэл зүйчийн чатын толгойд: анги, бүлэг."""
    if user["role"] != "psychologist":
        return ""
    roster = school_students(user["school"])
    row = roster[roster["student_id"] == student_id]
    if row.empty:
        return user.get("school") or ""
    r = row.iloc[0]
    return f"{r['class']} анги · {r['group']} бүлэг"


def _chat_page(user, student_id):
    reader = "student" if user["role"] == "student" else "psychologist"
    chat.mark_read(student_id, reader)
    return render_template(
        "chat.html",
        is_psych=reader == "psychologist",
        thread_student_id=student_id,
        thread_name=student_name(student_id),
        thread_meta=_thread_meta(user, student_id),
        read_upto=chat.peer_read_upto(student_id, reader),
        school=user.get("school"),
        messages=chat.messages_for(student_id),
        max_length=chat.MAX_LENGTH,
    )


@app.route("/chat")
def student_chat():
    user = current_user()
    if user["role"] != "student":
        return redirect(url_for("psychologist_chats") if user["role"] == "psychologist" else url_for("dashboard"))
    return _chat_page(user, int(user["student_id"]))


@app.route("/psychologist/chat")
def psychologist_chats():
    user = current_user()
    if user["role"] != "psychologist":
        return redirect(url_for("dashboard"))
    roster = school_students(user["school"])
    names = roster.set_index("student_id").to_dict("index")
    threads = chat.threads_for(roster["student_id"])
    for thread in threads:
        info = names.get(thread["student_id"], {})
        thread.update(name=info.get("name", ""), klass=info.get("class", ""), group=info.get("group", ""))
    with_thread = {t["student_id"] for t in threads}
    others = [
        {"student_id": int(r["student_id"]), "name": r["name"], "klass": r["class"], "group": r["group"]}
        for r in roster.to_dict("records") if r["student_id"] not in with_thread
    ]
    return render_template("chat_list.html", threads=threads, others=others, school=user["school"])


@app.route("/psychologist/chat/<int:student_id>")
def psychologist_chat(student_id):
    user = current_user()
    if user["role"] != "psychologist":
        return redirect(url_for("dashboard"))
    return _chat_page(user, _chat_thread_for_request(user, student_id))


@app.route("/chat/send", methods=["POST"])
def chat_send():
    user = current_user()
    student_id = _chat_thread_for_request(user, request.form.get("student_id"))
    sender_name = student_name(student_id) if user["role"] == "student" else "Сэтгэл зүйч"
    wants_json = request.headers.get("X-Requested-With") == "fetch"
    try:
        message = chat.add_message(student_id, user["role"], sender_name, request.form.get("body", ""))
    except ValueError as error:
        if wants_json:
            return jsonify({"ok": False, "error": str(error)}), 400
        flash(str(error))
        message = None
    if wants_json:
        return jsonify({"ok": True, "message": message})
    if user["role"] == "student":
        return redirect(url_for("student_chat"))
    return redirect(url_for("psychologist_chat", student_id=student_id))


@app.route("/chat/poll")
def chat_poll():
    user = current_user()
    student_id = _chat_thread_for_request(user, request.args.get("student_id"))
    after = request.args.get("after", default=0, type=int)
    reader = "student" if user["role"] == "student" else "psychologist"
    messages = chat.messages_for(student_id, after)
    if messages:
        chat.mark_read(student_id, reader)
    return jsonify({"messages": messages, "read_upto": chat.peer_read_upto(student_id, reader)})
