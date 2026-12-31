"""
Digital Complaint Management System for College
Flask + SQLite + Werkzeug Security + Real Gmail SMTP Notifications + Bootstrap 5

Note: Public student self-registration is disabled.
Student accounts are provisioned and managed exclusively by administrators.
"""

from __future__ import annotations

import hmac
import os
import re
import secrets
import smtplib
import sqlite3
import ssl
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from functools import wraps
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import click
from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

# ---------------------------------------------------------------------------
# Paths & Lightweight .env Loader (no external dependency required)
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
DATABASE_PATH = BASE_DIR / "complaints.db"

INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)


def _load_dotenv_file(env_path: Path) -> None:
    """Load key=value pairs from a local .env file without overriding env vars."""
    if not env_path.is_file():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        pass


_load_dotenv_file(BASE_DIR / ".env")


def _load_or_create_secret_key() -> str:
    """Return SECRET_KEY from env, or persist a strong random key in instance/."""
    env_key = os.environ.get("SECRET_KEY", "").strip()
    if env_key:
        return env_key

    key_file = INSTANCE_DIR / ".secret_key"
    if key_file.is_file():
        stored = key_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored

    generated = secrets.token_hex(32)
    key_file.write_text(generated, encoding="utf-8")
    try:
        os.chmod(key_file, 0o600)
    except OSError:
        pass
    return generated


# ---------------------------------------------------------------------------
# Application Configuration & Domain Constants
# ---------------------------------------------------------------------------
app = Flask(
    __name__,
    instance_path=str(INSTANCE_DIR),
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
)

app.config.update(
    SECRET_KEY=_load_or_create_secret_key(),
    UPLOAD_FOLDER=str(UPLOAD_FOLDER),
    DATABASE=str(DATABASE_PATH),
    MAX_CONTENT_LENGTH=6 * 1024 * 1024,  # 5 MB image + form overhead
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=4),
)

COLLEGE_NAME = os.environ.get("COLLEGE_NAME", "MUTHAYAMMAL COLLEGE OF ARTS AND SCIENCE")
COLLEGE_SHORT = os.environ.get("COLLEGE_SHORT", "MCAS")

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}

CATEGORIES = [
    "Infrastructure",
    "Classroom",
    "Laboratory",
    "Library",
    "Hostel",
    "Canteen",
    "Transportation",
    "Faculty",
    "Administration",
    "Other",
]

CATEGORY_ICONS = {
    "Infrastructure": "bi-building",
    "Classroom": "bi-easel2",
    "Laboratory": "bi-pc-display",
    "Library": "bi-book",
    "Hostel": "bi-house-door",
    "Canteen": "bi-cup-hot",
    "Transportation": "bi-bus-front",
    "Faculty": "bi-person-badge",
    "Administration": "bi-bank",
    "Other": "bi-three-dots",
}

DEPARTMENTS = [
    "Computer Applications",
    "Computer Science & Engineering",
    "Information Technology",
    "Electronics & Communication Engineering",
    "Electrical & Electronics Engineering",
    "Mechanical Engineering",
    "Civil Engineering",
    "Artificial Intelligence & Data Science",
    "Business Administration (MBA)",
    "Science & Humanities",
]

YEARS_OF_STUDY = [
    "1st Year",
    "2nd Year",
    "3rd Year",
    "4th Year",
    "PG - 1st Year",
    "PG - 2nd Year",
]

STATUSES = ["Submitted", "Pending", "In Progress", "Resolved", "Rejected"]

STATUS_BADGE_MAP = {
    "Submitted": "status-submitted",
    "Pending": "status-pending",
    "In Progress": "status-in-progress",
    "Resolved": "status-resolved",
    "Rejected": "status-rejected",
}

EMAIL_TYPE_REGISTRATION = "Complaint Registration Confirmation"
EMAIL_TYPE_ADMIN_SUBMISSION = "Admin Complaint Submission Alert"
EMAIL_TYPE_RESOLVED = "Complaint Resolved Notification"
EMAIL_TYPE_REPLY = "Admin Manual Reply"

SAMPLE_STUDENTS: list[tuple[str, str, str]] = [
    ("24uca101", "Arun Kumar", "24uca101@muthayammal.in"),
    ("24uca102", "Priya", "24uca102@muthayammal.in"),
    ("24uca103", "Karthik", "24uca103@muthayammal.in"),
    ("24uca104", "Divya", "24uca104@muthayammal.in"),
    ("24uca105", "Sanjay", "24uca105@muthayammal.in"),
    ("24uca106", "Nandhini", "24uca106@muthayammal.in"),
    ("24uca107", "Naveen", "24uca107@muthayammal.in"),
    ("24uca108", "Harini", "24uca108@muthayammal.in"),
    ("24uca109", "Praveen", "24uca109@muthayammal.in"),
    ("24uca110", "Keerthana", "24uca110@muthayammal.in"),
    ("24uca111", "Ajith", "24uca111@muthayammal.in"),
    ("24uca112", "Monisha", "24uca112@muthayammal.in"),
    ("24uca113", "Vignesh", "24uca113@muthayammal.in"),
    ("24uca114", "Swetha", "24uca114@muthayammal.in"),
    ("24uca115", "Dinesh", "24uca115@muthayammal.in"),
    ("24uca116", "Abinaya", "24uca116@muthayammal.in"),
    ("24uca117", "Rahul", "24uca117@muthayammal.in"),
    ("24uca118", "Yazhini", "24uca118@muthayammal.in"),
    ("24uca119", "Suresh", "24uca119@muthayammal.in"),
    ("24uca120", "Dharani", "24uca120@muthayammal.in"),
]

STUDENT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/-]{2,24}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


# ---------------------------------------------------------------------------
# Database Layer (SQLite with Parameterized Queries & Non-Destructive Migrations)
# ---------------------------------------------------------------------------
def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(
            app.config["DATABASE"],
            detect_types=sqlite3.PARSE_DECLTYPES,
            timeout=15.0,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(_exc: BaseException | None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def _migrate_students_schema(conn: sqlite3.Connection) -> None:
    """Safely preserve existing records while upgrading students table columns."""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(students)").fetchall()}
    if not cols:
        return

    # Upgrade legacy register_number/name table if present
    if "student_id" not in cols and "register_number" in cols and "name" in cols:
        has_email = "email" in cols
        email_expr = "lower(email)" if has_email else "''"
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute(
            """
            CREATE TABLE students_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL UNIQUE,
                student_name TEXT NOT NULL,
                department TEXT NOT NULL,
                year TEXT NOT NULL,
                email TEXT DEFAULT '',
                password_hash TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            f"""
            INSERT INTO students_new
                (id, student_id, student_name, department, year, email, password_hash, is_active, created_at)
            SELECT id, upper(register_number), name, department, year, {email_expr}, password_hash, 1,
                   COALESCE(created_at, datetime('now'))
            FROM students
            """
        )
        conn.execute("DROP TABLE students")
        conn.execute("ALTER TABLE students_new RENAME TO students")
        conn.execute("PRAGMA foreign_keys = ON")
        cols = {row[1] for row in conn.execute("PRAGMA table_info(students)").fetchall()}

    # Non-destructively add email column to existing student_id-based schema
    if "email" not in cols:
        conn.execute("ALTER TABLE students ADD COLUMN email TEXT DEFAULT ''")


def _migrate_complaints_schema(conn: sqlite3.Connection) -> None:
    """Non-destructively add student_email and resolved_at columns to existing complaints table."""
    cols = {
        row[1]
        for row in conn.execute("PRAGMA table_info(complaints)").fetchall()
    }
    if cols and "student_email" not in cols:
        conn.execute("ALTER TABLE complaints ADD COLUMN student_email TEXT DEFAULT ''")
    if cols and "resolved_at" not in cols:
        conn.execute("ALTER TABLE complaints ADD COLUMN resolved_at TEXT DEFAULT ''")


def _seed_sample_students(conn: sqlite3.Connection) -> None:
    """Idempotently initialize the 20 MCAS sample student accounts with default password name@123."""
    default_hash = generate_password_hash("name@123")
    for sid, sname, semail in SAMPLE_STUDENTS:
        exists = conn.execute(
            "SELECT 1 FROM students WHERE upper(student_id) = upper(?)", (sid,)
        ).fetchone()
        if not exists:
            conn.execute(
                """
                INSERT INTO students
                    (student_id, student_name, department, year, email, password_hash, is_active)
                VALUES (?, ?, 'Computer Applications', '1st Year', ?, ?, 1)
                """,
                (sid, sname, semail, default_hash),
            )


def init_db() -> None:
    """Create all required tables, run safe migrations, and initialize default admin."""
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL UNIQUE,
                student_name TEXT NOT NULL,
                department TEXT NOT NULL,
                year TEXT NOT NULL,
                email TEXT DEFAULT '',
                password_hash TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_id TEXT NOT NULL UNIQUE,
                student_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                subject TEXT NOT NULL,
                description TEXT NOT NULL,
                image_path TEXT,
                student_email TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Pending'
                    CHECK (status IN ('Submitted', 'Pending', 'In Progress', 'Resolved', 'Rejected')),
                admin_remarks TEXT DEFAULT '',
                complaint_date TEXT NOT NULL DEFAULT (date('now')),
                resolved_at TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS email_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_db_id INTEGER,
                complaint_id TEXT NOT NULL,
                student_db_id INTEGER,
                student_name TEXT NOT NULL,
                recipient_email TEXT NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                email_type TEXT NOT NULL,
                delivery_status TEXT NOT NULL CHECK (delivery_status IN ('Sent', 'Failed')),
                error_message TEXT DEFAULT '',
                sent_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (complaint_db_id) REFERENCES complaints (id) ON DELETE SET NULL,
                FOREIGN KEY (student_db_id) REFERENCES students (id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_complaints_student_id ON complaints (student_id);
            CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints (status);
            CREATE INDEX IF NOT EXISTS idx_complaints_category ON complaints (category);
            CREATE INDEX IF NOT EXISTS idx_complaints_cid ON complaints (complaint_id);
            CREATE INDEX IF NOT EXISTS idx_email_logs_cid ON email_logs (complaint_id);
            CREATE INDEX IF NOT EXISTS idx_email_logs_status ON email_logs (delivery_status);
            """
        )

        _migrate_students_schema(conn)
        _migrate_complaints_schema(conn)
        _seed_sample_students(conn)

        admin_count = conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
        if admin_count == 0:
            default_username = os.environ.get("ADMIN_USERNAME", "admin").strip() or "admin"
            env_password = os.environ.get("ADMIN_PASSWORD", "").strip()
            default_password = env_password if env_password else "Admin@12345"
            conn.execute(
                "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
                (default_username, generate_password_hash(default_password)),
            )
            if not env_password:
                print(
                    "[SECURITY NOTICE] Initialized default admin account "
                    f"('{default_username}'). Change its password using "
                    "`flask --app app set-admin` or set ADMIN_PASSWORD in .env."
                )

        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Gmail SMTP Notification Engine (Real smtplib + STARTTLS + Logging)
# ---------------------------------------------------------------------------
def get_mail_config() -> dict[str, Any]:
    """Read Gmail SMTP configuration dynamically from environment variables."""
    server = (
        os.environ.get("SMTP_HOST") or os.environ.get("MAIL_SERVER") or "smtp.gmail.com"
    ).strip() or "smtp.gmail.com"
    raw_port = (os.environ.get("SMTP_PORT") or os.environ.get("MAIL_PORT") or "587").strip()
    try:
        port = int(raw_port or "587")
    except ValueError:
        port = 587
    security = os.environ.get("SMTP_SECURITY", "").strip().upper()
    if security:
        use_tls = security in {"TLS", "STARTTLS", "TRUE", "1"}
    else:
        use_tls = os.environ.get("MAIL_USE_TLS", "true").strip().lower() not in {"false", "0", "no"}

    username = (os.environ.get("SMTP_USERNAME") or os.environ.get("MAIL_USERNAME") or "").strip()
    raw_password = os.environ.get("SMTP_PASSWORD") or os.environ.get("MAIL_PASSWORD") or ""
    # Strip spaces so 16-char Gmail App Passwords pasted in 4-char groups work seamlessly
    password = "".join(raw_password.split())
    admin_email = (os.environ.get("ADMIN_EMAIL") or username).strip()
    if admin_email.lower() == "your-admin-email@gmail.com":
        admin_email = username if username.lower() != "your-gmail@gmail.com" else ""

    placeholder_user = username.lower() in {"", "your-gmail@gmail.com", "your-college-email@gmail.com"}
    placeholder_pass = password.lower() in {"", "your-16-char-app-password"}
    configured = not placeholder_user and not placeholder_pass

    sender_name = (
        os.environ.get("MAIL_SENDER_NAME", "Muthayammal College of Arts and Science").strip()
        or "Muthayammal College of Arts and Science"
    )
    return {
        "server": server,
        "port": port,
        "use_tls": use_tls,
        "username": username,
        "password": password,
        "admin_email": admin_email,
        "sender_name": sender_name,
        "configured": configured,
    }


def is_smtp_configured() -> bool:
    return bool(get_mail_config()["configured"])


def build_registration_email(
    student_name: str, complaint_id: str, complaint_subject: str, submission_date: str
) -> tuple[str, str]:
    subject = "Your Complaint Has Been Successfully Registered."
    body = (
        f"Dear {student_name},\n\n"
        "Thank you for submitting your complaint through our Digital Complaint Management System.\n\n"
        "Your complaint has been successfully registered.\n\n"
        f"Complaint ID: {complaint_id}\n"
        f"Complaint Subject: {complaint_subject}\n"
        f"Submission Date: {submission_date}\n"
        "Current Status: Pending\n\n"
        "Our administration team will review your complaint and take the necessary action.\n\n"
        "Thank you for your cooperation.\n\n"
        "Regards,\n"
        "College Administration Team."
    )
    return subject, body


def build_admin_submission_email(
    student_name: str,
    student_code: str,
    student_email: str,
    complaint_id: str,
    complaint_subject: str,
    complaint_description: str,
    image_path: str | None,
) -> tuple[str, str]:
    photo_ref = image_path if image_path else "No photograph attached"
    subject = f"New Student Complaint Submitted – {complaint_id} (MCAS)"
    body = (
        "Dear Administrator,\n\n"
        "A new complaint has been submitted on the Muthayammal College of Arts and Science Digital Complaint Portal.\n\n"
        f"Student Name: {student_name}\n"
        f"Student ID: {student_code}\n"
        f"Student Email: {student_email}\n"
        f"Complaint ID: {complaint_id}\n"
        f"Complaint Subject: {complaint_subject}\n"
        f"Complaint Description:\n{complaint_description}\n\n"
        f"Complaint Photograph Reference: {photo_ref}\n\n"
        "Please review and take action in the Admin Dashboard.\n\n"
        "Regards,\n"
        "Muthayammal College of Arts and Science"
    )
    return subject, body


def build_resolution_email(
    student_name: str, complaint_id: str, complaint_subject: str, admin_remarks: str
) -> tuple[str, str]:
    remarks_text = admin_remarks.strip() if admin_remarks and admin_remarks.strip() else "Issue resolved by the administration team."
    subject = "Your College Complaint Has Been Resolved – MCAS"
    body = (
        "Dear Student,\n\n"
        "Thank you for submitting your complaint to Muthayammal College of Arts and Science.\n"
        "Your complaint has been reviewed and successfully resolved by the administration.\n\n"
        f"Complaint ID: {complaint_id}\n"
        f"Complaint Subject: {complaint_subject}\n"
        f"Admin Response: {remarks_text}\n"
        "Status: Resolved\n\n"
        "Thank you for helping us improve our college.\n\n"
        "Regards,\n"
        "College Administration\n"
        "Muthayammal College of Arts and Science."
    )
    return subject, body


def _smtp_send(recipient_email: str, subject: str, body: str) -> tuple[bool, str]:
    """Perform real SMTP send via Gmail STARTTLS. Returns (success, error_message)."""
    cfg = get_mail_config()
    if not cfg["configured"]:
        return (
            False,
            "Gmail SMTP is not configured. Set SMTP_USERNAME and your 16-character SMTP_PASSWORD in .env.",
        )

    clean_recipient = (recipient_email or "").strip().lower()
    if not clean_recipient or not EMAIL_RE.match(clean_recipient):
        return (
            False,
            "Student does not have a valid registered Gmail address.",
        )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((cfg["sender_name"], cfg["username"]))
    msg["To"] = clean_recipient
    msg.set_content(body)

    try:
        with smtplib.SMTP(cfg["server"], cfg["port"], timeout=15) as server:
            server.ehlo()
            if cfg["use_tls"]:
                context = ssl.create_default_context()
                server.starttls(context=context)
                server.ehlo()
            server.login(cfg["username"], cfg["password"])
            server.send_message(msg)
        return True, ""
    except smtplib.SMTPAuthenticationError:
        return (
            False,
            "Gmail authentication failed. Verify SMTP_USERNAME and your 16-character Gmail App Password (SMTP_PASSWORD).",
        )
    except smtplib.SMTPRecipientsRefused:
        return False, "Recipient email address was rejected by the SMTP server."
    except smtplib.SMTPException as exc:
        return False, f"SMTP error: {exc.__class__.__name__}: {str(exc)[:220]}"
    except OSError as exc:
        return False, f"Network/connection error: {str(exc)[:220]}"


def send_and_log_email(
    db: sqlite3.Connection,
    *,
    complaint_db_id: int | None,
    complaint_id: str,
    student_db_id: int | None,
    student_name: str,
    recipient_email: str,
    subject: str,
    body: str,
    email_type: str,
) -> tuple[bool, str]:
    """Send an email via Gmail SMTP and accurately persist delivery status in email_logs."""
    recipient_clean = (recipient_email or "").strip().lower()
    success, error_msg = _smtp_send(recipient_clean, subject, body)
    delivery_status = "Sent" if success else "Failed"

    db.execute(
        """
        INSERT INTO email_logs
            (complaint_db_id, complaint_id, student_db_id, student_name, recipient_email,
             subject, body, email_type, delivery_status, error_message, sent_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            complaint_db_id,
            complaint_id,
            student_db_id,
            student_name,
            recipient_clean or "(missing email)",
            subject,
            body,
            email_type,
            delivery_status,
            error_msg,
            utc_now_str(),
        ),
    )
    db.commit()
    return success, error_msg


def has_sent_resolution_email(db: sqlite3.Connection, complaint_id: str) -> bool:
    """Prevent duplicate resolution notifications for the same complaint."""
    row = db.execute(
        """
        SELECT 1 FROM email_logs
        WHERE upper(complaint_id) = upper(?)
          AND email_type = ?
          AND delivery_status = 'Sent'
        LIMIT 1
        """,
        (complaint_id, EMAIL_TYPE_RESOLVED),
    ).fetchone()
    return row is not None


# ---------------------------------------------------------------------------
# Security Helpers: CSRF, Validation, Safe Redirects & Uploads
# ---------------------------------------------------------------------------
def generate_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def _validate_csrf_token() -> bool:
    expected = session.get("_csrf_token", "")
    submitted = request.form.get("csrf_token") or request.headers.get("X-CSRFToken", "")
    if not expected or not submitted:
        return False
    return hmac.compare_digest(str(expected), str(submitted))


def is_safe_next_url(target: str | None) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")


def generate_complaint_id(db: sqlite3.Connection) -> str:
    year = datetime.now().year
    for _ in range(15):
        candidate = f"CMP-{year}-{secrets.token_hex(3).upper()}"
        exists = db.execute(
            "SELECT 1 FROM complaints WHERE complaint_id = ?", (candidate,)
        ).fetchone()
        if not exists:
            return candidate
    return f"CMP-{year}-{uuid4().hex[:8].upper()}"


def _is_valid_image_magic(stream: Any, ext: str) -> bool:
    """Verify file header bytes match JPG/JPEG or PNG format."""
    pos = stream.tell()
    header = stream.read(16)
    stream.seek(pos)
    if ext in {"jpg", "jpeg"}:
        return header.startswith(b"\xff\xd8\xff")
    if ext == "png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    return False


def validate_and_save_image(file_storage: Any, complaint_id: str) -> tuple[str | None, str | None]:
    """Validate extension, MIME magic bytes, and save securely under static/uploads."""
    if not file_storage or not file_storage.filename:
        return None, None

    original_name = secure_filename(file_storage.filename)
    if not original_name or "." not in original_name:
        return None, "Invalid image filename. Please upload a JPG, JPEG, or PNG file."

    ext = original_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return None, "Only JPG, JPEG, and PNG images are allowed."

    # Enforce 5 MB maximum file size on the uploaded image
    pos = file_storage.stream.tell()
    file_storage.stream.seek(0, os.SEEK_END)
    file_size = file_storage.stream.tell()
    file_storage.stream.seek(pos)
    if file_size > 5 * 1024 * 1024:
        return None, "Image exceeds the 5 MB maximum upload size."

    if not _is_valid_image_magic(file_storage.stream, ext):
        return None, "The uploaded file is not a valid JPG or PNG image."

    safe_name = f"{secure_filename(complaint_id)}_{uuid4().hex[:8]}.{ext}"
    dest_path = UPLOAD_FOLDER / safe_name
    file_storage.save(str(dest_path))
    return f"uploads/{safe_name}", None


def remove_uploaded_image(image_path: str | None) -> None:
    """Safely delete an uploaded image file confined to UPLOAD_FOLDER."""
    if not image_path:
        return
    filename = Path(image_path).name
    target = (UPLOAD_FOLDER / filename).resolve()
    try:
        target.relative_to(UPLOAD_FOLDER.resolve())
    except ValueError:
        return
    if target.is_file():
        try:
            target.unlink()
        except OSError:
            pass


def utc_now_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def format_display_datetime(value: str | None) -> str:
    if not value:
        return "—"
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(value[: len(fmt) + 4].strip(), fmt)
            if fmt == "%Y-%m-%d":
                return dt.strftime("%d %b %Y")
            return dt.strftime("%d %b %Y, %I:%M %p")
        except ValueError:
            continue
    return str(value)


def validate_password_strength(password: str) -> str | None:
    if len(password) < 6:
        return "Password must be at least 6 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must include at least one letter and one number."
    return None


# ---------------------------------------------------------------------------
# Request Guards, Context Processors & Security Headers
# ---------------------------------------------------------------------------
@app.before_request
def security_before_request() -> Any:
    if request.path.startswith("/static/uploads/"):
        abort(403)

    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        if not _validate_csrf_token():
            flash("Your session token expired or was invalid. Please try again.", "danger")
            referrer = request.referrer
            if referrer and urlparse(referrer).netloc == request.host:
                return redirect(referrer)
            return redirect(url_for("index"))


@app.after_request
def add_security_headers(response: Any) -> Any:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if (
        (session.get("student_db_id") or session.get("admin_id"))
        and response.mimetype == "text/html"
    ):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response


@app.context_processor
def inject_globals() -> dict[str, Any]:
    return {
        "csrf_token": generate_csrf_token,
        "college_name": COLLEGE_NAME,
        "college_short": COLLEGE_SHORT,
        "categories": CATEGORIES,
        "category_icons": CATEGORY_ICONS,
        "departments": DEPARTMENTS,
        "years_of_study": YEARS_OF_STUDY,
        "statuses": STATUSES,
        "status_badge_map": STATUS_BADGE_MAP,
        "current_year": datetime.now().year,
        "smtp_configured": is_smtp_configured(),
        "is_student_logged_in": bool(
            session.get("student_db_id") and session.get("role") == "student"
        ),
        "is_admin_logged_in": bool(session.get("admin_id") and session.get("role") == "admin"),
        "current_student_name": session.get("student_name", ""),
        "current_student_code": session.get("student_code", ""),
        "current_admin_username": session.get("admin_username", ""),
    }


app.jinja_env.filters["fmt_dt"] = format_display_datetime


# ---------------------------------------------------------------------------
# Authentication Decorators
# ---------------------------------------------------------------------------
def student_required(view: Any) -> Any:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if not session.get("student_db_id") or session.get("role") != "student":
            flash("Please log in with your Student ID to access this page.", "warning")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        student = get_db().execute(
            "SELECT id, student_id, student_name, is_active FROM students WHERE id = ?",
            (session["student_db_id"],),
        ).fetchone()
        if student is None:
            session.clear()
            flash("Your student account is no longer available. Please contact the administrator.", "warning")
            return redirect(url_for("login"))
        if not student["is_active"]:
            session.clear()
            flash("Your student account has been deactivated. Please contact the administrator.", "danger")
            return redirect(url_for("login"))
        session["student_name"] = student["student_name"]
        session["student_code"] = student["student_id"]
        return view(*args, **kwargs)

    return wrapped


def admin_required(view: Any) -> Any:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if not session.get("admin_id") or session.get("role") != "admin":
            flash("Administrator authentication required.", "warning")
            return redirect(url_for("admin_login", next=request.full_path.rstrip("?")))
        admin = get_db().execute(
            "SELECT id, username FROM admins WHERE id = ?", (session["admin_id"],)
        ).fetchone()
        if admin is None:
            session.clear()
            flash("Administrator session expired. Please sign in again.", "warning")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)

    return wrapped


# ---------------------------------------------------------------------------
# Public Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index() -> str:
    db = get_db()
    total_students = db.execute("SELECT COUNT(*) FROM students WHERE is_active = 1").fetchone()[0]
    total_complaints = db.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
    resolved_complaints = db.execute(
        "SELECT COUNT(*) FROM complaints WHERE status = 'Resolved'"
    ).fetchone()[0]
    stats = {
        "students": total_students,
        "total": total_complaints,
        "resolved": resolved_complaints,
        "categories": len(CATEGORIES),
    }
    return render_template("index.html", stats=stats)


# ---------------------------------------------------------------------------
# Student Authentication Routes (Admin-Managed Accounts Only; NO /register)
# ---------------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login() -> Any:
    if session.get("student_db_id") and session.get("role") == "student":
        return redirect(url_for("student_dashboard"))

    student_id_val = ""
    if request.method == "POST":
        student_id_val = request.form.get("student_id", "").strip().upper()
        password = request.form.get("password", "")
        next_url = request.form.get("next", "")

        if not student_id_val or not password:
            flash("Please enter both your Student ID and Password.", "danger")
            return (
                render_template("login.html", student_id=student_id_val, next_url=next_url),
                400,
            )

        student = get_db().execute(
            """
            SELECT id, student_id, student_name, password_hash, is_active
            FROM students
            WHERE upper(student_id) = ?
            """,
            (student_id_val,),
        ).fetchone()

        if student is None or not check_password_hash(student["password_hash"], password):
            flash("Invalid Student ID or Password.", "danger")
            return (
                render_template("login.html", student_id=student_id_val, next_url=next_url),
                401,
            )

        if not student["is_active"]:
            flash(
                "Your student account has been deactivated. Please contact the college administrator.",
                "danger",
            )
            return (
                render_template("login.html", student_id=student_id_val, next_url=next_url),
                403,
            )

        session.clear()
        session.permanent = True
        session["role"] = "student"
        session["student_db_id"] = student["id"]
        session["student_code"] = student["student_id"]
        session["student_name"] = student["student_name"]
        generate_csrf_token()

        flash(f"Welcome back, {student['student_name']}!", "success")
        if is_safe_next_url(next_url) and not next_url.startswith("/admin"):
            return redirect(next_url)
        return redirect(url_for("student_dashboard"))

    next_url = request.args.get("next", "")
    return render_template("login.html", student_id=student_id_val, next_url=next_url)


@app.route("/logout", methods=["POST"])
def logout() -> Any:
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("login"))


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password() -> Any:
    submitted_id = ""
    submitted = False
    if request.method == "POST":
        submitted_id = request.form.get("student_id", "").strip().upper()
        if not submitted_id:
            flash("Please enter your Student ID.", "danger")
            return render_template("forgot_password.html", submitted=False, student_id=""), 400
        submitted = True
        flash(
            "Password resets are managed securely by the College Grievance Administrator. "
            "Please visit or contact the Grievance Office with your College ID card to have your password reset.",
            "info",
        )
    return render_template("forgot_password.html", submitted=submitted, student_id=submitted_id)


# ---------------------------------------------------------------------------
# Student Dashboard, Complaint Submission & Tracking Routes
# ---------------------------------------------------------------------------
@app.route("/student/dashboard")
@student_required
def student_dashboard() -> str:
    db = get_db()
    student_db_id = session["student_db_id"]

    student = db.execute(
        """
        SELECT id, student_id, student_name, department, year, email, is_active, created_at
        FROM students WHERE id = ?
        """,
        (student_db_id,),
    ).fetchone()

    complaints = db.execute(
        """
        SELECT id, complaint_id, category, subject, description, image_path,
               status, admin_remarks, complaint_date, resolved_at, created_at, updated_at
        FROM complaints
        WHERE student_id = ?
        ORDER BY datetime(created_at) DESC, id DESC
        """,
        (student_db_id,),
    ).fetchall()

    counts = {
        "total": len(complaints),
        "submitted": sum(1 for c in complaints if c["status"] == "Submitted"),
        "pending": sum(1 for c in complaints if c["status"] in {"Pending", "Submitted"}),
        "in_progress": sum(1 for c in complaints if c["status"] == "In Progress"),
        "resolved": sum(1 for c in complaints if c["status"] == "Resolved"),
        "rejected": sum(1 for c in complaints if c["status"] == "Rejected"),
    }

    return render_template(
        "student_dashboard.html",
        student=student,
        complaints=complaints,
        counts=counts,
    )


@app.route("/student/change-password", methods=["POST"])
@student_required
def student_change_password() -> Any:
    """Allow an authenticated student to change their own password securely."""
    db = get_db()
    student_db_id = session["student_db_id"]
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    student = db.execute(
        "SELECT id, password_hash FROM students WHERE id = ?",
        (student_db_id,),
    ).fetchone()
    if student is None or not check_password_hash(student["password_hash"], current_password):
        flash("Current password is incorrect.", "danger")
        return redirect(url_for("student_dashboard"))

    if new_password != confirm_password:
        flash("New password and confirm password do not match.", "danger")
        return redirect(url_for("student_dashboard"))

    pwd_err = validate_password_strength(new_password)
    if pwd_err:
        flash(pwd_err, "danger")
        return redirect(url_for("student_dashboard"))

    db.execute(
        "UPDATE students SET password_hash = ? WHERE id = ?",
        (generate_password_hash(new_password), student_db_id),
    )
    db.commit()
    flash("Your password has been updated successfully.", "success")
    return redirect(url_for("student_dashboard"))


@app.route("/complaint/new", methods=["GET", "POST"])
@student_required
def complaint_form() -> Any:
    db = get_db()
    student_db_id = session["student_db_id"]
    student = db.execute(
        """
        SELECT id, student_id, student_name, department, year, email
        FROM students WHERE id = ?
        """,
        (student_db_id,),
    ).fetchone()

    today_str = date.today().isoformat()
    preview_id = generate_complaint_id(db)
    form_data: dict[str, str] = {
        "complaint_date": today_str,
        "email": student["email"] or "",
    }

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        category = request.form.get("category", "").strip()
        subject = request.form.get("subject", "").strip()
        description = request.form.get("description", "").strip()
        complaint_date = request.form.get("complaint_date", "").strip() or today_str
        image_file = request.files.get("image")

        form_data = {
            "email": email,
            "category": category,
            "subject": subject,
            "description": description,
            "complaint_date": complaint_date,
        }

        errors: list[str] = []
        if not email or not EMAIL_RE.match(email):
            errors.append("Please enter a valid Gmail / email address.")
        if category not in CATEGORIES:
            errors.append("Please select a valid complaint category.")
        if len(subject) < 4 or len(subject) > 150:
            errors.append("Complaint subject must be between 4 and 150 characters.")
        if len(description) < 10 or len(description) > 3000:
            errors.append("Complaint description must be between 10 and 3000 characters.")
        try:
            parsed_date = datetime.strptime(complaint_date, "%Y-%m-%d").date()
            if parsed_date > date.today():
                errors.append("Complaint date cannot be in the future.")
        except ValueError:
            errors.append("Please enter a valid complaint date.")

        complaint_id = generate_complaint_id(db)
        saved_image_path: str | None = None

        if not errors and image_file and image_file.filename:
            saved_image_path, img_err = validate_and_save_image(image_file, complaint_id)
            if img_err:
                errors.append(img_err)

        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "complaint_form.html",
                    student=student,
                    preview_id=preview_id,
                    today_str=today_str,
                    form_data=form_data,
                ),
                400,
            )

        now_str = utc_now_str()
        try:
            cursor = db.execute(
                """
                INSERT INTO complaints
                    (complaint_id, student_id, category, subject, description,
                     image_path, student_email, status, admin_remarks, complaint_date, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', '', ?, ?, ?)
                """,
                (
                    complaint_id,
                    student_db_id,
                    category,
                    subject,
                    description,
                    saved_image_path,
                    email,
                    complaint_date,
                    now_str,
                    now_str,
                ),
            )
            complaint_db_id = cursor.lastrowid
            if email and email != (student["email"] or "").strip().lower():
                db.execute(
                    "UPDATE students SET email = ? WHERE id = ?",
                    (email, student_db_id),
                )
            db.commit()
        except sqlite3.IntegrityError:
            remove_uploaded_image(saved_image_path)
            flash("Could not save complaint due to a duplicate ID conflict. Please retry.", "danger")
            return redirect(url_for("complaint_form"))

        # Send confirmation email to student & notification to configured admin email
        email_subject, email_body = build_registration_email(
            student_name=student["student_name"],
            complaint_id=complaint_id,
            complaint_subject=subject,
            submission_date=format_display_datetime(now_str),
        )
        sent_ok, mail_err = send_and_log_email(
            db,
            complaint_db_id=complaint_db_id,
            complaint_id=complaint_id,
            student_db_id=student_db_id,
            student_name=student["student_name"],
            recipient_email=email,
            subject=email_subject,
            body=email_body,
            email_type=EMAIL_TYPE_REGISTRATION,
        )

        admin_target = get_mail_config().get("admin_email", "")
        if admin_target:
            adm_subject, adm_body = build_admin_submission_email(
                student_name=student["student_name"],
                student_code=student["student_id"],
                student_email=email,
                complaint_id=complaint_id,
                complaint_subject=subject,
                complaint_description=description,
                image_path=saved_image_path,
            )
            send_and_log_email(
                db,
                complaint_db_id=complaint_db_id,
                complaint_id=complaint_id,
                student_db_id=student_db_id,
                student_name=student["student_name"],
                recipient_email=admin_target,
                subject=adm_subject,
                body=adm_body,
                email_type=EMAIL_TYPE_ADMIN_SUBMISSION,
            )

        if sent_ok:
            flash(
                f"Complaint submitted successfully! Tracking ID: {complaint_id}. "
                f"A confirmation email has been sent to {email}.",
                "success",
            )
        else:
            flash(
                f"Complaint submitted successfully! Tracking ID: {complaint_id}. "
                f"Confirmation email could not be sent yet ({mail_err}). "
                "The attempt has been logged for admin retry.",
                "warning",
            )
        return redirect(url_for("track_complaint", complaint_id=complaint_id))

    return render_template(
        "complaint_form.html",
        student=student,
        preview_id=preview_id,
        today_str=today_str,
        form_data=form_data,
    )


@app.route("/track", methods=["GET"])
def track_complaint() -> Any:
    is_student = bool(session.get("student_db_id") and session.get("role") == "student")
    is_admin = bool(session.get("admin_id") and session.get("role") == "admin")

    if not is_student and not is_admin:
        flash("Please log in with your Student ID to track your complaints securely.", "warning")
        next_target = request.full_path.rstrip("?")
        return redirect(url_for("login", next=next_target))

    db = get_db()
    if is_student:
        acct = db.execute(
            "SELECT is_active FROM students WHERE id = ?", (session["student_db_id"],)
        ).fetchone()
        if acct is None or not acct["is_active"]:
            session.clear()
            flash("Your student account has been deactivated. Please contact the administrator.", "danger")
            return redirect(url_for("login"))

    query_id = request.args.get("complaint_id", "").strip().upper()
    complaint = None
    not_found_message: str | None = None
    my_recent_ids: list[sqlite3.Row] = []

    if is_student:
        my_recent_ids = db.execute(
            """
            SELECT complaint_id, subject, status
            FROM complaints
            WHERE student_id = ?
            ORDER BY datetime(created_at) DESC
            LIMIT 6
            """,
            (session["student_db_id"],),
        ).fetchall()

    if query_id:
        row = db.execute(
            """
            SELECT c.id, c.complaint_id, c.student_id, c.category, c.subject, c.description,
                   c.image_path, c.status, c.admin_remarks, c.complaint_date, c.resolved_at,
                   c.created_at, c.updated_at,
                   s.student_name, s.student_id AS student_code, s.department, s.year,
                   COALESCE(NULLIF(c.student_email, ''), s.email) AS student_email
            FROM complaints c
            JOIN students s ON s.id = c.student_id
            WHERE upper(c.complaint_id) = ?
            """,
            (query_id,),
        ).fetchone()

        if row is None:
            not_found_message = f"No complaint found with ID '{query_id}'."
        elif is_student and row["student_id"] != session["student_db_id"]:
            not_found_message = (
                "You do not have permission to view this complaint. "
                "Students can only track complaints they submitted."
            )
        else:
            complaint = row

    timeline_steps = [
        {"key": "Submitted", "label": "Submitted", "desc": "Complaint received and logged."},
        {"key": "Pending", "label": "Pending Review", "desc": "Assigned for department review."},
        {"key": "In Progress", "label": "In Progress", "desc": "Action is actively underway."},
        {"key": "Resolved", "label": "Resolved", "desc": "Issue addressed and closed."},
    ]
    step_index_map = {"Submitted": 0, "Pending": 1, "In Progress": 2, "Resolved": 3, "Rejected": -1}
    current_step_index = step_index_map.get(complaint["status"], 1) if complaint else -1

    return render_template(
        "track_complaint.html",
        query_id=query_id,
        complaint=complaint,
        not_found_message=not_found_message,
        my_recent_ids=my_recent_ids,
        timeline_steps=timeline_steps,
        current_step_index=current_step_index,
        is_admin_viewer=is_admin,
    )


@app.route("/complaint-image/<complaint_id>")
def serve_complaint_image(complaint_id: str) -> Any:
    """Serve uploaded complaint photos strictly to the owner student or an admin."""
    is_student = bool(session.get("student_db_id") and session.get("role") == "student")
    is_admin = bool(session.get("admin_id") and session.get("role") == "admin")
    if not is_student and not is_admin:
        abort(403)

    row = get_db().execute(
        "SELECT student_id, image_path FROM complaints WHERE upper(complaint_id) = ?",
        (complaint_id.upper(),),
    ).fetchone()
    if row is None or not row["image_path"]:
        abort(404)

    if is_student and row["student_id"] != session["student_db_id"]:
        abort(403)

    filename = Path(row["image_path"]).name
    safe_target = (UPLOAD_FOLDER / filename).resolve()
    try:
        safe_target.relative_to(UPLOAD_FOLDER.resolve())
    except ValueError:
        abort(403)

    if not safe_target.is_file():
        abort(404)

    response = send_from_directory(str(UPLOAD_FOLDER), filename)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# ---------------------------------------------------------------------------
# Admin Authentication & Dashboard Routes
# ---------------------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login() -> Any:
    if session.get("admin_id") and session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))

    username = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        next_url = request.form.get("next", "")

        if not username or not password:
            flash("Please enter both admin username and password.", "danger")
            return render_template("admin_login.html", username=username, next_url=next_url), 400

        admin = get_db().execute(
            "SELECT id, username, password_hash FROM admins WHERE username = ?",
            (username,),
        ).fetchone()

        if admin is None or not check_password_hash(admin["password_hash"], password):
            flash("Invalid administrator credentials.", "danger")
            return render_template("admin_login.html", username=username, next_url=next_url), 401

        session.clear()
        session.permanent = True
        session["role"] = "admin"
        session["admin_id"] = admin["id"]
        session["admin_username"] = admin["username"]
        generate_csrf_token()

        flash("Signed in to Administrator Portal.", "success")
        if is_safe_next_url(next_url) and next_url.startswith("/admin"):
            return redirect(next_url)
        return redirect(url_for("admin_dashboard"))

    next_url = request.args.get("next", "")
    return render_template("admin_login.html", username=username, next_url=next_url)


@app.route("/admin/logout", methods=["POST"])
def admin_logout() -> Any:
    session.clear()
    flash("Admin logged out securely.", "info")
    return redirect(url_for("admin_login"))


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard() -> str:
    db = get_db()

    active_tab = request.args.get("tab", "overview").strip().lower()
    if active_tab not in {"overview", "complaints", "resolved", "emails", "students"}:
        active_tab = "overview"

    search_q = request.args.get("q", "").strip()
    filter_category = request.args.get("category", "").strip()
    filter_status = request.args.get("status", "").strip()
    email_status_filter = request.args.get("email_status", "").strip()

    # Global KPI counts (unfiltered)
    total_students = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    active_students = db.execute("SELECT COUNT(*) FROM students WHERE is_active = 1").fetchone()[0]
    total_complaints = db.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
    total_emails = db.execute("SELECT COUNT(*) FROM email_logs").fetchone()[0]
    failed_emails = db.execute(
        "SELECT COUNT(*) FROM email_logs WHERE delivery_status = 'Failed'"
    ).fetchone()[0]

    status_rows = db.execute(
        "SELECT status, COUNT(*) AS cnt FROM complaints GROUP BY status"
    ).fetchall()
    status_counts = {s: 0 for s in STATUSES}
    for r in status_rows:
        status_counts[r["status"]] = r["cnt"]

    category_rows = db.execute(
        "SELECT category, COUNT(*) AS cnt FROM complaints GROUP BY category ORDER BY cnt DESC"
    ).fetchall()
    category_counts = {cat: 0 for cat in CATEGORIES}
    for r in category_rows:
        category_counts[r["category"]] = r["cnt"]

    counts = {
        "students": total_students,
        "active_students": active_students,
        "inactive_students": total_students - active_students,
        "total": total_complaints,
        "submitted": status_counts["Submitted"],
        "pending": status_counts["Pending"],
        "pending_and_submitted": status_counts["Pending"] + status_counts["Submitted"],
        "in_progress": status_counts["In Progress"],
        "resolved": status_counts["Resolved"],
        "rejected": status_counts["Rejected"],
        "emails": total_emails,
        "failed_emails": failed_emails,
    }

    # Base complaint select including student Gmail and whether a resolution email was already sent
    complaint_select = """
        SELECT c.id, c.complaint_id, c.student_id, c.category, c.subject, c.description,
               c.image_path, c.status, c.admin_remarks, c.complaint_date, c.resolved_at,
               c.created_at, c.updated_at,
               s.student_name, s.student_id AS student_code, s.department, s.year,
               COALESCE(NULLIF(c.student_email, ''), s.email) AS student_email, s.is_active,
               EXISTS(
                   SELECT 1 FROM email_logs el
                   WHERE upper(el.complaint_id) = upper(c.complaint_id)
                     AND el.email_type = ?
                     AND el.delivery_status = 'Sent'
               ) AS resolution_email_sent
        FROM complaints c
        JOIN students s ON s.id = c.student_id
    """

    # Filtered complaints query (for All Complaints tab)
    where_clauses: list[str] = []
    params: list[Any] = [EMAIL_TYPE_RESOLVED]

    if search_q:
        like_term = f"%{search_q}%"
        where_clauses.append(
            "(upper(c.complaint_id) LIKE upper(?) "
            "OR upper(s.student_id) LIKE upper(?) "
            "OR lower(s.student_name) LIKE lower(?) "
            "OR lower(COALESCE(NULLIF(c.student_email, ''), s.email, '')) LIKE lower(?) "
            "OR lower(c.subject) LIKE lower(?))"
        )
        params.extend([like_term, like_term, like_term, like_term, like_term])

    if filter_category and filter_category in CATEGORIES:
        where_clauses.append("c.category = ?")
        params.append(filter_category)

    if filter_status and filter_status in STATUSES:
        where_clauses.append("c.status = ?")
        params.append(filter_status)

    sql = complaint_select
    if where_clauses:
        sql += " WHERE " + " AND ".join(where_clauses)
    sql += " ORDER BY datetime(c.created_at) DESC, c.id DESC"
    complaints = db.execute(sql, params).fetchall()

    # Dedicated Resolved Complaints list
    resolved_complaints = db.execute(
        complaint_select + " WHERE c.status = 'Resolved' ORDER BY datetime(c.updated_at) DESC, c.id DESC",
        [EMAIL_TYPE_RESOLVED],
    ).fetchall()

    recent_complaints = db.execute(
        """
        SELECT c.id, c.complaint_id, c.category, c.subject, c.status, c.created_at,
               s.student_name, s.student_id AS student_code,
               COALESCE(NULLIF(c.student_email, ''), s.email) AS student_email
        FROM complaints c
        JOIN students s ON s.id = c.student_id
        ORDER BY datetime(c.created_at) DESC, c.id DESC
        LIMIT 6
        """
    ).fetchall()

    # Email History logs
    email_where: list[str] = []
    email_params: list[Any] = []
    if email_status_filter in {"Sent", "Failed"}:
        email_where.append("delivery_status = ?")
        email_params.append(email_status_filter)
    email_sql = """
        SELECT id, complaint_db_id, complaint_id, student_db_id, student_name,
               recipient_email, subject, body, email_type, delivery_status,
               error_message, sent_at
        FROM email_logs
    """
    if email_where:
        email_sql += " WHERE " + " AND ".join(email_where)
    email_sql += " ORDER BY datetime(sent_at) DESC, id DESC"
    email_logs = db.execute(email_sql, email_params).fetchall()

    students = db.execute(
        """
        SELECT s.id, s.student_id, s.student_name, s.department, s.year, s.email, s.is_active, s.created_at,
               COUNT(c.id) AS complaint_count
        FROM students s
        LEFT JOIN complaints c ON c.student_id = s.id
        GROUP BY s.id
        ORDER BY datetime(s.created_at) DESC, s.id DESC
        """
    ).fetchall()

    return render_template(
        "admin_dashboard.html",
        active_tab=active_tab,
        counts=counts,
        status_counts=status_counts,
        category_counts=category_counts,
        complaints=complaints,
        resolved_complaints=resolved_complaints,
        recent_complaints=recent_complaints,
        email_logs=email_logs,
        students=students,
        search_q=search_q,
        filter_category=filter_category,
        filter_status=filter_status,
        email_status_filter=email_status_filter,
        mail_sender_email=get_mail_config()["username"] if is_smtp_configured() else "",
    )


# ---------------------------------------------------------------------------
# Admin Student Account Management Routes
# ---------------------------------------------------------------------------
@app.route("/admin/students/create", methods=["POST"])
@admin_required
def admin_create_student() -> Any:
    student_id = request.form.get("student_id", "").strip().upper()
    student_name = request.form.get("student_name", "").strip()
    department = request.form.get("department", "").strip()
    year = request.form.get("year", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    errors: list[str] = []
    if not STUDENT_ID_RE.match(student_id):
        errors.append("Student ID must be 3–25 characters (letters, numbers, '-' or '/').")
    if len(student_name) < 2 or len(student_name) > 100:
        errors.append("Student Name must be between 2 and 100 characters.")
    if department not in DEPARTMENTS:
        errors.append("Please select a valid department.")
    if year not in YEARS_OF_STUDY:
        errors.append("Please select a valid year of study.")
    if not EMAIL_RE.match(email):
        errors.append("Please enter a valid student Gmail / email address.")
    pwd_err = validate_password_strength(password)
    if pwd_err:
        errors.append(pwd_err)
    if confirm_password and password != confirm_password:
        errors.append("Password and Confirm Password do not match.")

    db = get_db()
    if not errors:
        existing = db.execute(
            "SELECT 1 FROM students WHERE upper(student_id) = ?", (student_id,)
        ).fetchone()
        if existing:
            errors.append(f"A student account with ID '{student_id}' already exists.")
        dup_email = db.execute(
            "SELECT 1 FROM students WHERE lower(email) = ? AND email != ''", (email,)
        ).fetchone()
        if dup_email:
            errors.append(f"Another student account already uses email '{email}'.")

    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(url_for("admin_dashboard", tab="students"))

    try:
        db.execute(
            """
            INSERT INTO students
                (student_id, student_name, department, year, email, password_hash, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                student_id,
                student_name,
                department,
                year,
                email,
                generate_password_hash(password),
                utc_now_str(),
            ),
        )
        db.commit()
    except sqlite3.IntegrityError:
        flash(f"A student account with ID '{student_id}' already exists.", "danger")
        return redirect(url_for("admin_dashboard", tab="students"))

    flash(
        f"Student account '{student_id}' ({student_name}, {email}) created successfully.",
        "success",
    )
    return redirect(url_for("admin_dashboard", tab="students"))


@app.route("/admin/students/<int:student_db_id>/edit", methods=["POST"])
@admin_required
def admin_edit_student(student_db_id: int) -> Any:
    student_id = request.form.get("student_id", "").strip().upper()
    student_name = request.form.get("student_name", "").strip()
    department = request.form.get("department", "").strip()
    year = request.form.get("year", "").strip()
    email = request.form.get("email", "").strip().lower()

    errors: list[str] = []
    if not STUDENT_ID_RE.match(student_id):
        errors.append("Student ID must be 3–25 characters (letters, numbers, '-' or '/').")
    if len(student_name) < 2 or len(student_name) > 100:
        errors.append("Student Name must be between 2 and 100 characters.")
    if department not in DEPARTMENTS:
        errors.append("Please select a valid department.")
    if year not in YEARS_OF_STUDY:
        errors.append("Please select a valid year of study.")
    if not EMAIL_RE.match(email):
        errors.append("Please enter a valid student Gmail / email address.")

    db = get_db()
    target = db.execute("SELECT id FROM students WHERE id = ?", (student_db_id,)).fetchone()
    if target is None:
        flash("Student account not found.", "danger")
        return redirect(url_for("admin_dashboard", tab="students"))

    if not errors:
        dup = db.execute(
            "SELECT 1 FROM students WHERE upper(student_id) = ? AND id != ?",
            (student_id, student_db_id),
        ).fetchone()
        if dup:
            errors.append(f"Another student already uses Student ID '{student_id}'.")
        dup_email = db.execute(
            "SELECT 1 FROM students WHERE lower(email) = ? AND email != '' AND id != ?",
            (email, student_db_id),
        ).fetchone()
        if dup_email:
            errors.append(f"Another student already uses email '{email}'.")

    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(url_for("admin_dashboard", tab="students"))

    db.execute(
        """
        UPDATE students
        SET student_id = ?, student_name = ?, department = ?, year = ?, email = ?
        WHERE id = ?
        """,
        (student_id, student_name, department, year, email, student_db_id),
    )
    db.commit()
    flash(f"Updated details for student '{student_id}' ({email}).", "success")
    return redirect(url_for("admin_dashboard", tab="students"))


@app.route("/admin/students/<int:student_db_id>/reset-password", methods=["POST"])
@admin_required
def admin_reset_student_password(student_db_id: int) -> Any:
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    errors: list[str] = []
    pwd_err = validate_password_strength(new_password)
    if pwd_err:
        errors.append(pwd_err)
    if new_password != confirm_password:
        errors.append("New Password and Confirm Password do not match.")

    db = get_db()
    student = db.execute(
        "SELECT id, student_id, student_name FROM students WHERE id = ?", (student_db_id,)
    ).fetchone()
    if student is None:
        flash("Student account not found.", "danger")
        return redirect(url_for("admin_dashboard", tab="students"))

    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(url_for("admin_dashboard", tab="students"))

    db.execute(
        "UPDATE students SET password_hash = ? WHERE id = ?",
        (generate_password_hash(new_password), student_db_id),
    )
    db.commit()
    flash(
        f"Password reset successfully for student '{student['student_id']}' ({student['student_name']}).",
        "success",
    )
    return redirect(url_for("admin_dashboard", tab="students"))


@app.route("/admin/students/<int:student_db_id>/toggle-status", methods=["POST"])
@admin_required
def admin_toggle_student_status(student_db_id: int) -> Any:
    db = get_db()
    student = db.execute(
        "SELECT id, student_id, student_name, is_active FROM students WHERE id = ?",
        (student_db_id,),
    ).fetchone()
    if student is None:
        flash("Student account not found.", "danger")
        return redirect(url_for("admin_dashboard", tab="students"))

    new_state = 0 if student["is_active"] else 1
    db.execute("UPDATE students SET is_active = ? WHERE id = ?", (new_state, student_db_id))
    db.commit()

    label = "activated" if new_state == 1 else "deactivated"
    flash(
        f"Student account '{student['student_id']}' ({student['student_name']}) has been {label}.",
        "success",
    )
    return redirect(url_for("admin_dashboard", tab="students"))


# ---------------------------------------------------------------------------
# Admin Complaint Management & Resolution Email Routes
# ---------------------------------------------------------------------------
@app.route("/admin/complaints/<int:complaint_db_id>/update", methods=["POST"])
@admin_required
def admin_update_complaint(complaint_db_id: int) -> Any:
    new_status = request.form.get("status", "").strip()
    admin_remarks = request.form.get("admin_remarks", "").strip()

    if new_status not in STATUSES:
        flash("Invalid complaint status selected.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    if len(admin_remarks) > 2000:
        flash("Admin remarks must be 2000 characters or fewer.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    db = get_db()
    existing = db.execute(
        """
        SELECT c.id, c.complaint_id, c.student_id, c.subject, c.status, c.resolved_at,
               s.student_name, COALESCE(NULLIF(c.student_email, ''), s.email) AS student_email
        FROM complaints c
        JOIN students s ON s.id = c.student_id
        WHERE c.id = ?
        """,
        (complaint_db_id,),
    ).fetchone()
    if existing is None:
        flash("Complaint not found.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    already_sent = has_sent_resolution_email(db, existing["complaint_id"])

    now_str = utc_now_str()
    resolved_at_val = now_str if new_status == "Resolved" else (existing["resolved_at"] or "")
    db.execute(
        """
        UPDATE complaints
        SET status = ?, admin_remarks = ?, resolved_at = ?, updated_at = ?
        WHERE id = ?
        """,
        (new_status, admin_remarks, resolved_at_val, now_str, complaint_db_id),
    )
    db.commit()

    # If updated to Resolved and no resolution email was sent previously, send it automatically!
    if new_status == "Resolved" and not already_sent:
        email_subject, email_body = build_resolution_email(
            student_name=existing["student_name"],
            complaint_id=existing["complaint_id"],
            complaint_subject=existing["subject"],
            admin_remarks=admin_remarks,
        )
        sent_ok, mail_err = send_and_log_email(
            db,
            complaint_db_id=existing["id"],
            complaint_id=existing["complaint_id"],
            student_db_id=existing["student_id"],
            student_name=existing["student_name"],
            recipient_email=existing["student_email"] or "",
            subject=email_subject,
            body=email_body,
            email_type=EMAIL_TYPE_RESOLVED,
        )
        if sent_ok:
            flash(
                f"Complaint {existing['complaint_id']} marked as Resolved and notification email sent to {existing['student_email']}.",
                "success",
            )
        else:
            flash(
                f"Complaint {existing['complaint_id']} marked as Resolved, but email failed ({mail_err}). Logged in Email History for retry.",
                "warning",
            )
        return redirect(url_for("admin_dashboard", tab="resolved"))

    flash(f"Updated complaint {existing['complaint_id']} to '{new_status}'.", "success")
    return redirect(
        url_for(
            "admin_dashboard",
            tab="complaints",
            q=request.form.get("return_q", ""),
            category=request.form.get("return_category", ""),
            status=request.form.get("return_status", ""),
        )
    )


@app.route("/admin/complaints/<int:complaint_db_id>/resolve", methods=["POST"])
@admin_required
def admin_resolve_complaint(complaint_db_id: int) -> Any:
    """Resolve a complaint, prevent duplicate emails, and send automatic Gmail notification."""
    db = get_db()
    row = db.execute(
        """
        SELECT c.id, c.complaint_id, c.student_id, c.subject, c.status, c.admin_remarks,
               s.student_name, s.email AS student_email
        FROM complaints c
        JOIN students s ON s.id = c.student_id
        WHERE c.id = ?
        """,
        (complaint_db_id,),
    ).fetchone()
    if row is None:
        flash("Complaint not found.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    submitted_remarks = request.form.get("admin_remarks", "").strip()
    final_remarks = submitted_remarks if submitted_remarks else (row["admin_remarks"] or "").strip()
    if len(final_remarks) > 2000:
        flash("Admin remarks must be 2000 characters or fewer.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    was_already_resolved = row["status"] == "Resolved"
    email_already_sent = has_sent_resolution_email(db, row["complaint_id"])

    # Step 1: Update status and resolution date in SQLite database FIRST
    now_str = utc_now_str()
    db.execute(
        """
        UPDATE complaints
        SET status = 'Resolved', admin_remarks = ?, resolved_at = ?, updated_at = ?
        WHERE id = ?
        """,
        (final_remarks, now_str, now_str, complaint_db_id),
    )
    db.commit()

    # Step 2: Prevent duplicate emails if Resolve is clicked repeatedly
    if email_already_sent:
        flash(
            f"Complaint {row['complaint_id']} is Resolved. Resolution email was already sent previously (duplicate skipped).",
            "info",
        )
        return redirect(url_for("admin_dashboard", tab="resolved"))

    # Step 3: Retrieve verified student Gmail and send automatic notification
    email_subject, email_body = build_resolution_email(
        student_name=row["student_name"],
        complaint_id=row["complaint_id"],
        complaint_subject=row["subject"],
        admin_remarks=final_remarks,
    )
    sent_ok, mail_err = send_and_log_email(
        db,
        complaint_db_id=row["id"],
        complaint_id=row["complaint_id"],
        student_db_id=row["student_id"],
        student_name=row["student_name"],
        recipient_email=row["student_email"] or "",
        subject=email_subject,
        body=email_body,
        email_type=EMAIL_TYPE_RESOLVED,
    )

    if sent_ok:
        prefix = "already resolved; resolution" if was_already_resolved else "resolved! Thank-you"
        flash(
            f"Complaint {row['complaint_id']} {prefix} Gmail sent to {row['student_email']}.",
            "success",
        )
    else:
        flash(
            f"Complaint {row['complaint_id']} marked as Resolved, but Gmail notification failed: {mail_err} "
            "Check Email History to retry.",
            "warning",
        )

    return redirect(url_for("admin_dashboard", tab="resolved"))


@app.route("/admin/complaints/<int:complaint_db_id>/in-progress", methods=["POST"])
@admin_required
def admin_in_progress_complaint(complaint_db_id: int) -> Any:
    """Quick-mark a complaint as In Progress."""
    db = get_db()
    row = db.execute(
        "SELECT id, complaint_id FROM complaints WHERE id = ?", (complaint_db_id,)
    ).fetchone()
    if row is None:
        flash("Complaint not found.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    db.execute(
        "UPDATE complaints SET status = 'In Progress', updated_at = ? WHERE id = ?",
        (utc_now_str(), complaint_db_id),
    )
    db.commit()
    flash(f"Complaint {row['complaint_id']} marked as In Progress.", "info")
    return redirect(url_for("admin_dashboard", tab="complaints"))


@app.route("/admin/complaints/<int:complaint_db_id>/reject", methods=["POST"])
@admin_required
def admin_reject_complaint(complaint_db_id: int) -> Any:
    db = get_db()
    row = db.execute(
        "SELECT id, complaint_id, admin_remarks FROM complaints WHERE id = ?",
        (complaint_db_id,),
    ).fetchone()
    if row is None:
        flash("Complaint not found.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    reason = request.form.get("admin_remarks", "").strip()
    final_remarks = reason if reason else (row["admin_remarks"] or "").strip()
    if len(final_remarks) > 2000:
        flash("Rejection remarks must be 2000 characters or fewer.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    db.execute(
        """
        UPDATE complaints
        SET status = 'Rejected', admin_remarks = ?, updated_at = ?
        WHERE id = ?
        """,
        (final_remarks, utc_now_str(), complaint_db_id),
    )
    db.commit()

    flash(f"Complaint {row['complaint_id']} has been marked as Rejected.", "info")
    return redirect(url_for("admin_dashboard", tab="complaints"))


@app.route("/admin/complaints/<int:complaint_db_id>/reply", methods=["POST"])
@admin_required
def admin_reply_complaint_email(complaint_db_id: int) -> Any:
    """Send a manual Gmail reply strictly to the complaint owner's registered email."""
    reply_subject = request.form.get("email_subject", "").strip()
    reply_message = request.form.get("email_message", "").strip()

    if len(reply_subject) < 3 or len(reply_subject) > 180:
        flash("Email subject must be between 3 and 180 characters.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))
    if len(reply_message) < 5 or len(reply_message) > 4000:
        flash("Email message must be between 5 and 4000 characters.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    db = get_db()
    # Security: ALWAYS look up the recipient strictly from the database (never trust form input)
    row = db.execute(
        """
        SELECT c.id, c.complaint_id, c.student_id, c.subject, c.status, c.resolved_at,
               s.student_name, s.student_id AS student_code,
               COALESCE(NULLIF(c.student_email, ''), s.email) AS student_email
        FROM complaints c
        JOIN students s ON s.id = c.student_id
        WHERE c.id = ?
        """,
        (complaint_db_id,),
    ).fetchone()
    if row is None:
        flash("Complaint not found.", "danger")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    formatted_body = (
        f"Dear {row['student_name']},\n\n"
        f"Student Name: {row['student_name']}\n"
        f"Student ID: {row['student_code']}\n"
        f"Complaint ID: {row['complaint_id']}\n"
        f"Complaint Subject: {row['subject']}\n"
        f"Current Status: {row['status']}\n\n"
        f"Admin Reply:\n{reply_message}\n\n"
        "Regards,\n"
        "Muthayammal College of Arts and Science — Administration Team"
    )

    sent_ok, mail_err = send_and_log_email(
        db,
        complaint_db_id=row["id"],
        complaint_id=row["complaint_id"],
        student_db_id=row["student_id"],
        student_name=row["student_name"],
        recipient_email=row["student_email"] or "",
        subject=reply_subject,
        body=formatted_body,
        email_type=EMAIL_TYPE_REPLY,
    )

    if sent_ok:
        flash(f"Manual reply sent via Gmail to {row['student_email']}.", "success")
    else:
        flash(f"Failed to send Gmail reply: {mail_err} Logged in Email History for retry.", "danger")
    return redirect(url_for("admin_dashboard", tab="emails"))


@app.route("/admin/emails/test", methods=["POST"])
@admin_required
def admin_test_email() -> Any:
    """Send a live Gmail SMTP test email and report connection/delivery status."""
    cfg = get_mail_config()
    target_email = (request.form.get("test_recipient") or cfg.get("admin_email") or cfg.get("username") or "").strip().lower()
    if not target_email or not EMAIL_RE.match(target_email):
        flash(
            "Please enter a valid recipient email or configure ADMIN_EMAIL / SMTP_USERNAME in .env.",
            "danger",
        )
        return redirect(url_for("admin_dashboard", tab="emails"))

    subject = "MCAS Digital Complaint System — Gmail SMTP Test"
    body = (
        "Hello Administrator,\n\n"
        "This is a test email from the Muthayammal College of Arts and Science (MCAS) "
        "Digital Complaint Management System.\n\n"
        f"SMTP Host: {cfg['server']}:{cfg['port']} (TLS: {cfg['use_tls']})\n"
        f"Sender: {cfg['username']}\n"
        f"Timestamp (UTC): {utc_now_str()}\n\n"
        "Your Gmail SMTP configuration is working correctly."
    )
    db = get_db()
    sent_ok, mail_err = send_and_log_email(
        db,
        complaint_db_id=None,
        complaint_id="SMTP-TEST",
        student_db_id=None,
        student_name="Administrator (SMTP Test)",
        recipient_email=target_email,
        subject=subject,
        body=body,
        email_type="SMTP Test Email",
    )
    if sent_ok:
        flash(
            f"SMTP connection successful! Test email delivered to {target_email}.",
            "success",
        )
    else:
        flash(
            f"SMTP test failed: {mail_err}",
            "danger",
        )
    return redirect(url_for("admin_dashboard", tab="emails"))


@app.route("/admin/emails/<int:log_id>/retry", methods=["POST"])
@admin_required
def admin_retry_email(log_id: int) -> Any:
    """Retry sending a previously failed email using the student's current verified email."""
    db = get_db()
    log_row = db.execute(
        """
        SELECT el.id, el.complaint_db_id, el.complaint_id, el.student_db_id,
               el.student_name, el.recipient_email, el.subject, el.body,
               el.email_type, el.delivery_status,
               s.email AS current_student_email
        FROM email_logs el
        LEFT JOIN students s ON s.id = el.student_db_id
        WHERE el.id = ?
        """,
        (log_id,),
    ).fetchone()
    if log_row is None:
        flash("Email log record not found.", "danger")
        return redirect(url_for("admin_dashboard", tab="emails"))

    if log_row["delivery_status"] == "Sent":
        flash("This email was already sent successfully.", "info")
        return redirect(url_for("admin_dashboard", tab="emails"))

    # Prefer the student's latest verified email from SQLite
    target_email = (log_row["current_student_email"] or "").strip() or log_row["recipient_email"]
    if target_email == "(missing email)":
        target_email = ""

    sent_ok, mail_err = _smtp_send(target_email, log_row["subject"], log_row["body"])
    now_str = utc_now_str()

    if sent_ok:
        db.execute(
            """
            UPDATE email_logs
            SET recipient_email = ?, delivery_status = 'Sent', error_message = '', sent_at = ?
            WHERE id = ?
            """,
            (target_email.lower(), now_str, log_id),
        )
        db.commit()
        flash(f"Retry successful! Email for {log_row['complaint_id']} sent to {target_email}.", "success")
    else:
        db.execute(
            """
            UPDATE email_logs
            SET recipient_email = ?, delivery_status = 'Failed', error_message = ?, sent_at = ?
            WHERE id = ?
            """,
            (target_email.lower() if target_email else "(missing email)", mail_err, now_str, log_id),
        )
        db.commit()
        flash(f"Retry failed for {log_row['complaint_id']}: {mail_err}", "danger")

    return redirect(url_for("admin_dashboard", tab="emails"))


@app.route("/admin/complaints/<int:complaint_db_id>/delete", methods=["POST"])
@admin_required
def admin_delete_complaint(complaint_db_id: int) -> Any:
    db = get_db()
    existing = db.execute(
        "SELECT complaint_id, image_path FROM complaints WHERE id = ?", (complaint_db_id,)
    ).fetchone()
    if existing is None:
        flash("Complaint not found or already deleted.", "warning")
        return redirect(url_for("admin_dashboard", tab="complaints"))

    db.execute("DELETE FROM complaints WHERE id = ?", (complaint_db_id,))
    db.commit()
    remove_uploaded_image(existing["image_path"])

    flash(f"Complaint {existing['complaint_id']} has been deleted.", "success")
    return redirect(url_for("admin_dashboard", tab="complaints"))


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------
@app.errorhandler(403)
def forbidden(_err: Any) -> Any:
    return (
        render_template(
            "error.html",
            code=403,
            title="Access Denied",
            message="You do not have permission to access this resource.",
        ),
        403,
    )


@app.errorhandler(404)
def not_found(_err: Any) -> Any:
    return (
        render_template(
            "error.html",
            code=404,
            title="Page Not Found",
            message="The page you are looking for could not be found.",
        ),
        404,
    )


@app.errorhandler(RequestEntityTooLarge)
def file_too_large(_err: Any) -> Any:
    flash("Uploaded file is too large. Maximum allowed image size is 5 MB.", "danger")
    if request.referrer and urlparse(request.referrer).netloc == request.host:
        return redirect(request.referrer)
    return redirect(url_for("complaint_form"))


@app.errorhandler(500)
def server_error(err: Any) -> Any:
    app.logger.exception("Unhandled 500 Internal Server Error on %s: %s", request.path, err)
    return (
        render_template(
            "error.html",
            code=500,
            title="Internal Server Error",
            message="Something went wrong on our end. Please try again later.",
        ),
        500,
    )


# ---------------------------------------------------------------------------
# CLI Commands for Admin & Student Provisioning
# ---------------------------------------------------------------------------
@app.cli.command("init-db")
def cli_init_db() -> None:
    """Initialize SQLite tables and default admin if missing."""
    init_db()
    click.echo("Database initialized successfully.")


@app.cli.command("set-admin")
@click.option("--username", prompt="Admin username", help="Administrator username.")
@click.option(
    "--password",
    prompt=True,
    hide_input=True,
    confirmation_prompt=True,
    help="New administrator password (min 6 chars, letters + digits).",
)
def cli_set_admin(username: str, password: str) -> None:
    """Create or update an administrator account securely."""
    init_db()
    username = username.strip()
    if len(username) < 3:
        raise click.ClickException("Username must be at least 3 characters.")
    pwd_err = validate_password_strength(password)
    if pwd_err:
        raise click.ClickException(pwd_err)

    conn = sqlite3.connect(app.config["DATABASE"])
    try:
        pw_hash = generate_password_hash(password)
        existing = conn.execute(
            "SELECT id FROM admins WHERE username = ?", (username,)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE admins SET password_hash = ? WHERE username = ?",
                (pw_hash, username),
            )
            click.echo(f"Updated password for admin user '{username}'.")
        else:
            conn.execute(
                "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
                (username, pw_hash),
            )
            click.echo(f"Created new admin user '{username}'.")
        conn.commit()
    finally:
        conn.close()


@app.cli.command("create-student")
@click.option("--student-id", prompt="Student ID", help="Unique student ID (e.g. 22CSE001).")
@click.option("--name", prompt="Student Name", help="Full name of the student.")
@click.option("--email", prompt="Student Gmail", help="Student Gmail address for notifications.")
@click.option(
    "--department",
    prompt="Department",
    type=click.Choice(DEPARTMENTS, case_sensitive=False),
    help="Student department.",
)
@click.option(
    "--year",
    prompt="Year of Study",
    type=click.Choice(YEARS_OF_STUDY, case_sensitive=False),
    help="Year of study.",
)
@click.option(
    "--password",
    prompt=True,
    hide_input=True,
    confirmation_prompt=True,
    help="Initial student password (min 6 chars, letters + digits).",
)
def cli_create_student(
    student_id: str, name: str, email: str, department: str, year: str, password: str
) -> None:
    """Provision a student account from the command line."""
    init_db()
    student_id = student_id.strip().upper()
    name = name.strip()
    email = email.strip().lower()
    if not STUDENT_ID_RE.match(student_id):
        raise click.ClickException("Invalid Student ID format.")
    if not EMAIL_RE.match(email):
        raise click.ClickException("Invalid email address.")
    pwd_err = validate_password_strength(password)
    if pwd_err:
        raise click.ClickException(pwd_err)

    conn = sqlite3.connect(app.config["DATABASE"])
    try:
        conn.execute(
            """
            INSERT INTO students
                (student_id, student_name, department, year, email, password_hash, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (student_id, name, department, year, email, generate_password_hash(password), utc_now_str()),
        )
        conn.commit()
        click.echo(f"Created student account '{student_id}' ({name}, {email}).")
    except sqlite3.IntegrityError:
        raise click.ClickException(f"Student ID '{student_id}' already exists.")
    finally:
        conn.close()


# Automatically initialize DB and run safe migrations on startup
init_db()


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=debug_mode)
