"""Проверки дополнительных фильтров по состоянию устройства."""
import unittest

from user_matching import _condition_filter_matches


class ConditionFilterTests(unittest.TestCase):
    def test_any_accepts_every_condition(self):
        self.assertTrue(_condition_filter_matches({"title": "разбитый телефон"}, "any"))

    def test_new_requires_new_marker(self):
        self.assertTrue(_condition_filter_matches({"condition_label": "Новое"}, "new"))
        self.assertFalse(_condition_filter_matches({"condition_label": "Хорошее"}, "new"))

    def test_good_excludes_explicit_defects(self):
        self.assertTrue(_condition_filter_matches({"condition_label": "Б/у", "summary": "рабочий телефон"}, "good"))
        self.assertFalse(_condition_filter_matches({"title": "iPhone, не включается"}, "good"))


if __name__ == "__main__":
    unittest.main()
