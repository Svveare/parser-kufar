"""Проверка, что новые поля не уничтожают старые аккаунты и платежи."""
from __future__ import annotations

import os
import sqlite3
import tempfile
import time
import unittest

import db


class LegacyMigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = db.SQLITE_PATH
        db.conn.close()
        db.SQLITE_PATH = os.path.join(self.temp.name, "legacy.db")
        legacy = sqlite3.connect(db.SQLITE_PATH)
        legacy.executescript(
            """
            CREATE TABLE users (
                chat_id INTEGER PRIMARY KEY,
                active INTEGER NOT NULL DEFAULT 1,
                role TEXT NOT NULL DEFAULT 'regular',
                vip_until INTEGER NOT NULL DEFAULT 0,
                max_price INTEGER NOT NULL DEFAULT 0,
                keywords TEXT NOT NULL DEFAULT '',
                sent_count INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE vip_payments (
                order_id TEXT PRIMARY KEY,
                chat_id INTEGER NOT NULL,
                plan TEXT NOT NULL,
                days INTEGER NOT NULL,
                amount_usd REAL NOT NULL,
                amount_rub TEXT NOT NULL,
                payment_id TEXT,
                pay_url TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at INTEGER NOT NULL,
                paid_at INTEGER
            );
            """
        )
        legacy.execute(
            "INSERT INTO users VALUES(?,?,?,?,?,?,?,?)",
            (998877, 1, "vip", int(time.time()) + 86400 * 10, 85000, "iphone 15,iphone 14", 27, int(time.time())),
        )
        legacy.execute(
            "INSERT INTO vip_payments VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            ("order-legacy", 998877, "month", 30, 3.0, "271.50", "payment-legacy", "https://pay.example/1", "paid", int(time.time()), int(time.time())),
        )
        legacy.commit()
        legacy.close()
        db.conn = db._connect()

    def tearDown(self) -> None:
        db.conn.close()
        db.SQLITE_PATH = self.old_path
        db.conn = db._connect()
        self.temp.cleanup()

    def test_existing_vip_and_paid_payment_survive_migration(self) -> None:
        db.init_db()
        user = db.get_user(998877)
        self.assertIsNotNone(user)
        self.assertEqual(user["role"], "vip")
        self.assertTrue(user["active"])
        self.assertEqual(user["max_price"], 85000)
        self.assertEqual(user["keywords"], ["iphone 15", "iphone 14"])
        self.assertEqual(user["sent_count"], 27)
        row = db._execute(
            "SELECT status, payment_id, amount_rub FROM vip_payments WHERE order_id=?",
            ("order-legacy",),
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(tuple(row), ("paid", "payment-legacy", "271.50"))
        self.assertEqual(user["condition_filter"], "any")


if __name__ == "__main__":
    unittest.main()
