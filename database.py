import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "journal_2027.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        display_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        theme TEXT NOT NULL DEFAULT 'cozy',
        is_admin INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS trackers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        year INTEGER NOT NULL DEFAULT 2027,
        chart_type TEXT NOT NULL DEFAULT 'pie',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS tracker_options (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tracker_id INTEGER NOT NULL,
        label TEXT NOT NULL,
        color_hex TEXT NOT NULL,
        sort_order INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (tracker_id) REFERENCES trackers(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS tracker_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tracker_id INTEGER NOT NULL,
        option_id INTEGER NOT NULL,
        entry_date TEXT NOT NULL,
        note TEXT DEFAULT '',
        UNIQUE(tracker_id, entry_date),
        FOREIGN KEY (tracker_id) REFERENCES trackers(id) ON DELETE CASCADE,
        FOREIGN KEY (option_id) REFERENCES tracker_options(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS goal_boxes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        year INTEGER NOT NULL DEFAULT 2027,
        slot_index INTEGER NOT NULL,
        title TEXT NOT NULL DEFAULT '',
        completed INTEGER NOT NULL DEFAULT 0,
        UNIQUE(user_id, year, slot_index),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        category TEXT NOT NULL DEFAULT 'idea',
        message TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS user_notifications_read (
        user_id INTEGER NOT NULL,
        notification_id INTEGER NOT NULL,
        read_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (user_id, notification_id),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (notification_id) REFERENCES notifications(id) ON DELETE CASCADE
    );
    """)

    # Starter global notification so the bell has something to show
    existing = cur.execute("SELECT COUNT(*) AS c FROM notifications").fetchone()["c"]
    if existing == 0:
        cur.execute(
            "INSERT INTO notifications (title, message) VALUES (?, ?)",
            ("Welcome to 2027 Journal", "Create custom pixel trackers, pick your own colors, and track 27 goals.")
        )

    conn.commit()
    conn.close()


def seed_user_defaults(user_id: int):
    conn = get_connection()
    cur = conn.cursor()

    # Create 27 empty goal boxes for 2027
    for idx in range(27):
        cur.execute(
            "INSERT OR IGNORE INTO goal_boxes (user_id, year, slot_index, title, completed) VALUES (?, 2027, ?, ?, 0)",
            (user_id, idx, f"Goal #{idx + 1}")
        )

    # Create one starter pixel tracker
    existing_tracker = cur.execute(
        "SELECT id FROM trackers WHERE user_id = ? LIMIT 1", (user_id,)
    ).fetchone()
    if not existing_tracker:
        cur.execute(
            "INSERT INTO trackers (user_id, name, year, chart_type) VALUES (?, 'Mood & Energy', 2027, 'pie')",
            (user_id,)
        )
        tracker_id = cur.lastrowid
        defaults = [
            ("Energized", "#4B7BEC", 0),
            ("Creative", "#A57DF5", 1),
            ("Warm / Good", "#F5B777", 2),
            ("Low Battery", "#FFE169", 3),
        ]
        for label, color_hex, order in defaults:
            cur.execute(
                "INSERT INTO tracker_options (tracker_id, label, color_hex, sort_order) VALUES (?, ?, ?, ?)",
                (tracker_id, label, color_hex, order)
            )

    conn.commit()
    conn.close()