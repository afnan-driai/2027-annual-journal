import smtplib
from email.message import EmailMessage
import os
import sqlite3
from functools import wraps
from flask import Flask, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "journal_2027.db")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-in-prod-2027")
KOFI_URL = os.environ.get("KOFI_URL", "https://ko-fi.com/afnandriai")
def load_dotenv_file(path=".env"):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))

load_dotenv_file()
ADMIN_EMAIL = "afnan.driai@gmail.com"
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            display_name TEXT NOT NULL,
            theme TEXT NOT NULL DEFAULT 'cozy',
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS goal_boxes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            year INTEGER NOT NULL DEFAULT 2027,
            slot_index INTEGER NOT NULL,
            title TEXT NOT NULL DEFAULT '',
            completed INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            UNIQUE (user_id, year, slot_index)
        );

        CREATE TABLE IF NOT EXISTS trackers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            chart_type TEXT NOT NULL DEFAULT 'pie',
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS tracker_options (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracker_id INTEGER NOT NULL,
            label TEXT NOT NULL,
            color_hex TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (tracker_id) REFERENCES trackers (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS tracker_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracker_id INTEGER NOT NULL,
            entry_date TEXT NOT NULL,
            option_id INTEGER,
            FOREIGN KEY (tracker_id) REFERENCES trackers (id) ON DELETE CASCADE,
            FOREIGN KEY (option_id) REFERENCES tracker_options (id) ON DELETE SET NULL,
            UNIQUE (tracker_id, entry_date)
        );

        CREATE TABLE IF NOT EXISTS note_pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL DEFAULT 'Untitled Note',
            content TEXT NOT NULL DEFAULT '',
            sort_order INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            category TEXT NOT NULL DEFAULT 'idea',
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS notification_reads (
            user_id INTEGER NOT NULL,
            notification_id INTEGER NOT NULL,
            read_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, notification_id),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (notification_id) REFERENCES notifications (id) ON DELETE CASCADE
        );
        """
    )

    # Safe column guard for older DBs
    tracker_cols = {r["name"] for r in conn.execute("PRAGMA table_info(trackers)").fetchall()}
    if "sort_order" not in tracker_cols:
        conn.execute("ALTER TABLE trackers ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0")

    opt_cols = {r["name"] for r in conn.execute("PRAGMA table_info(tracker_options)").fetchall()}
    if "sort_order" not in opt_cols:
        conn.execute("ALTER TABLE tracker_options ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0")

    conn.commit()
    conn.close()


def seed_user_defaults(conn, user_id):
    for i in range(1, 7):
        conn.execute(
            """
            INSERT OR IGNORE INTO goal_boxes (user_id, year, slot_index, title, completed)
            VALUES (?, 2027, ?, ?, 0)
            """,
            (user_id, i - 1, f"Goal #{i}"),
        )

    existing = conn.execute(
        "SELECT id FROM trackers WHERE user_id = ? LIMIT 1", (user_id,)
    ).fetchone()
    if not existing:
        cur = conn.execute(
            """
            INSERT INTO trackers (user_id, name, chart_type, sort_order)
            VALUES (?, 'Mood & Energy', 'pie', 0)
            """,
            (user_id,),
        )
        tracker_id = cur.lastrowid
        starter_options = [
            ("Great", "#4B7BEC", 0),
            ("Okay", "#A57DF5", 1),
            ("meh", "#F59E0B", 2),
        ]
        for label, color_hex, order in starter_options:
            conn.execute(
                """
                INSERT INTO tracker_options (tracker_id, label, color_hex, sort_order)
                VALUES (?, ?, ?, ?)
                """,
                (tracker_id, label, color_hex, order),
            )


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required."}), 401
        return fn(*args, **kwargs)

    return wrapper


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/auth/signup")
def signup():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    display_name = (data.get("display_name") or "").strip() or email.split("@")[0]

    if not email or len(password) < 6:
        return jsonify({"error": "Valid email and 6+ char password required."}), 400

    conn = get_connection()
    if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
        conn.close()
        return jsonify({"error": "An account with that email already exists."}), 409

    cur = conn.execute(
        """
        INSERT INTO users (email, password_hash, display_name, theme)
        VALUES (?, ?, ?, 'cozy')
        """,
        (email, generate_password_hash(password), display_name),
    )
    user_id = cur.lastrowid
    seed_user_defaults(conn, user_id)
    conn.commit()
    conn.close()

    session["user_id"] = user_id
    return jsonify({"ok": True}), 201


@app.post("/api/auth/login")
def login():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    session["user_id"] = user["id"]
    return jsonify({"ok": True})


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


@app.get("/api/me")
@login_required
def me():
    conn = get_connection()
    user = conn.execute(
        "SELECT id, email, display_name, theme, is_admin FROM users WHERE id = ?",
        (session["user_id"],),
    ).fetchone()
    conn.close()
    if not user:
        session.clear()
        return jsonify({"error": "User not found."}), 404
    return jsonify({"user": dict(user), "kofi_url": KOFI_URL})


@app.patch("/api/me")
@login_required
def update_me():
    data = request.get_json(force=True)
    conn = get_connection()
    user = conn.execute(
        "SELECT display_name, theme FROM users WHERE id = ?", (session["user_id"],)
    ).fetchone()
    display_name = (data.get("display_name") or user["display_name"]).strip()
    theme = data.get("theme") if data.get("theme") in {"cozy", "night", "summer_warm"} else user["theme"]

    conn.execute(
        "UPDATE users SET display_name = ?, theme = ? WHERE id = ?",
        (display_name, theme, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# --- Flexible 2027 Goals ---
@app.get("/api/goals")
@login_required
def get_goals():
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT id, slot_index, title, completed
        FROM goal_boxes
        WHERE user_id = ? AND year = 2027
        ORDER BY slot_index ASC
        """,
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return jsonify(
        {
            "goals": [
                {
                    "id": r["id"],
                    "slot_index": r["slot_index"],
                    "title": r["title"],
                    "completed": bool(r["completed"]),
                }
                for r in rows
            ]
        }
    )


@app.post("/api/goals")
@login_required
def create_goal():
    data = request.get_json(force=True)
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Goal title required."}), 400

    conn = get_connection()
    row = conn.execute(
        """
        SELECT COALESCE(MAX(slot_index), -1) + 1 AS next_slot
        FROM goal_boxes
        WHERE user_id = ? AND year = 2027
        """,
        (session["user_id"],),
    ).fetchone()
    next_slot = row["next_slot"]
    cur = conn.execute(
        """
        INSERT INTO goal_boxes (user_id, year, slot_index, title, completed)
        VALUES (?, 2027, ?, ?, 0)
        """,
        (session["user_id"], next_slot, title),
    )
    goal_id = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "goal": {"id": goal_id, "slot_index": next_slot, "title": title, "completed": False}}), 201


@app.patch("/api/goals/<int:slot_index>")
@login_required
def update_goal(slot_index):
    data = request.get_json(force=True)
    title = (data.get("title") or "").strip()
    completed = 1 if data.get("completed") else 0

    conn = get_connection()
    conn.execute(
        """
        UPDATE goal_boxes
        SET title = ?, completed = ?
        WHERE user_id = ? AND year = 2027 AND slot_index = ?
        """,
        (title, completed, session["user_id"], slot_index),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.delete("/api/goals/<int:slot_index>")
@login_required
def delete_goal(slot_index):
    conn = get_connection()
    conn.execute(
        """
        DELETE FROM goal_boxes
        WHERE user_id = ? AND year = 2027 AND slot_index = ?
        """,
        (session["user_id"], slot_index),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# --- Trackers & Pixel Entries ---
@app.get("/api/trackers")
@login_required
def get_trackers():
    conn = get_connection()
    tracker_rows = conn.execute(
        """
        SELECT id, name, chart_type, sort_order
        FROM trackers
        WHERE user_id = ?
        ORDER BY sort_order ASC, id ASC
        """,
        (session["user_id"],),
    ).fetchall()

    result = []
    for t in tracker_rows:
        opt_rows = conn.execute(
            """
            SELECT id, label, color_hex, sort_order
            FROM tracker_options
            WHERE tracker_id = ?
            ORDER BY sort_order ASC, id ASC
            """,
            (t["id"],),
        ).fetchall()
        entry_rows = conn.execute(
            """
            SELECT entry_date, option_id
            FROM tracker_entries
            WHERE tracker_id = ?
            """,
            (t["id"],),
        ).fetchall()
        result.append(
            {
                "id": t["id"],
                "name": t["name"],
                "chart_type": t["chart_type"],
                "options": [dict(o) for o in opt_rows],
                "entries": {e["entry_date"]: e["option_id"] for e in entry_rows},
            }
        )
    conn.close()
    return jsonify({"trackers": result})


@app.post("/api/trackers")
@login_required
def create_tracker():
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    chart_type = data.get("chart_type") or "pie"
    options = data.get("options") or []

    if not name or not options:
        return jsonify({"error": "Name and at least one option are required."}), 400

    conn = get_connection()
    order_row = conn.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 AS next_order FROM trackers WHERE user_id = ?",
        (session["user_id"],),
    ).fetchone()
    cur = conn.execute(
        "INSERT INTO trackers (user_id, name, chart_type, sort_order) VALUES (?, ?, ?, ?)",
        (session["user_id"], name, chart_type, order_row["next_order"]),
    )
    tracker_id = cur.lastrowid
    for idx, opt in enumerate(options):
        label = (opt.get("label") or "").strip()
        color_hex = opt.get("color_hex") or "#4B7BEC"
        if label:
            conn.execute(
                """
                INSERT INTO tracker_options (tracker_id, label, color_hex, sort_order)
                VALUES (?, ?, ?, ?)
                """,
                (tracker_id, label, color_hex, idx),
            )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "id": tracker_id}), 201


@app.patch("/api/trackers/<int:tracker_id>")
@login_required
def update_tracker(tracker_id):
    data = request.get_json(force=True)
    conn = get_connection()
    tracker = conn.execute(
        "SELECT id, name, chart_type FROM trackers WHERE id = ? AND user_id = ?",
        (tracker_id, session["user_id"]),
    ).fetchone()
    if not tracker:
        conn.close()
        return jsonify({"error": "Tracker not found."}), 404

    name = (data.get("name") or tracker["name"]).strip()
    chart_type = data.get("chart_type") or tracker["chart_type"]
    if chart_type not in {"pie", "bar", "area", "radar", "line"}:
        conn.close()
        return jsonify({"error": "Invalid chart type."}), 400

    conn.execute(
        "UPDATE trackers SET name = ?, chart_type = ? WHERE id = ? AND user_id = ?",
        (name, chart_type, tracker_id, session["user_id"]),
    )

    if "options" in data and isinstance(data["options"], list):
        conn.execute("DELETE FROM tracker_options WHERE tracker_id = ?", (tracker_id,))
        for idx, opt in enumerate(data["options"]):
            label = (opt.get("label") or "").strip()
            color_hex = opt.get("color_hex") or "#4B7BEC"
            if label:
                conn.execute(
                    """
                    INSERT INTO tracker_options (tracker_id, label, color_hex, sort_order)
                    VALUES (?, ?, ?, ?)
                    """,
                    (tracker_id, label, color_hex, idx),
                )

    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.post("/api/trackers/<int:tracker_id>/entries")
@login_required
def upsert_entry(tracker_id):
    data = request.get_json(force=True)
    entry_date = data.get("entry_date")
    option_id = data.get("option_id")

    conn = get_connection()
    owned = conn.execute(
        "SELECT id FROM trackers WHERE id = ? AND user_id = ?",
        (tracker_id, session["user_id"]),
    ).fetchone()
    if not owned:
        conn.close()
        return jsonify({"error": "Tracker not found."}), 404

    if option_id is None:
        conn.execute(
            "DELETE FROM tracker_entries WHERE tracker_id = ? AND entry_date = ?",
            (tracker_id, entry_date),
        )
    else:
        conn.execute(
            """
            INSERT INTO tracker_entries (tracker_id, entry_date, option_id)
            VALUES (?, ?, ?)
            ON CONFLICT(tracker_id, entry_date)
            DO UPDATE SET option_id = excluded.option_id
            """,
            (tracker_id, entry_date, option_id),
        )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# --- Note Pages ---
@app.get("/api/notes")
@login_required
def get_notes():
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT id, title, content, sort_order, updated_at
        FROM note_pages
        WHERE user_id = ?
        ORDER BY sort_order ASC, id ASC
        """,
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return jsonify({"notes": [dict(r) for r in rows]})


@app.post("/api/notes")
@login_required
def create_note():
    data = request.get_json(force=True)
    title = (data.get("title") or "Note Page").strip()
    content = data.get("content") or ""

    conn = get_connection()
    order_row = conn.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 AS next_order FROM note_pages WHERE user_id = ?",
        (session["user_id"],),
    ).fetchone()
    cur = conn.execute(
        "INSERT INTO note_pages (user_id, title, content, sort_order) VALUES (?, ?, ?, ?)",
        (session["user_id"], title, content, order_row["next_order"]),
    )
    note_id = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "id": note_id}), 201


@app.patch("/api/notes/<int:note_id>")
@login_required
def update_note(note_id):
    data = request.get_json(force=True)
    conn = get_connection()
    note = conn.execute(
        "SELECT id, title, content FROM note_pages WHERE id = ? AND user_id = ?",
        (note_id, session["user_id"]),
    ).fetchone()
    if not note:
        conn.close()
        return jsonify({"error": "Note not found."}), 404

    title = (data.get("title") if "title" in data else note["title"]).strip() or "Note Page"
    content = data.get("content") if "content" in data else note["content"]
    conn.execute(
        """
        UPDATE note_pages
        SET title = ?, content = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND user_id = ?
        """,
        (title, content, note_id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.delete("/api/notes/<int:note_id>")
@login_required
def delete_note(note_id):
    conn = get_connection()
    conn.execute(
        "DELETE FROM note_pages WHERE id = ? AND user_id = ?",
        (note_id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

def send_feedback_email(sender_name, sender_email, message):
    if not SMTP_PASSWORD:
        return  # Skip silently if not configured yet

    msg = EmailMessage()
    msg["Subject"] = f"New Journal Feedback from {sender_name}"
    msg["From"] = ADMIN_EMAIL
    msg["To"] = ADMIN_EMAIL
    msg.set_content(
        f"From: {sender_name} ({sender_email})\n\n"
        f"Message:\n{message}"
    )

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(ADMIN_EMAIL, SMTP_PASSWORD)
            smtp.send_message(msg)
    except Exception as e:
        print(f"Email error: {e}")

# --- Feedback & Notifications ---
@app.post("/api/feedback")
@login_required
def submit_feedback():
    data = request.get_json() or {}
    message = (data.get("message") or "").strip()

    if not message:
        return jsonify({"error": "Feedback message cannot be empty."}), 400

    conn = get_connection()
    conn.execute(
        "INSERT INTO feedback (user_id, message) VALUES (?, ?)",
        (session["user_id"], message),
    )
    conn.commit()

    user = conn.execute(
        "SELECT display_name, email FROM users WHERE id = ?",
        (session["user_id"],),
    ).fetchone()
    conn.close()

    if user:
        send_feedback_email(
            user["display_name"],
            user["email"],
            message,
        )

    return jsonify({"status": "ok"}), 201


@app.get("/api/notifications")
@login_required
def get_notifications():
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT n.id, n.title, n.message, n.created_at,
               CASE WHEN nr.user_id IS NULL THEN 0 ELSE 1 END AS is_read
        FROM notifications n
        LEFT JOIN notification_reads nr
          ON nr.notification_id = n.id AND nr.user_id = ?
        ORDER BY n.id DESC
        """,
        (session["user_id"],),
    ).fetchall()
    conn.close()
    items = [dict(r) for r in rows]
    unread_count = sum(1 for r in items if not r["is_read"])
    return jsonify({"notifications": items, "unread_count": unread_count})


@app.post("/api/notifications/read")
@login_required
def mark_notifications_read():
    conn = get_connection()
    conn.execute(
        """
        INSERT OR IGNORE INTO notification_reads (user_id, notification_id)
        SELECT ?, id FROM notifications
        """,
        (session["user_id"],),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.post("/api/admin/broadcast")
@login_required
def broadcast_notification():
    conn = get_connection()
    user = conn.execute(
        "SELECT is_admin FROM users WHERE id = ?", (session["user_id"],)
    ).fetchone()
    if not user or not user["is_admin"]:
        conn.close()
        return jsonify({"error": "Admin access required."}), 403

    data = request.get_json(force=True)
    title = (data.get("title") or "").strip()
    message = (data.get("message") or "").strip()
    if not title or not message:
        conn.close()
        return jsonify({"error": "Title and message required."}), 400

    conn.execute(
        "INSERT INTO notifications (title, message) VALUES (?, ?)", (title, message)
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True}), 201


init_db()

if __name__ == "__main__":
    app.run(debug=True)