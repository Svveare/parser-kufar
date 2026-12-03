"""Формат карточки объявления."""
import unittest

from formatter import format_ad, truncate_ad_caption
from html.parser import HTMLParser


class FormatAdTests(unittest.TestCase):
    def _sample_ad(self) -> dict:
        return {
            "title": "iPhone 15 256",
            "price": 5000,
            "price_usd": 1600,
            "location": "Минск",
            "summary": "256 GB",
            "description": "x" * 200,
            "link": "https://www.kufar.by/item/1",
            "list_time": "2024-08-24T10:49:00Z",
        }

    def test_compact_hides_description_and_date(self) -> None:
        ad = self._sample_ad()
        text = format_ad(ad, compact=True, country="by")
        self.assertNotIn("Опубликовано", text)
        self.assertIn("iPhone 15", text)
        self.assertNotIn("x" * 20, text)

    def test_vip_shows_date_and_description(self) -> None:
        ad = self._sample_ad()
        text = format_ad(ad, compact=False, country="by")
        self.assertIn("Опубликовано", text)
        self.assertIn("xxx", text)

    def test_triple_price_in_card(self) -> None:
        ad = self._sample_ad()
        text = format_ad(ad, compact=True, country="by")
        self.assertIn("Br", text)
        self.assertIn("$", text)
        self.assertIn("₽", text)

    def test_card_has_clear_visual_sections_and_market_delta(self) -> None:
        ad = self._sample_ad()
        text = format_ad(ad, market_avg_price=6000, compact=True, country="by")
        self.assertIn("📱 <b>iPhone 15", text)
        self.assertIn("💰 <b>", text)
        self.assertIn("Типичная цена рынка", text)
        self.assertIn("Ниже средней", text)
        self.assertIn("Открыть на Kufar", text)

    def test_long_caption_keeps_balanced_html_and_source_link(self) -> None:
        raw = (
            "<b>" + "Описание " * 300 + "</b>\n\n"
            '🔗 <a href="https://www.kufar.by/item/1">Открыть на Kufar</a>'
        )
        text = truncate_ad_caption(raw)
        self.assertIn("Открыть на Kufar", text)
        self.assertEqual(text.count("<b>"), text.count("</b>"))
        self.assertEqual(text.count("<a "), text.count("</a>"))
        self.assertEqual(text.count("…"), 1)

        class HTMLCheck(HTMLParser):
            pass

        parser = HTMLCheck()
        parser.feed(text)
        parser.close()

    def test_negotiable_price_never_gets_below_market_badge(self) -> None:
        ad = self._sample_ad()
        ad["price"] = None
        text = format_ad(ad, market_avg_price=6000, compact=True, country="by")
        self.assertIn("договорная", text)
        self.assertNotIn("НИЖЕ РЫНКА", text)

    def test_market_avg_triple(self) -> None:
        ad = self._sample_ad()
        text = format_ad(
            ad,
            market_avg_price=4200,
            compact=False,
            country="by",
        )
        self.assertIn("Типичная цена рынка", text)
        self.assertIn("4 200 Br", text)

    def test_zero_price_is_negotiable(self) -> None:
        ad = self._sample_ad()
        ad["price"] = 0
        text = format_ad(ad, compact=True, country="by")
        self.assertIn("договорная", text)
        self.assertNotIn("≈ 1$", text)

    def test_missing_price_is_negotiable(self) -> None:
        ad = self._sample_ad()
        ad["price"] = None
        text = format_ad(ad, compact=True, country="by")
        self.assertIn("договорная", text)

    def test_below_market_badge_is_first_line_for_real_discount(self) -> None:
        ad = self._sample_ad()
        ad["price"] = 800
        text = format_ad(
            ad,
            market_avg_price=1000,
            show_market_average=False,
            compact=True,
            country="by",
        )
        self.assertTrue(text.startswith("🔥 <b>НИЖЕ РЫНКА ·"))
        self.assertNotIn("Средняя цена", text)

    def test_no_below_market_badge_when_price_is_negotiable(self) -> None:
        ad = self._sample_ad()
        ad["price"] = None
        text = format_ad(ad, market_avg_price=1000, below_market=True, compact=True, country="by")
        self.assertNotIn("НИЖЕ РЫНКА", text)
        self.assertNotIn("Средняя цена", text)
        self.assertIn("договорная", text)

    def test_negotiable_vip_stream_gets_its_own_first_line_label(self) -> None:
        ad = self._sample_ad()
        ad["price"] = 0
        text = format_ad(ad, negotiable_feed=True, compact=True, country="by")
        self.assertTrue(text.startswith("🤝 <b>ЦЕНА ДОГОВОРНАЯ</b>"))

    def test_kazakhstan_price_keeps_tenge_and_usd(self) -> None:
        ad = self._sample_ad()
        ad["price"] = 45558
        text = format_ad(ad, compact=True, country="kz")
        self.assertIn("₸", text)
        self.assertIn("$", text)
        self.assertNotIn("Br", text)

    def test_ukraine_price_keeps_hryvnia_and_usd(self) -> None:
        ad = self._sample_ad()
        ad["price"] = 4512
        text = format_ad(ad, compact=True, country="ua")
        self.assertIn("₴", text)
        self.assertIn("$", text)
        self.assertNotIn("Br", text)


if __name__ == "__main__":
    unittest.main()
