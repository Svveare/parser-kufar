"""Избранное, снимки объявлений и отслеживание изменения цены."""
from __future__ import annotations

import os
import tempfile
import unittest

import db


class FavoriteTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._old_path = db.SQLITE_PATH
        db.conn.close()
        db.SQLITE_PATH = os.path.join(self._tmp.name, "favorites.db")
        db.conn = db._connect()
        db.init_db()
        self.chat_id = 781230
        db.add_user(self.chat_id)
        self.ad = {
            "source": "kufar",
            "link": "https://www.kufar.by/item/123",
            "title": "Apple iPhone 15 Pro 128 GB",
            "price": 1200,
            "currency": "BYN",
            "photo_urls": [],
        }

    def tearDown(self) -> None:
        db.conn.close()
        db.SQLITE_PATH = self._old_path
        db.conn = db._connect()
        self._tmp.cleanup()

    def test_add_and_remove_favorite(self) -> None:
        snapshot_id = db.save_ad_snapshot(self.chat_id, self.ad)
        snapshot = db.get_ad_snapshot(self.chat_id, snapshot_id)
        self.assertIsNotNone(snapshot)
        self.assertTrue(db.add_favorite(self.chat_id, snapshot))
        self.assertFalse(db.add_favorite(self.chat_id, snapshot))
        self.assertEqual(db.count_favorites(self.chat_id), 1)
        self.assertTrue(db.remove_favorite(self.chat_id, snapshot_id))
        self.assertEqual(db.count_favorites(self.chat_id), 0)

    def test_price_alert_only_when_price_changes(self) -> None:
        db.add_favorite(self.chat_id, self.ad)
        unchanged = db.update_favorite_price(self.chat_id, "kufar", self.ad)
        self.assertIsNone(unchanged)
        cheaper = dict(self.ad, price=1100)
        event = db.update_favorite_price(self.chat_id, "kufar", cheaper)
        self.assertIsNotNone(event)
        self.assertEqual(event["old_price"], 1200)
        self.assertEqual(event["new_price"], 1100)
        self.assertIsNone(db.update_favorite_price(self.chat_id, "kufar", cheaper))
        expensive = dict(self.ad, price=1250)
        event_up = db.update_favorite_price(self.chat_id, "kufar", expensive)
        self.assertIsNotNone(event_up)
        self.assertEqual(event_up["new_price"], 1250)

    def test_market_analytics_updates_listing_price(self) -> None:
        link = "https://example.test/changed"
        db.save_market_prices([(link, "iphone 15 pro", 1000, "kufar")])
        db.save_market_prices([(link, "iphone 15 pro", 1200, "kufar")])
        stats = db.market_price_stats("iphone 15 pro", source="kufar")
        self.assertEqual(stats["count"], 1)
        self.assertEqual(stats["median"], 1200)

    def test_market_analytics_has_median(self) -> None:
        db.save_market_prices([
            ("https://example.test/1", "iphone 15 pro", 1000, "kufar"),
            ("https://example.test/2", "iphone 15 pro", 1100, "kufar"),
            ("https://example.test/3", "iphone 15 pro", 1300, "kufar"),
        ])
        stats = db.market_price_stats("iphone 15 pro", source="kufar")
        self.assertEqual(stats["count"], 3)
        self.assertEqual(stats["min"], 1000)
        self.assertEqual(stats["median"], 1100)
        self.assertEqual(stats["max"], 1300)


if __name__ == "__main__":
    unittest.main()
