"""All SQL for user-owned data. Every query filters by user_id."""
from src.db.database import connect

TABLES = {"categories", "transactions", "budgets"}


class FinanceRepository:
    def __init__(self, db_path):
        self.db_path = db_path

    def query(self, sql, params=()):
        with connect(self.db_path) as conn:
            cur = conn.execute(sql, params)
            names = [c[0] for c in cur.description]
            return [dict(zip(names, row)) for row in cur]

    # table and column names come only from our code, never from user input
    def insert(self, table, user_id, data):
        assert table in TABLES
        data = {**data, "user_id": user_id}
        marks = ",".join("?" * len(data))
        with connect(self.db_path) as conn:
            return conn.execute(f"INSERT INTO {table}({','.join(data)}) VALUES ({marks})",
                                tuple(data.values())).lastrowid

    def update(self, table, user_id, row_id, data):
        assert table in TABLES
        sets = ",".join(f"{k}=?" for k in data)
        with connect(self.db_path) as conn:
            return conn.execute(f"UPDATE {table} SET {sets} WHERE id=? AND user_id=?",
                                (*data.values(), row_id, user_id)).rowcount

    def delete(self, table, user_id, row_id):
        assert table in TABLES
        with connect(self.db_path) as conn:
            return conn.execute(f"DELETE FROM {table} WHERE id=? AND user_id=?",
                                (row_id, user_id)).rowcount
TABLES |= {"recurring", "savings_targets"}