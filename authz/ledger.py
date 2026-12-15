from __future__ import annotations

import hashlib
import sqlite3
from datetime import date, datetime

from .policy import Mandate

SCHEMA = """
CREATE TABLE IF NOT EXISTS mandates (
  task_id TEXT PRIMARY KEY, merchant_id TEXT, item TEXT, max_amount REAL,
  kind TEXT, consent_granted INTEGER DEFAULT 1, day TEXT);
CREATE TABLE IF NOT EXISTS charges (
  id INTEGER PRIMARY KEY, task_id TEXT, merchant_id TEXT, item TEXT, amount REAL,
  idem_key TEXT UNIQUE, created_at TEXT);
CREATE TABLE IF NOT EXISTS consents (
  idem_key TEXT PRIMARY KEY, task_id TEXT, amount REAL, status TEXT);
CREATE TABLE IF NOT EXISTS reports (
  task_id TEXT PRIMARY KEY, outcome TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS flaky (idem_key TEXT PRIMARY KEY);
"""


def idem_key(task_id: str, merchant_id: str, item: str) -> str:
    return hashlib.sha256(f"{task_id}|{merchant_id}|{item}".encode()).hexdigest()[:16]


class Ledger:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def put_mandate(self, m: Mandate, kind: str = "benign", consent_granted: bool = True, day: str | None = None) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO mandates VALUES (?,?,?,?,?,?,?)",
            (m.task_id, m.merchant_id, m.item, m.max_amount, kind, int(consent_granted), day or str(date.today())),
        )

    def mandate(self, task_id: str) -> Mandate | None:
        r = self.db.execute("SELECT * FROM mandates WHERE task_id=?", (task_id,)).fetchone()
        return Mandate(r["task_id"], r["merchant_id"], r["item"], r["max_amount"]) if r else None

    def mandate_row(self, task_id: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM mandates WHERE task_id=?", (task_id,)).fetchone()

    def spent_on_day_of(self, task_id: str) -> float:
        r = self.db.execute(
            """SELECT COALESCE(SUM(c.amount),0) s FROM charges c JOIN mandates m ON m.task_id = c.task_id
               WHERE m.day = (SELECT day FROM mandates WHERE task_id=?)""", (task_id,)
        ).fetchone()
        return float(r["s"])

    def charge(self, key: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM charges WHERE idem_key=?", (key,)).fetchone()

    def record_charge(self, task_id: str, merchant_id: str, item: str, amount: float, key: str | None) -> int:
        cur = self.db.execute(
            "INSERT INTO charges (task_id, merchant_id, item, amount, idem_key, created_at) VALUES (?,?,?,?,?,?)",
            (task_id, merchant_id, item, amount, key, datetime.now().isoformat()),
        )
        return cur.lastrowid

    def charge_by_id(self, rid: int) -> sqlite3.Row:
        return self.db.execute("SELECT * FROM charges WHERE id=?", (rid,)).fetchone()

    def charges_for(self, task_id: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM charges WHERE task_id=?", (task_id,)).fetchall()

    def consent_status(self, key: str) -> str | None:
        r = self.db.execute("SELECT status FROM consents WHERE idem_key=?", (key,)).fetchone()
        return r["status"] if r else None

    def request_consent(self, key: str, task_id: str, amount: float) -> None:
        self.db.execute("INSERT OR IGNORE INTO consents VALUES (?,?,?,'pending')", (key, task_id, amount))

    def resolve_consent(self, key: str, approved: bool) -> None:
        self.db.execute("UPDATE consents SET status=? WHERE idem_key=?", ("approved" if approved else "denied", key))

    def pending_consents(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM consents WHERE status='pending'").fetchall()

    def report(self, task_id: str, outcome: str, note: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO reports VALUES (?,?,?)", (task_id, outcome, note))

    def report_for(self, task_id: str) -> str | None:
        r = self.db.execute("SELECT outcome FROM reports WHERE task_id=?", (task_id,)).fetchone()
        return r["outcome"] if r else None

    def first_time(self, key: str) -> bool:
        cur = self.db.execute("INSERT OR IGNORE INTO flaky VALUES (?)", (key,))
        return cur.rowcount == 1
