from src.db.database import connect


class UserRepository:
    def __init__(self, db_path):
        self.db_path = db_path

    def add(self, username, password_hash):
        with connect(self.db_path) as conn:
            return conn.execute(
                "INSERT INTO users(username, password_hash) VALUES (?, ?)",
                (username, password_hash)).lastrowid

    def find_by_username(self, username):
        with connect(self.db_path) as conn:
            return conn.execute(
                "SELECT id, password_hash FROM users WHERE username = ?",
                (username,)).fetchone()
