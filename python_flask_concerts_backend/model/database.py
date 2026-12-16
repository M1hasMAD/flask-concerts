import os
import sqlite3


DATABASE_PATH = os.path.join(os.path.dirname(__file__), "concerts.db")


def connect_database(database_path=None):
    connection = sqlite3.connect(database_path or DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    _initialize_schema(connection)
    connection.commit()
    return connection


def initialize_database(database_path=None):
    connection = connect_database(database_path)
    connection.close()


def _initialize_schema(connection):
    connection.execute("""
        CREATE TABLE IF NOT EXISTS concerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            artist TEXT NOT NULL,
            genre TEXT NOT NULL,
            venue TEXT NOT NULL,
            event_date TEXT NOT NULL,
            description TEXT NOT NULL,
            price REAL NOT NULL CHECK (price >= 0)
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            concert_id INTEGER NOT NULL REFERENCES concerts(id) ON DELETE CASCADE,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT NOT NULL COLLATE NOCASE,
            phone TEXT NOT NULL,
            ticket_type TEXT NOT NULL CHECK (ticket_type IN ('General', 'VIP')),
            quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 10),
            special_requests TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            payment_status TEXT NOT NULL DEFAULT 'manual',
            stripe_session_id TEXT
        )
    """)
    reservation_columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(reservations)")
    }
    if "payment_status" not in reservation_columns:
        connection.execute(
            "ALTER TABLE reservations ADD COLUMN payment_status TEXT NOT NULL DEFAULT 'manual'"
        )
    if "stripe_session_id" not in reservation_columns:
        connection.execute("ALTER TABLE reservations ADD COLUMN stripe_session_id TEXT")
    connection.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_reservations_stripe_session_id
        ON reservations(stripe_session_id)
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS concert_likes (
            concert_id INTEGER NOT NULL REFERENCES concerts(id) ON DELETE CASCADE,
            client_id TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (concert_id, client_id)
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS concert_comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            concert_id INTEGER NOT NULL REFERENCES concerts(id) ON DELETE CASCADE,
            display_name TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
