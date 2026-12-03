"""Conservative Kufar sold/unavailable checks for saved listings."""
from __future__ import annotations

import asyncio
import json
import unittest

from kufar_fetch import check_listing_availability


class FakeResponse:
    def __init__(self, status: int, html: str = "") -> None:
        self.status = status
        self._html = html

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def text(self) -> str:
        return self._html


class FakeSession:
    def __init__(self, status: int, html: str = "") -> None:
        self.status = status
        self.html = html

    def get(self, url: str, timeout=None):
        return FakeResponse(self.status, self.html)


def next_data(status: str, *, include_id: bool = True) -> str:
    ad = {"status": status, "title": "iPhone"}
    if include_id:
        ad["id"] = "123"
    payload = {"props": {"initialState": {"adView": {"data": ad}}}}
    return '<script id="__NEXT_DATA__" type="application/json">' + json.dumps(payload) + "</script>"


class FavoriteAvailabilityTests(unittest.TestCase):
    def test_404_is_definitive_unavailable(self) -> None:
        result = asyncio.run(check_listing_availability(FakeSession(404), "https://www.kufar.by/item/1"))
        self.assertFalse(result)

    def test_sold_status_is_definitive_unavailable(self) -> None:
        session = FakeSession(200, next_data("sold"))
        result = asyncio.run(check_listing_availability(session, "https://www.kufar.by/item/1"))
        self.assertFalse(result)

    def test_live_listing_is_available(self) -> None:
        session = FakeSession(200, next_data("active"))
        result = asyncio.run(check_listing_availability(session, "https://www.kufar.by/item/1"))
        self.assertTrue(result)

    def test_captcha_or_unknown_page_is_not_deleted(self) -> None:
        result = asyncio.run(check_listing_availability(FakeSession(200, "captcha"), "https://www.kufar.by/item/1"))
        self.assertIsNone(result)

    def test_other_domains_are_not_requested(self) -> None:
        result = asyncio.run(check_listing_availability(FakeSession(404), "https://example.com/item/1"))
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
