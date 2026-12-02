"""Проверка компактного каталога актуальных флагманов Xiaomi."""
import unittest

from goods_tree import XIAOMI_MODELS, XIAOMI_LINES


class XiaomiCatalogTests(unittest.TestCase):
    def test_only_current_flagship_models_are_listed(self) -> None:
        self.assertEqual(
            set(XIAOMI_MODELS),
            {
                "xiaomi 17 ultra",
                "xiaomi 18 pro",
                "xiaomi 18 pro max",
                "xiaomi 18 fold",
            },
        )
        self.assertEqual(set(XIAOMI_LINES["xi"]), set(XIAOMI_MODELS))

    def test_no_redmi_poco_or_old_generations(self) -> None:
        self.assertTrue(all("redmi" not in model and "poco" not in model for model in XIAOMI_MODELS))
        self.assertTrue(all(not model.startswith("xiaomi 15") for model in XIAOMI_MODELS))


class SamsungCatalogTests(unittest.TestCase):
    def test_latest_s26_flagship_models_are_available(self) -> None:
        from product_catalog import PHONE_MODELS
        self.assertTrue({
            "samsung galaxy s26",
            "samsung galaxy s26 plus",
            "samsung galaxy s26 ultra",
        }.issubset(set(PHONE_MODELS)))


if __name__ == "__main__":
    unittest.main()
