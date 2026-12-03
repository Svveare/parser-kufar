"""Проверка, что ветка «Товары» не падает с NameError."""
import unittest
from unittest.mock import patch

from bot_ui import (
    avito_city_screen_text, city_keyboard, country_keyboard, home_keyboard, home_text,
    location_keyboard, location_screen_text, price_screen_text, settings_keyboard,
    settings_screen_text, vip_keyboard, vip_text,
)
from handlers.goods_ui import (
    _goods_categories_keyboard,
    _goods_categories_text,
    _goods_mobile_brands_keyboard,
    _goods_mobile_brands_text,
)
from product_catalog import model_label


class GoodsUiImportTests(unittest.TestCase):
    def test_category_root_builds(self):
        text = _goods_categories_text({"product_category": "phones"})
        kb = _goods_categories_keyboard({"role": "regular", "keywords": []})
        self.assertIn("категори", text.lower())
        self.assertIn("Смартфоны", text)
        self.assertTrue(kb.inline_keyboard)
        last_row = kb.inline_keyboard[-1]
        self.assertEqual(last_row[0].callback_data, "nav:settings")

    def test_mobile_brands_screen_builds(self):
        text = _goods_mobile_brands_text()
        kb = _goods_mobile_brands_keyboard({"role": "regular", "keywords": []})
        self.assertIn("Смартфоны", text)
        self.assertTrue(kb.inline_keyboard)
        last_row = kb.inline_keyboard[-1]
        self.assertEqual(last_row[0].callback_data, "nav:goods")


class HomeUiTests(unittest.TestCase):
    def test_country_keyboard_has_flags(self) -> None:
        with patch("bot_ui.AVITO_ENABLED", True):
            kb = country_keyboard({"country": "by"})
        by_btn = kb.inline_keyboard[0][0].text
        ru_btn = kb.inline_keyboard[1][0].text
        self.assertIn("🇧🇾", by_btn)
        self.assertIn("🇷🇺", ru_btn)
        self.assertIn("Kufar", by_btn)

    def test_home_card_is_compact(self) -> None:
        user = {
            "active": True,
            "product_category": "phones",
            "keywords": ["iphone 15"],
            "max_price": 500,
            "city": "minsk",
            "memory_volumes": ["128"],
            "role": "regular",
        }
        text = home_text(user, is_new=False)
        self.assertIn("<b>Kufi</b>", text)
        self.assertIn("Kufar", text)
        self.assertIn("Поиск включён", text)
        self.assertIn("Смартфоны", text)
        self.assertNotIn("поиск телефонов", text)

    def test_home_filters_layout(self) -> None:
        user = {"active": True, "product_category": "phones"}
        kb = home_keyboard(is_admin=False, user=user)
        labels = [[btn.text for btn in row] for row in kb.inline_keyboard]
        self.assertIn(["⚙️ Настройки поиска"], labels)
        self.assertIn(["⭐ Избранное", "📊 Аналитика"], labels)
        self.assertNotIn(["📱 Мои модели", "💰 Цена и фильтры", "💾 Память"], labels)
        vip_kb = home_keyboard(is_admin=False, user={"role": "vip", "active": True})
        vip_labels = [[btn.text for btn in row] for row in vip_kb.inline_keyboard]
        self.assertIn(["🔎 Проверить рынок"], vip_labels)
        self.assertEqual(
            next(btn.callback_data for row in vip_kb.inline_keyboard for btn in row if btn.text == "🔎 Проверить рынок"),
            "nav:load_ads",
        )

    def test_settings_menu_groups_search_options(self):
        user = {
            "active": True, "role": "regular", "country": "by",
            "product_category": "phones", "keywords": ["iphone 15", "iphone 15 pro"],
            "max_price": 500, "memory_volumes": ["128"], "city": "minsk",
        }
        text = settings_screen_text(user)
        self.assertIn("Настройки поиска", text)
        self.assertIn("2 модели", text)
        self.assertIn("Любое состояние", text)
        self.assertIn("Состояние: <b>Любое состояние</b>", price_screen_text(user))
        labels = [[btn.text for btn in row] for row in settings_keyboard(user).inline_keyboard]
        self.assertIn(["📱 Товары", "💰 Цена и состояние"], labels)
        self.assertIn(["💾 Память", "📍 Местоположение"], labels)
        self.assertEqual(location_keyboard().inline_keyboard[-1][0].callback_data, "nav:settings")
        self.assertEqual(country_keyboard(user, onboarding=True).inline_keyboard[-1][0].callback_data, "nav:home")
        self.assertEqual(city_keyboard(user, onboarding=True).inline_keyboard[-1][0].callback_data, "nav:home")
        self.assertEqual(city_keyboard(user).inline_keyboard[-1][0].callback_data, "nav:location")

    def test_vip_negotiable_mode_is_visible_and_selectable(self):
        user = {
            "role": "vip",
            "vip_feed_mode": "negotiable",
            "country": "by",
            "keywords": ["iphone 15"],
        }
        keyboard = vip_keyboard(user)
        buttons = [button for row in keyboard.inline_keyboard for button in row]
        selected = next(button for button in buttons if button.callback_data == "nav:vipf:negotiable")
        self.assertIn("Договорная", selected.text)
        self.assertIn("✓", selected.text)
        self.assertIn("Договорная цена", vip_text(user))


class ModelLabelTests(unittest.TestCase):
    def test_iphone_and_macbook(self) -> None:
        self.assertEqual(model_label("iphone 15 pro"), "iPhone 15 Pro")
        self.assertEqual(model_label("iphone se"), "iPhone SE")
        self.assertEqual(model_label("macbook air m1"), "MacBook Air M1")
        self.assertEqual(model_label("ipad pro 12.9"), "iPad Pro 12.9")
        self.assertEqual(model_label("apple watch series 7"), "Apple Watch Series 7")
        self.assertEqual(model_label("samsung galaxy s24 ultra"), "Galaxy S24 Ultra")
        self.assertEqual(model_label("samsung galaxy z flip 7 fe"), "Galaxy Z Flip 7 FE")


if __name__ == "__main__":
    unittest.main()

class MessageFormattingTests(unittest.TestCase):
    def test_user_provided_city_is_html_escaped(self) -> None:
        user = {
            "active": True,
            "role": "regular",
            "country": "ru",
            "product_category": "phones",
            "keywords": ["iphone 15"],
            "max_price": 25000,
            "memory_volumes": ["128"],
            "avito_city_label": "<script>alert(1)</script> & Москва",
        }
        screens = (
            home_text(user, is_new=False),
            settings_screen_text(user),
            location_screen_text(user),
            avito_city_screen_text(user),
        )
        for screen in screens:
            self.assertNotIn("<script>", screen)
            self.assertIn("&lt;script&gt;", screen)

