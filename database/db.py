import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from werkzeug.security import generate_password_hash

DB_PATH = Path(__file__).resolve().parent.parent / "expense_tracker.db"


def get_db():
    """Return a new SQLite connection. The caller is responsible for closing it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # SQLite leaves foreign keys off by default, and the setting is per connection.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create the tables if they don't exist. Safe to call repeatedly."""
    with closing(get_db()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id),
                amount      REAL NOT NULL,
                category    TEXT NOT NULL,
                date        TEXT NOT NULL,
                description TEXT,
                created_at  TEXT DEFAULT (datetime('now'))
            )
            """
        )


def create_user(name, email, password):
    """Insert a user with a hashed password and return the new id.

    Raises sqlite3.IntegrityError if the email is already registered.
    """
    with closing(get_db()) as conn, conn:
        return conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        ).lastrowid


def get_user_by_email(email):
    """Return the user's row, including password_hash, or None."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()


def get_user_by_id(user_id):
    """Return the user's id, name and email, or None."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT id, name, email FROM users WHERE id = ?", (user_id,)
        ).fetchone()


def get_expenses(user_id, start=None, end=None):
    """Return the user's expenses as dicts, newest first.

    start and end are optional datetime.date limits, both inclusive.
    """
    query = (
        "SELECT date, description, category, amount FROM expenses WHERE user_id = ?"
    )
    params = [user_id]
    # Dates are stored as YYYY-MM-DD text, so they compare correctly as strings.
    if start is not None:
        query += " AND date >= ?"
        params.append(start.isoformat())
    if end is not None:
        query += " AND date <= ?"
        params.append(end.isoformat())
    query += " ORDER BY date DESC, id DESC"

    with closing(get_db()) as conn:
        rows = conn.execute(query, params).fetchall()
    return [{**dict(row), "date": date.fromisoformat(row["date"])} for row in rows]


def seed_db():
    """Insert a demo user and sample expenses, unless any user already exists."""
    # (day of current month, amount, category, description)
    samples = [
        (2, 450.00, "Food", "Groceries"),
        (5, 120.00, "Transport", "Auto rickshaw"),
        (8, 1850.00, "Bills", "Electricity bill"),
        (11, 600.00, "Health", "Pharmacy"),
        (15, 499.00, "Entertainment", "Movie tickets"),
        (19, 2299.00, "Shopping", "New shoes"),
        (23, 250.00, "Other", "Birthday card and gift wrap"),
        (27, 780.50, "Food", "Dinner with friends"),
    ]

    # "conn" as a context manager commits on success and rolls back on error,
    # so the user and their expenses are saved together or not at all.
    with closing(get_db()) as conn, conn:
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return

        user_id = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
        ).lastrowid

        today = date.today()
        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (user_id, amount, category, today.replace(day=day).isoformat(), description)
                for day, amount, category, description in samples
            ],
        )
