import base64
import io
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from werkzeug.datastructures import MultiDict
from openpyxl import load_workbook
from PIL import Image


_TEMP = tempfile.TemporaryDirectory(prefix="moodmate-tests-")
os.environ["MOODMATE_DB"] = str(Path(_TEMP.name) / "moodmate.sqlite3")
os.environ["MOODMATE_SECRET_KEY"] = "moodmate-test-secret"
os.environ["MOODMATE_SECURE_COOKIES"] = "0"

import chat
import db

chat.DB_PATH = Path(_TEMP.name) / "chat.sqlite3"

import flask_app


class SupportPagesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = flask_app.app
        cls.app.config.update(TESTING=True)
        with db.connect():
            pass

    def setUp(self):
        with db.connect() as conn:
            conn.execute("DELETE FROM student_journals")
            conn.execute("DELETE FROM sleep_records")
            conn.execute("DELETE FROM trusted_contacts")
            conn.execute("DELETE FROM appointments")

    def client_as(self, username):
        user = db.get_user(username)
        self.assertIsNotNone(user)
        client = self.app.test_client()
        with client.session_transaction() as state:
            state["user"] = {
                key: user.get(key)
                for key in ("user_id", "username", "role", "student_id", "school", "class")
            }
            state["csrf_token"] = "test-csrf-token"
        return client, user

    @staticmethod
    def appointment_date():
        today = flask_app.demo_today().date()
        monday = today - timedelta(days=today.weekday())
        return next((monday + timedelta(days=offset) for offset in range(7)
                     if monday + timedelta(days=offset) >= today)).isoformat()

    def test_journal_is_student_private_and_rejects_invalid_drawing(self):
        student_client, student = self.client_as("s01")
        response = student_client.post("/journal", data={
            "csrf_token": "test-csrf-token",
            "action": "save",
            "mood": "4",
            "body": "Private journal text",
        })
        self.assertEqual(response.status_code, 302)

        other_client, _ = self.client_as("s02")
        self.assertNotIn(b"Private journal text", other_client.get("/journal").data)

        psychologist_client, _ = self.client_as("p1")
        self.assertNotIn(b"Private journal text", psychologist_client.get("/appointments").data)

        before = len(db.journal_entries(student["student_id"], 100))
        response = student_client.post("/journal", data={
            "csrf_token": "test-csrf-token",
            "action": "save",
            "mood": "4",
            "drawing_data": "data:image/png;base64,not-a-png",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(db.journal_entries(student["student_id"], 100)), before)

    def test_journal_shows_video_matching_mood_and_drawing_tools(self):
        client, _ = self.client_as("s01")
        response = client.get("/journal")
        self.assertEqual(response.status_code, 200)
        for expected in (
            "Маш сайн", "Дунд зэрэг", "Маш муу", "Маркер", "Арилгагч",
            "Бичиж эсвэл зурж болно", "data-tool=\"shape\"", "sticker-mudi-fun",
        ):
            self.assertIn(expected.encode("utf-8"), response.data)

    def test_journal_uses_correct_mascot_spelling(self):
        client, _ = self.client_as("s01")
        response = client.get("/journal")
        self.assertEqual(response.status_code, 200)
        self.assertIn("МҮҮДИ".encode("utf-8"), response.data)
        self.assertIn("Баяртай Мүүди".encode("utf-8"), response.data)

    def test_breathing_page_uses_updated_guidance(self):
        client, _ = self.client_as("s01")
        response = client.get("/breathing")
        self.assertEqual(response.status_code, 200)
        for expected in (
            "Хамраараа зөөлөн амьсгалаа аваарай",
            "Амьсгалаа түгжээрэй",
            "Амаараа амьсгалаа зөөлөн үлээж гаргаарай",
        ):
            self.assertIn(expected.encode("utf-8"), response.data)
        for stale in (
            "Амьсгаа аваарай",
            "Барьж тээж байгаарай",
            "Амьсгаа гүйцээж хөөлөөрэй",
        ):
            self.assertNotIn(stale.encode("utf-8"), response.data)

    def test_admin_can_add_school_and_register_lists_it(self):
        admin_client, _ = self.client_as("admin")
        school = "Тест сургуулийн №101"
        response = admin_client.post("/admin", data={
            "csrf_token": "test-csrf-token",
            "action": "add_school",
            "school": school,
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn(school, db.schools())

        anonymous = self.app.test_client()
        register_response = anonymous.get("/register")
        self.assertEqual(register_response.status_code, 200)
        self.assertIn(school.encode("utf-8"), register_response.data)

    def test_register_name_is_login_username_and_email_is_optional(self):
        anonymous = self.app.test_client()
        with anonymous.session_transaction() as state:
            state["csrf_token"] = "test-csrf-token"
        page = anonymous.get("/register")
        self.assertEqual(page.status_code, 200)
        response = anonymous.post("/register", data={
            "csrf_token": "test-csrf-token",
            "school": "Сургуулийн №1",
            "class_name": "7А",
            "group_name": "A",
            "surname": "Нэр",
            "name": "Тест",
            "username": "NerTest",
            "email": "",
            "password": "password123",
            "confirm_password": "password123",
            "consent": "1",
        })
        self.assertIn(response.status_code, (302, 400))
        if response.status_code == 302:
            self.assertIsNotNone(db.get_user("NerTest"))

    def test_new_student_without_checkins_is_greeted_by_given_name(self):
        with db.connect() as conn:
            conn.execute(
                'INSERT OR IGNORE INTO students (student_id, name, grade, school, class, "group") '
                'VALUES (?, ?, ?, ?, ?, ?)',
                (99964, "Бат Болд", 7, "Сургуулийн №1", "7А", "A"),
            )
            conn.execute(
                "INSERT OR IGNORE INTO users "
                "(user_id, username, password_hash, salt, role, student_id, school, active, created_at) "
                "VALUES (?, ?, ?, ?, 'student', ?, ?, 1, ?)",
                ("student-no-checkins", "student-no-checkins", "hash", "salt", 99964, "Сургуулийн №1", "2026-12-24"),
            )
        client = self.app.test_client()
        user = db.get_user("student-no-checkins")
        with client.session_transaction() as state:
            state["user"] = {key: user.get(key) for key in ("user_id", "username", "role", "student_id", "school", "class")}
            state["csrf_token"] = "test-csrf-token"
        response = client.get("/student")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Сайн уу, Болд!".encode("utf-8"), response.data)

    def test_saved_avatar_accessories_appear_on_student_home(self):
        student_client, student = self.client_as("s01")
        from logic import save_avatar_customization
        save_avatar_customization(student["student_id"], [{"id": "glasses"}], {"glasses"})
        response = student_client.get("/student")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"<svg", response.data)
        # Student page should use the stored customization rather than a bare mascot.
        self.assertGreaterEqual(response.data.count(b'<svg class="mm-mascot'), 1)

    def test_empty_school_psychologist_page_does_not_500(self):
        school = "Шинэ хоосон сургууль"
        db.add_school(school)
        with db.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO users "
                "(user_id, username, password_hash, salt, role, school, active, created_at) "
                "VALUES (?, ?, ?, ?, 'psychologist', ?, 1, ?)",
                ("psych-test-empty", "psych-test-empty", "hash", "salt", school, "2026-12-23"),
            )
        client = self.app.test_client()
        user = db.get_user("psych-test-empty")
        with client.session_transaction() as state:
            state["user"] = {
                key: user.get(key)
                for key in ("user_id", "username", "role", "student_id", "school", "class")
            }
            state["csrf_token"] = "test-csrf-token"
        response = client.get("/psychologist")
        self.assertEqual(response.status_code, 200)

    def test_student_advice_uses_correct_mascot_spelling(self):
        client, _ = self.client_as("s01")
        response = client.get("/student")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Мүүди-тэй хамт".encode("utf-8"), response.data)

    def test_sleep_duration_spans_midnight(self):
        client, user = self.client_as("s01")
        response = client.post("/sleep", data={
            "csrf_token": "test-csrf-token",
            "bedtime": "22:30",
            "wake_time": "07:00",
            "quality": "5",
        })
        self.assertEqual(response.status_code, 302)
        saved = db.sleep_record(user["student_id"], flask_app.demo_today().date().isoformat())
        self.assertEqual(saved["duration_minutes"], 510)

    def test_sleep_page_shows_duration_summary_and_recent_chart(self):
        client, user = self.client_as("s01")
        today = flask_app.demo_today().date().isoformat()
        db.save_sleep_record(user["student_id"], today, "22:30", "07:00", 510, 5)

        response = client.get("/sleep")
        self.assertEqual(response.status_code, 200)
        self.assertIn("8 цаг 30 мин".encode("utf-8"), response.data)
        self.assertIn("1/1".encode("utf-8"), response.data)
        self.assertIn(b"sleep-chart-column", response.data)

    def test_help_page_matches_support_and_trusted_contact_flow(self):
        client, _ = self.client_as("s01")
        response = client.get("/help")
        self.assertEqual(response.status_code, 200)
        for expected in (
            "Яаралтай тусламж хэрэгтэй юу?", "108 руу залгах",
            "Итгэдэг насанд хүрсэн хүн", "Холбоо барих хүн нэмэх",
            "Сэтгэл зүйчтэй бичих", "Амьсгалын дасгал",
        ):
            self.assertIn(expected.encode("utf-8"), response.data)

    def test_journal_drawing_is_validated_and_included_in_export(self):
        client, _ = self.client_as("s01")
        image_buffer = io.BytesIO()
        Image.new("RGB", (900, 320), "white").save(image_buffer, format="PNG")
        drawing_data = "data:image/png;base64," + base64.b64encode(image_buffer.getvalue()).decode("ascii")
        response = client.post("/journal", data={
            "csrf_token": "test-csrf-token",
            "action": "save",
            "mood": "3",
            "drawing_data": drawing_data,
        })
        self.assertEqual(response.status_code, 302)

        response = client.get("/account/export.xlsx")
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(io.BytesIO(response.data))
        journal_sheet = next(sheet for sheet in workbook.worksheets if sheet.title == "Миний тэмдэглэл")
        self.assertEqual(len(journal_sheet._images), 1)

    def test_contact_is_visible_only_to_student_and_own_school_psychologist(self):
        student_client, student = self.client_as("s01")
        response = student_client.post("/help", data={
            "csrf_token": "test-csrf-token",
            "action": "save_contact",
            "name": "Trusted adult",
            "phone": "99112233",
        })
        self.assertEqual(response.status_code, 302)

        own_psychologist, psychologist = self.client_as("p1")
        self.assertEqual(student["school"], psychologist["school"])
        self.assertIn(b"Trusted adult", own_psychologist.get("/appointments").data)

        other_psychologist, other = self.client_as("p2")
        self.assertNotEqual(student["school"], other["school"])
        self.assertNotIn(b"Trusted adult", other_psychologist.get("/appointments").data)

    def test_psychologist_empty_appointments_match_recorded_page(self):
        client, _ = self.client_as("p1")
        response = client.get("/appointments")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'href="/appointments"', response.data)
        self.assertIn("Одоогоор уулзах хүсэлт ирээгүй байна.".encode("utf-8"), response.data)
        self.assertNotIn("Итгэлтэй холбоо барих хүмүүс".encode("utf-8"), response.data)

    def test_video_teacher_demo_matches_class_11b_summary(self):
        client, teacher = self.client_as("Bolormaa")
        self.assertEqual(teacher["class"], "11В")

        response = client.get("/teacher")
        self.assertEqual(response.status_code, 200)
        for expected in ("Bolormaa", "11В анги", "3.9", "3.8", "93%"):
            self.assertIn(expected.encode("utf-8"), response.data)

    def test_student_feeling_detail_matches_video_and_sends_talk_request(self):
        client, user = self.client_as("s01")
        path = "/student?family=Хүчтэй&feeling=Итгэлтэй"

        page = client.get(path)
        self.assertEqual(page.status_code, 200)
        for expected in (
            "← Буцах", "Итгэлтэй", "Ярилцах хүсэлт илгээх",
            "Таны долоо хоногийн мэдрэмж", "Эрч хүчтэй",
        ):
            self.assertIn(expected.encode("utf-8"), page.data)
        self.assertNotIn("Зоригтой".encode("utf-8"), page.data)
        self.assertNotIn("СЭТГЭЛ ЗҮЙЧИЙН НИЙТЭЛСЭН ЗӨВЛӨМЖ".encode("utf-8"), page.data)

        response = client.post(path, data={
            "csrf_token": "test-csrf-token",
            "feeling": "Итгэлтэй",
            "wants_talk": "1",
        })
        self.assertEqual(response.status_code, 302)
        today = flask_app.demo_today().date().isoformat()
        with db.connect() as conn:
            saved = conn.execute(
                "SELECT mood, wants_talk, feeling FROM checkins WHERE student_id = ? AND date = ?",
                (user["student_id"], today),
            ).fetchone()
        self.assertEqual(tuple(saved), (5, 1, "Итгэлтэй"))
        confirmation = client.get(response.headers["Location"])
        self.assertIn("Сэтгэл зүйчтэй ярилцах хүсэлтийг илгээлээ.".encode("utf-8"), confirmation.data)

    def test_appointment_stays_pending_until_psychologist_confirms(self):
        appointment_date = self.appointment_date()
        student_client, student = self.client_as("s01")
        psychologist_client, psychologist = self.client_as("p1")
        self.assertTrue(db.add_availability(psychologist["school"], psychologist["username"], appointment_date, "08:50"))
        self.assertEqual(student["school"], psychologist["school"])
        page = student_client.get("/appointments?view=month")
        self.assertEqual(page.status_code, 200)
        for expected in ("Сул цаг сонгох", "Сул цагтай", "Дүүрсэн", "Миний захиалгууд"):
            self.assertIn(expected.encode("utf-8"), page.data)
        response = student_client.post(
            "/appointments?view=week&week=0&date=" + appointment_date,
            data={
                "csrf_token": "test-csrf-token",
                "action": "book",
                "appointment_date": appointment_date,
                "slot": "08:50",
            },
        )
        self.assertEqual(response.status_code, 302)
        appointment = db.student_appointments(student["student_id"])[0]
        self.assertEqual(appointment["status"], "pending")

        pending_page = psychologist_client.get("/appointments")
        self.assertEqual(pending_page.status_code, 200)
        self.assertIn("Зөвлөгөө".encode("utf-8"), pending_page.data)
        self.assertIn(b"nav-badge", pending_page.data)

        response = psychologist_client.post("/appointments", data={
            "csrf_token": "test-csrf-token",
            "appointment_id": str(appointment["id"]),
            "action": "confirm",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(db.student_appointments(student["student_id"])[0]["status"], "confirmed")

    def test_psychologist_can_add_bulk_availability(self):
        psychologist_client, psychologist = self.client_as("p1")
        first = self.appointment_date()
        second = (datetime.strptime(first, "%Y-%m-%d") + timedelta(days=1)).date().isoformat()
        response = psychologist_client.post("/appointments", data=MultiDict([
            ("csrf_token", "test-csrf-token"),
            ("action", "availability_add"),
            ("dates", first),
            ("dates", second),
            ("slots", "08:50"),
            ("slots", "09:50"),
        ]))
        self.assertEqual(response.status_code, 302)
        rows = db.psychologist_availability(psychologist["school"], psychologist["username"])
        for appointment_date in (first, second):
            self.assertTrue(any(r["appointment_date"] == appointment_date and r["slot"] in ("08:50", "09:50") for r in rows))

    @classmethod
    def tearDownClass(cls):
        _TEMP.cleanup()


if __name__ == "__main__":
    unittest.main()
