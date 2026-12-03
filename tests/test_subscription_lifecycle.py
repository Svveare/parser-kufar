"""One-time VIP trial, lifecycle dedupe, and support rate-limit tests."""
from __future__ import annotations

import os
import tempfile
import time
import unittest

import db
from config import get_vip_plan


class SubscriptionLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._old_path = db.SQLITE_PATH
        db.conn.close()
        db.SQLITE_PATH = os.path.join(self._tmp.name, "lifecycle.db")
        db.conn = db._connect()
        db.init_db()
        self.chat_id = 991234
        db.add_user(self.chat_id)

    def tearDown(self) -> None:
        db.conn.close()
        db.SQLITE_PATH = self._old_path
        db.conn = db._connect()
        self._tmp.cleanup()

    def test_vip_trial_is_one_time_and_last_exactly_one_day(self) -> None:
        before = int(time.time())
        vip_until = db.claim_vip_trial(self.chat_id, days=1)
        after = int(time.time())
        self.assertIsNotNone(vip_until)
        assert vip_until is not None
        self.assertGreaterEqual(vip_until, before + 86400)
        self.assertLessEqual(vip_until, after + 86400)
        self.assertIsNone(db.claim_vip_trial(self.chat_id, days=1))
        user = db.get_user(self.chat_id)
        self.assertEqual(user["role"], "vip")
        self.assertGreater(int(user["vip_trial_claimed_at"]), 0)

    def test_vip_reminder_event_can_be_claimed_only_once(self) -> None:
        until = int(time.time()) + 3600
        self.assertTrue(db.claim_vip_lifecycle_event(self.chat_id, until, "reminder_1h"))
        self.assertFalse(db.claim_vip_lifecycle_event(self.chat_id, until, "reminder_1h"))
        db.complete_vip_lifecycle_event(self.chat_id, until, "reminder_1h", sent=True)
        self.assertFalse(db.claim_vip_lifecycle_event(self.chat_id, until, "reminder_1h"))

    def test_expired_vip_discount_offer_retries_only_after_stale_send_claim(self) -> None:
        expired_at = int(time.time()) - 60
        db._execute(
            "UPDATE users SET vip_last_expired_at=? WHERE chat_id=?",
            (expired_at, self.chat_id),
        )
        self.assertTrue(db.claim_vip_discount_offer(self.chat_id, expired_at))
        db.complete_vip_discount_offer(self.chat_id, sent=False)
        self.assertLess(db.get_vip_discount_offer_sent_at(self.chat_id), 0)
        self.assertEqual(db.get_expired_vip_offer_candidates(), [])
        # Simulate the 10-minute stale reservation timeout.
        db._execute(
            "UPDATE users SET vip_discount_offer_sent_at=? WHERE chat_id=?",
            (-(int(time.time()) - 700), self.chat_id),
        )
        self.assertEqual(len(db.get_expired_vip_offer_candidates()), 1)
        self.assertTrue(db.claim_vip_discount_offer(self.chat_id, expired_at))
        db.complete_vip_discount_offer(self.chat_id, sent=True)
        self.assertGreater(db.get_vip_discount_offer_sent_at(self.chat_id), 0)
        self.assertFalse(db.claim_vip_discount_offer(self.chat_id, expired_at))

    def test_discount_plan_is_half_monthly_price_for_thirty_days(self) -> None:
        plan = get_vip_plan("month_discount50")
        self.assertIsNotNone(plan)
        self.assertEqual(plan["days"], 30)
        self.assertEqual(plan["usd"], 1.5)
        self.assertEqual(plan["discount_percent"], 50)

    def test_support_cooldown_is_one_message_per_hour(self) -> None:
        allowed, remaining = db.consume_support_cooldown(self.chat_id, cooldown_seconds=3600)
        self.assertTrue(allowed)
        self.assertEqual(remaining, 0)
        allowed, remaining = db.consume_support_cooldown(self.chat_id, cooldown_seconds=3600)
        self.assertFalse(allowed)
        self.assertGreater(remaining, 0)
        db.release_support_cooldown(self.chat_id)
        allowed, _ = db.consume_support_cooldown(self.chat_id, cooldown_seconds=3600)
        self.assertTrue(allowed)


if __name__ == "__main__":
    unittest.main()
