"""SQLite connection and schema. Money is stored as whole paisa."""
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS categories(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  name TEXT NOT NULL, type TEXT NOT NULL CHECK(type IN ('income','expense')),
  UNIQUE(user_id, name, type), UNIQUE(id, user_id));
CREATE TABLE IF NOT EXISTS transactions(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  category_id INTEGER NOT NULL, type TEXT NOT NULL CHECK(type IN ('income','expense')),
  amount_paisa INTEGER NOT NULL CHECK(amount_paisa > 0),
  date TEXT NOT NULL, description TEXT DEFAULT '',
  FOREIGN KEY(category_id, user_id) REFERENCES categories(id, user_id));
CREATE TABLE IF NOT EXISTS budgets(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  category_id INTEGER, period TEXT NOT NULL CHECK(period IN ('weekly','monthly')),
  start_date TEXT NOT NULL, limit_paisa INTEGER NOT NULL CHECK(limit_paisa > 0),
  FOREIGN KEY(category_id, user_id) REFERENCES categories(id, user_id));
"""


@contextmanager
def connect(path):
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:  # commit on success, roll back on error
            yield conn
    finally:
        conn.close()


def init_db(path):
    with connect(path) as conn:
        conn.executescript(SCHEMA)
SCHEMA += """
CREATE TABLE IF NOT EXISTS recurring(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  category_id INTEGER NOT NULL, amount_paisa INTEGER NOT NULL CHECK(amount_paisa > 0),
  frequency TEXT NOT NULL CHECK(frequency IN ('weekly','monthly')), next_due TEXT NOT NULL,
  FOREIGN KEY(category_id, user_id) REFERENCES categories(id, user_id));
CREATE TABLE IF NOT EXISTS savings_targets(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  month TEXT NOT NULL, target_paisa INTEGER NOT NULL CHECK(target_paisa > 0),
  UNIQUE(user_id, month));
"""