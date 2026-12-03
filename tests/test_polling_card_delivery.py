"""Inline favorite controls stay attached to the listing's first photo/card."""
import unittest
from unittest.mock import AsyncMock, patch

from poller import _process_user, _send_ad


class ListingDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_vip_photo_card_has_favorite_button_in_same_message(self):
        bot = AsyncMock()
        ad = {
            "title": "Apple iPhone 15 128 GB",
            "price": 800,
            "summary": "Смартфон · Память 128 GB",
            "location": "Минск",
            "description": "Отличное состояние",
            "link": "https://www.kufar.by/item/1",
            "photo_urls": ["https://img.example/1.jpg", "https://img.example/2.jpg", "https://img.example/3.jpg"],
            "source": "kufar",
        }
        with patch("poller.save_ad_snapshot", return_value="snapshot-1"):
            with patch("poller.is_favorite", return_value=False):
                ok, deactivated = await _send_ad(
                    bot, 123, ad, include_photos=True, compact=False, country="by"
                )

        self.assertTrue(ok)
        self.assertFalse(deactivated)
        bot.send_photo.assert_awaited_once()
        first_photo_call = bot.send_photo.await_args.kwargs
        self.assertEqual(first_photo_call["photo"], ad["photo_urls"][0])
        self.assertIsNotNone(first_photo_call["reply_markup"])
        self.assertIn("iPhone 15", first_photo_call["caption"])
        bot.send_media_group.assert_awaited_once()
        self.assertEqual(len(bot.send_media_group.await_args.kwargs["media"]), 2)
        bot.send_message.assert_not_awaited()


class MarketBadgeDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_regular_user_card_gets_market_average_and_below_market_flag(self):
        bot = AsyncMock()
        user = {
            "chat_id": 321,
            "active": True,
            "role": "regular",
            "country": "by",
            "primary_source": "kufar",
            "keywords": ["iphone 15"],
            "memory_volumes": ["128"],
            "product_category": "phones",
            "max_price": 1200,
            "condition_filter": "any",
        }
        ad = {
            "title": "Apple iPhone 15 128 GB",
            "price": 800,
            "summary": "Смартфон · Память 128 GB",
            "phone_model": "iPhone 15",
            "phone_memory": "128 GB",
            "memory_gb": 128,
            "location": "Минск",
            "link": "https://www.kufar.by/item/15",
            "source": "kufar",
        }
        with patch("poller.favorite_links", return_value=set()):
            with patch("poller.has_seen_any", return_value=False):
                with patch("poller.seen_links_for", return_value=set()):
                    with patch("poller.avg_market_price", return_value=1000):
                        with patch("poller._send_ad", new_callable=AsyncMock) as send:
                            with patch("poller.mark_seen"):
                                with patch("poller.increment_sent"):
                                    send.return_value = (True, False)
                                    await _process_user(
                                        bot,
                                        user,
                                        [ad],
                                        {},
                                        matched=[ad],
                                    )

        self.assertEqual(send.await_args.kwargs["market_avg_price"], 1000)
        self.assertTrue(send.await_args.kwargs["below_market"])
        self.assertFalse(send.await_args.kwargs["show_market_average"])


if __name__ == "__main__":
    unittest.main()
