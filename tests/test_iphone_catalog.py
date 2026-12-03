"""New flagship iPhone models remain available to search."""
import unittest

from product_catalog import PHONE_MODELS, DEVICE_CATALOG
from filters import ad_device_key


class IPhoneCatalogTests(unittest.TestCase):
    def test_iphone_18_pro_models_are_in_catalog(self) -> None:
        expected = {"iphone 18 pro", "iphone 18 pro max"}
        self.assertTrue(expected.issubset(set(PHONE_MODELS)))
        self.assertTrue(expected.issubset(set(DEVICE_CATALOG)))

    def test_longest_model_match_keeps_iphone_18_pro_max(self) -> None:
        self.assertEqual(
            ad_device_key({"title": "Apple iPhone 18 Pro Max 256 GB"}),
            "iphone 18 pro max",
        )


if __name__ == "__main__":
    unittest.main()
