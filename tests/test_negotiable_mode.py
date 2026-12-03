"""VIP-режим договорной цены и защита метки «ниже рынка»."""
import unittest
from unittest.mock import patch

from db import update_vip_feed_mode
from user_matching import _is_negotiable_ad, match_ads_for_user


def _user(mode: str = "negotiable") -> dict:
    return {
        "chat_id": 123,
        "role": "vip",
        "vip_feed_mode": mode,
        "keywords": ["iphone 15"],
        "memory_volumes": ["128"],
        "product_category": "phones",
        "primary_source": "kufar",
        "city_ar": None,
        "city_label": "Минск",
        "condition_filter": "any",
    }


def _ad(price) -> dict:
    return {
        "title": "Apple iPhone 15 128 GB",
        "price": price,
        "summary": "Смартфон · Память 128 GB",
        "phone_model": "iPhone 15",
        "phone_memory": "128 GB",
        "memory_gb": 128,
        "location": "Минск",
        "link": f"https://example.com/{price}",
        "source": "kufar",
    }


class NegotiableDetectionTests(unittest.TestCase):
    def test_none_zero_and_non_numeric_are_negotiable(self):
        self.assertTrue(_is_negotiable_ad({"price": None}))
        self.assertTrue(_is_negotiable_ad({"price": 0}))
        self.assertTrue(_is_negotiable_ad({"price": "договорная"}))

    def test_positive_price_is_not_negotiable(self):
        self.assertFalse(_is_negotiable_ad({"price": 1200}))
        self.assertFalse(_is_negotiable_ad({"price": "1200"}))

    def test_vip_negotiable_mode_returns_only_ads_without_price(self):
        ads = [_ad(None), _ad(0), _ad(1200)]
        matched = match_ads_for_user(_user("negotiable"), ads, {})
        self.assertEqual(len(matched), 2)
        self.assertTrue(all(_is_negotiable_ad(ad) for ad in matched))

    def test_regular_user_cannot_activate_vip_negotiable_feed(self):
        user = _user("negotiable")
        user["role"] = "regular"
        user["max_price"] = 2000
        matched = match_ads_for_user(user, [_ad(None), _ad(1200)], {})
        self.assertEqual([ad["price"] for ad in matched], [1200])

    def test_below_market_stream_rejects_negotiable_ads(self):
        with patch("user_matching._market_avg", return_value=2000):
            matched = match_ads_for_user(
                _user("below_market"),
                [_ad(None), _ad(0), _ad(1000)],
                {},
            )
        self.assertEqual([ad["price"] for ad in matched], [1000])

    def test_database_accepts_negotiable_mode(self):
        with patch("db._execute") as execute:
            update_vip_feed_mode(123, "negotiable")
        execute.assert_called_once()
        self.assertIn("negotiable", execute.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
