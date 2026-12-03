"""Фоновая рассылка: парсинг Kufar и отправка подходящих объявлений подписчикам."""
from __future__ import annotations

import asyncio
import logging
from html import escape
import time
from weakref import WeakValueDictionary

import aiohttp

from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto

from currency_display import format_vip_plan_price
from config import (
    AVITO_CHECK_INTERVAL,
    AVITO_VIP_CHECK_INTERVAL,
    CHECK_INTERVAL,
    FEED_REFRESH_SECONDS,
    FIRST_RUN_LIMIT,
    MARKET_DISCOUNT_THRESHOLD,
    MAX_AD_PHOTOS,
    REGULAR_CHECK_INTERVAL,
    VIP_CHECK_INTERVAL,
    ROLLYPAY_ENABLED,
    VIP_REMINDER_HOURS,
    VIP_REMINDER_WINDOW_SECONDS,
    FAVORITE_VERIFY_INTERVAL_SECONDS,
    FAVORITE_VERIFY_BATCH_SIZE,
    get_vip_plan,
)
from db import (
    add_favorite,
    avg_market_price,
    checkpoint_wal,
    favorite_links,
    is_favorite,
    save_ad_snapshot,
    update_favorite_price,
    expire_all_vip,
    get_active_users,
    get_vip_expiring_users,
    claim_vip_lifecycle_event,
    complete_vip_lifecycle_event,
    get_expired_vip_offer_candidates,
    claim_vip_discount_offer,
    complete_vip_discount_offer,
    get_favorites_to_verify,
    record_favorite_availability,
    has_seen_any,
    increment_sent,
    mark_seen,
    prune_price_tables,
    prune_seen_ads,
    prune_unknown_market_prices,
    save_market_prices,
    seen_links_for,
    set_active,
    set_poll_last_run,
    sql_metrics_snapshot,
)
from filters import ad_device_key, is_whole_phone_listing, matches_filters
from filters import ideal_passes
from formatter import format_ad, truncate_ad_caption
from logging_setup import log_exception
from marketplace.keys import (
    FetchKey,
    group_users_by_fetch_key,
    user_is_avito_pollable,
    user_is_kufar_pollable,
    user_primary_source,
)
from marketplace.registry import get_adapter
from marketplace.types import SOURCE_AVITO, SOURCE_KUFAR, normalize_primary_source
from kufar_fetch import (
    DEFAULT_HEADERS,
    enrich_ads_descriptions,
    check_listing_availability,
)
from product_catalog import is_phones_category
from user_matching import VIP_SPECIAL_MAX_PRICE, match_ads_for_user

log = logging.getLogger("kufar_bot.poller")

first_run_notified: set[int] = set()
_fetch_cache: dict[FetchKey, tuple[float, list[dict]]] = {}
_fetch_key_locks: WeakValueDictionary[FetchKey, asyncio.Lock] = WeakValueDictionary()
_user_dispatch_locks: WeakValueDictionary[int, asyncio.Lock] = WeakValueDictionary()
_manual_load_locks: WeakValueDictionary[int, asyncio.Lock] = WeakValueDictionary()
_manual_load_at: dict[int, float] = {}
MANUAL_LOAD_COOLDOWN_SECONDS = 60.0
FETCH_KEY_CONCURRENCY = 3
POLL_DUE_SLEEP_FLOOR = 1.0
_last_description_metrics = (0.0, 0.0, 0)
_source_failures: dict[str, int] = {}
_source_retry_after: dict[str, float] = {}


def _evict_stale_fetch_cache(now: float) -> None:
    stale = [
        key
        for key, (ts, _) in _fetch_cache.items()
        if now - ts >= FEED_REFRESH_SECONDS
    ]
    for key in stale:
        _fetch_cache.pop(key, None)

VIP_EXPIRED_MSG = (
    "💎 <b>Подписка VIP завершилась</b>\n"
    "┈┈┈┈┈┈┈┈┈┈\n"
    "Объёмы памяти возвращены к базовому значению <b>64 ГБ</b>.\n"
    "Модели и бюджет сохранены.\n\n"
    "<i>Продлить VIP можно в главном меню.</i>"
)
FIRST_RUN_DIGEST_MSG_KUFAR = (
    "🔎 <b>Первичная проверка завершена</b>\n"
    "┈┈┈┈┈┈┈┈┈┈\n"
    "Показали первые <b>{n}</b> подходящих объявлений.\n"
    "Остальные новые совпадения Kufi будет присылать автоматически."
)
FIRST_RUN_DIGEST_MSG_AVITO = (
    "🔎 <b>Первичная проверка завершена</b>\n"
    "┈┈┈┈┈┈┈┈┈┈\n"
    "Показали первые <b>{n}</b> подходящих объявлений.\n"
    "Остальные новые совпадения Kufi будет присылать автоматически."
)


def _first_run_digest_msg(user: dict) -> str:
    if user_primary_source(user) == SOURCE_AVITO:
        return FIRST_RUN_DIGEST_MSG_AVITO.format(n=FIRST_RUN_LIMIT)
    return FIRST_RUN_DIGEST_MSG_KUFAR.format(n=FIRST_RUN_LIMIT)


def _description_candidates(
    matched: list[dict],
    already_seen: set[str],
    *,
    first_run: bool,
) -> list[dict]:
    candidates = matched[:FIRST_RUN_LIMIT] if first_run else matched
    return [
        ad
        for ad in candidates
        if ad.get("link")
        and ad["link"] not in already_seen
        and not (ad.get("description") or "").strip()
    ]


def _ingest_market_prices_from_ads(ads: list[dict]) -> None:
    """Пополняет market_prices только целыми телефонами из батча листинга."""
    rows: list[tuple[str, str, int, str]] = []
    for ad in ads:
        if not is_whole_phone_listing(ad):
            continue
        if not matches_filters(
            ad,
            VIP_SPECIAL_MAX_PRICE,
            [],
            memory_volumes=None,
            smart_filtering=True,
            device_filter=False,
            memory_filter=False,
        ):
            continue
        dk = ad_device_key(ad)
        price = ad.get("price")
        link = ad.get("link")
        if not dk or not isinstance(price, int) or price <= 0:
            continue
        if not isinstance(link, str) or not link.strip():
            continue
        source = normalize_primary_source(ad.get("source"))
        rows.append((link, dk, price, source))
    save_market_prices(rows)


def _is_vip_user(user: dict) -> bool:
    return user.get("role") == "vip"


def _poll_source(user: dict) -> str:
    return user_primary_source(user)


def _user_interval(user: dict, source: str | None = None) -> float:
    src = normalize_primary_source(source or _poll_source(user))
    is_vip = _is_vip_user(user)
    if src == SOURCE_AVITO:
        return float(
            AVITO_VIP_CHECK_INTERVAL if is_vip else AVITO_CHECK_INTERVAL
        )
    return float(VIP_CHECK_INTERVAL if is_vip else REGULAR_CHECK_INTERVAL)


def _user_last_run(user: dict, source: str | None = None) -> float:
    src = normalize_primary_source(source or _poll_source(user))
    is_vip = _is_vip_user(user)
    if src == SOURCE_AVITO:
        if is_vip:
            return float(user.get("poll_last_avito_vip") or 0)
        return float(user.get("poll_last_avito_regular") or 0)
    if is_vip:
        return float(user.get("poll_last_vip") or 0)
    return float(user.get("poll_last_regular") or 0)


def _seconds_until_due(user: dict, now: float, source: str | None = None) -> float:
    prev = _user_last_run(user, source)
    if prev <= 0:
        return 0.0
    return max(0.0, _user_interval(user, source) - (now - prev))


def _should_process_user(
    user: dict,
    *,
    now: float | None = None,
    source: str | None = None,
) -> bool:
    t = time.time() if now is None else now
    return _seconds_until_due(user, t, source) <= 0.0


def _poll_sleep_seconds(
    users: list[dict],
    now: float,
    *,
    tick: float | None = None,
) -> float:
    """Сколько спать до следующего прохода: не дольше тика, не позже due."""
    cap = float(CHECK_INTERVAL if tick is None else tick)
    cap = max(0.05, cap)
    if not users:
        return cap
    pollable_users = []
    for user in users:
        source = _poll_source(user)
        if source == SOURCE_KUFAR and user_is_kufar_pollable(user):
            pollable_users.append(user)
        elif source == SOURCE_AVITO and user_is_avito_pollable(user):
            pollable_users.append(user)
    if not pollable_users:
        return cap
    soonest = min(
        max(
            _seconds_until_due(user, now, _poll_source(user)),
            _source_retry_after.get(_poll_source(user), 0.0) - now,
        )
        for user in pollable_users
    )
    if soonest <= 0:
        return min(cap, POLL_DUE_SLEEP_FLOOR)
    return min(cap, soonest)


def _due_users_by_source(users: list[dict], now: float) -> dict[str, list[dict]]:
    due = {SOURCE_KUFAR: [], SOURCE_AVITO: []}
    for user in users:
        source = _poll_source(user)
        pollable = user_is_kufar_pollable(user) if source == SOURCE_KUFAR else user_is_avito_pollable(user)
        if (
            pollable
            and now >= _source_retry_after.get(source, 0.0)
            and _should_process_user(user, now=now, source=source)
        ):
            due[source].append(user)
    return due


def _mark_user_polled(user: dict) -> None:
    is_vip = _is_vip_user(user)
    source = _poll_source(user)
    set_poll_last_run(user["chat_id"], is_vip=is_vip, source=source)
    stamped = int(time.time())
    if source == SOURCE_AVITO:
        if is_vip:
            user["poll_last_avito_vip"] = stamped
        else:
            user["poll_last_avito_regular"] = stamped
    elif is_vip:
        user["poll_last_vip"] = stamped
    else:
        user["poll_last_regular"] = stamped


async def _notify_vip_expired(bot: Bot, chat_ids: list[int]) -> None:
    for chat_id in chat_ids:
        try:
            await bot.send_message(chat_id, VIP_EXPIRED_MSG, parse_mode=ParseMode.HTML)
            await asyncio.sleep(0.05)
        except TelegramForbiddenError:
            set_active(chat_id, False)
        except Exception as exc:
            log_exception(log, "vip expired notify failed chat_id=%s: %s", chat_id, exc)


def _is_unreachable_chat(exc: TelegramBadRequest) -> bool:
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "chat not found",
            "user is deactivated",
            "peer_id_invalid",
            "bot was blocked",
        )
    )


def _favorite_keyboard(snapshot_id: str, saved: bool, *, is_vip: bool = False) -> InlineKeyboardMarkup:
    if saved:
        text = "⭐ В избранном · убрать"
        action = "r"
    else:
        text = "☆ В избранное"
        action = "a"
    rows = [[InlineKeyboardButton(text=text, callback_data=f"fav:{action}:{snapshot_id}")]]
    if not is_vip:
        upgrade_callback = "nav:vip:plans" if ROLLYPAY_ENABLED else "nav:vip"
        rows.append([InlineKeyboardButton(text="💎 Подробнее с VIP", callback_data=upgrade_callback)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _send_ad(
    bot: Bot,
    chat_id: int,
    ad: dict,
    *,
    market_avg_price: int | None = None,
    below_market: bool = False,
    ideal_feed: bool = False,
    negotiable_feed: bool = False,
    show_market_average: bool = True,
    include_photos: bool = False,
    compact: bool = False,
    country: str | None = None,
    is_vip: bool = False,
) -> tuple[bool, bool]:
    """(доставлено, пользователь отключён — блокировка бота)."""
    text = truncate_ad_caption(
        format_ad(
            ad,
            market_avg_price=market_avg_price,
            below_market=below_market,
            ideal_feed=ideal_feed,
            negotiable_feed=negotiable_feed,
            show_market_average=show_market_average,
            compact=compact,
            country=country,
        )
    )
    photos = [p for p in (ad.get("photo_urls") or []) if isinstance(p, str) and p.strip()]
    if include_photos and photos:
        photos = photos[: min(5, MAX_AD_PHOTOS)]
    else:
        photos = []

    snapshot_id = await asyncio.to_thread(save_ad_snapshot, chat_id, ad)
    saved = await asyncio.to_thread(is_favorite, chat_id, ad.get("source") or SOURCE_KUFAR, ad.get("link") or "")
    controls = _favorite_keyboard(snapshot_id, saved, is_vip=is_vip) if snapshot_id else None

    async def _deliver_text() -> None:
        await bot.send_message(
            chat_id, text, disable_web_page_preview=False, reply_markup=controls
        )

    async def _deliver_media() -> None:
        # Telegram не позволяет прикрепить inline-клавиатуру к media group.
        # Поэтому первое фото становится карточкой объявления с подписью и
        # кнопкой избранного в том же сообщении, а остальные фото идут альбомом.
        await bot.send_photo(
            chat_id=chat_id,
            photo=photos[0],
            caption=text,
            parse_mode=ParseMode.HTML,
            reply_markup=controls,
        )
        rest = photos[1:]
        if not rest:
            return
        try:
            await asyncio.sleep(0.25)
            if len(rest) == 1:
                await bot.send_photo(chat_id=chat_id, photo=rest[0])
            else:
                await bot.send_media_group(
                    chat_id=chat_id,
                    media=[InputMediaPhoto(media=photo) for photo in rest],
                )
        except Exception as exc:
            # The main listing + favorite action are already delivered; an
            # unavailable extra image must not make poller resend the listing.
            log.warning("extra ad photos failed chat_id=%s: %s", chat_id, exc)

    async def _deliver() -> None:
        if include_photos and photos:
            await _deliver_media()
            return
        await _deliver_text()

    try:
        await _deliver()
        return True, False
    except TelegramRetryAfter as e:
        log.warning("send flood_wait chat_id=%s sec=%s", chat_id, e.retry_after)
        await asyncio.sleep(e.retry_after + 1)
        try:
            await _deliver()
            return True, False
        except Exception as exc:
            log_exception(log, "send retry failed chat_id=%s: %s", chat_id, exc)
            return False, False
    except TelegramForbiddenError:
        log.info("user blocked bot chat_id=%s — subscription off", chat_id)
        set_active(chat_id, False)
        return False, True
    except TelegramBadRequest as exc:
        if _is_unreachable_chat(exc):
            log.info("user unreachable chat_id=%s — subscription off", chat_id)
            set_active(chat_id, False)
            return False, True
        log.warning("send bad_request chat_id=%s: %s", chat_id, exc)
        if photos and include_photos:
            try:
                await _deliver_text()
                return True, False
            except Exception as fallback_exc:
                log_exception(
                    log, "send text fallback failed chat_id=%s: %s", chat_id, fallback_exc
                )
        return False, False
    except Exception as exc:
        log_exception(log, "send failed chat_id=%s: %s", chat_id, exc)
        return False, False


async def _process_user(
    bot: Bot,
    user: dict,
    ads: list[dict],
    market_cache: dict[str, int | None],
    *,
    matched: list[dict] | None = None,
    session: aiohttp.ClientSession | None = None,
) -> int:
    chat_id = user["chat_id"]
    is_vip = user.get("role") == "vip"
    feed_mode = (user.get("vip_feed_mode") or "normal") if is_vip else "normal"
    source = user_primary_source(user)

    # Отслеживаем изменение цены только у избранных объявлений.
    # Проверяем весь свежий набор источника, а не только совпадения по текущему лимиту цены.
    fav_links = await asyncio.to_thread(favorite_links, chat_id, source)
    if fav_links:
        for candidate in ads:
            link = str(candidate.get("link") or "")
            if not link or link not in fav_links:
                continue
            event = await asyncio.to_thread(update_favorite_price, chat_id, source, candidate)
            if event:
                old_price = event["old_price"]
                new_price = event["new_price"]
                direction = "снизилась" if new_price < old_price else "повысилась"
                try:
                    from currency_display import format_triple_price
                    price_text = (
                        f"{format_triple_price(old_price, country=user.get('country'))} → "
                        f"<b>{format_triple_price(new_price, country=user.get('country'))}</b>"
                    )
                    await bot.send_message(
                        chat_id,
                        f"{'📉' if new_price < old_price else '📈'} <b>Цена в избранном {direction}</b>\n"
                        "┈┈┈┈┈┈┈┈┈┈\n"
                        f"{escape(str(event['title'] or 'Объявление'))}\n\n"
                        f"<b>{price_text}</b>",
                        parse_mode=ParseMode.HTML,
                        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                            InlineKeyboardButton(text="↗ Открыть объявление", url=event["link"])
                        ]]),
                    )
                except Exception as exc:
                    log_exception(log, "favorite price alert failed chat_id=%s: %s", chat_id, exc)

    if matched is None:
        matched = match_ads_for_user(user, ads, market_cache)
    if not matched:
        return 0

    if "_poll_first_run" in user:
        is_first_run = bool(user.pop("_poll_first_run"))
    else:
        is_first_run = not has_seen_any(chat_id)
    skipped_first_run = 0
    if is_first_run:
        to_send = matched[:FIRST_RUN_LIMIT]
        skipped_first_run = max(0, len(matched) - FIRST_RUN_LIMIT)
        for ad in matched[FIRST_RUN_LIMIT:]:
            mark_seen(chat_id, ad["link"], source=source)
    else:
        to_send = matched

    links = [ad["link"] for ad in to_send if ad.get("link")]
    already_seen = seen_links_for(chat_id, links, source=source)

    ideal_mode = is_vip and feed_mode == "ideal"
    if ideal_mode:
        strict_ok: list[dict] = []
        for ad in to_send:
            link = ad.get("link")
            if not link or link in already_seen:
                continue
            if ideal_passes(
                ad, stage="strict", skip_battery=not is_phones_category(user.get("product_category"))
            ):
                strict_ok.append(ad)
            else:
                mark_seen(chat_id, link, source=source)
                already_seen.add(link)
        to_send = strict_ok
        if not to_send:
            return 0

    delivered_count = 0
    for ad in to_send:
        link = ad.get("link")
        if not link or link in already_seen:
            continue

        device_key = ad_device_key(ad)
        price = ad.get("price")
        cache_key = f"{source}:{device_key}" if device_key else ""
        market_avg = None
        if device_key:
            if cache_key not in market_cache:
                market_cache[cache_key] = await asyncio.to_thread(
                    avg_market_price, device_key, source=source
                )
            market_avg = market_cache[cache_key]

        # Labels belong to the actual numeric price comparison, not to the
        # selected VIP mode. A negotiable listing has no comparable price and
        # must never be shown as "below market".
        below_market = bool(
            market_avg
            and isinstance(price, (int, float))
            and not isinstance(price, bool)
            and price > 0
            and price < market_avg * MARKET_DISCOUNT_THRESHOLD
        )

        ok, deactivated = await _send_ad(
            bot,
            chat_id,
            ad,
            market_avg_price=market_avg,
            below_market=below_market,
            ideal_feed=ideal_mode,
            negotiable_feed=is_vip and feed_mode == "negotiable",
            show_market_average=is_vip,
            include_photos=is_vip,
            compact=not is_vip,
            country=str(user.get("country") or "by").strip().lower(),
            is_vip=is_vip,
        )
        if ok:
            delivered_count += 1
            mark_seen(chat_id, link, source=source)
            already_seen.add(link)
            increment_sent(chat_id)
            await asyncio.sleep(0.05)
        elif deactivated:
            user["active"] = False
            break
        else:
            log.warning(
                "send not delivered chat_id=%s link=%s",
                chat_id,
                ad.get("link"),
            )

    if (
        is_first_run
        and skipped_first_run > 0
        and chat_id not in first_run_notified
    ):
        first_run_notified.add(chat_id)
        try:
            await bot.send_message(
                chat_id,
                _first_run_digest_msg(user),
                parse_mode=ParseMode.HTML,
            )
        except Exception as exc:
            log_exception(log, "first-run digest failed chat_id=%s: %s", chat_id, exc)
    return delivered_count


async def _batch_enrich_vip_descriptions(
    due: list[dict],
    groups: dict[FetchKey, list[dict]],
    ads_by_key: dict[FetchKey, list[dict]],
    market_cache: dict[str, int | None],
    *,
    session: aiohttp.ClientSession,
) -> dict[int, list[dict]]:
    """Один HTTP-проход на link для VIP; возвращает matched по chat_id."""
    global _last_description_metrics
    matched_by_chat: dict[int, list[dict]] = {}
    by_link: dict[str, dict] = {}
    match_seconds = 0.0
    for key, group_users in groups.items():
        if key[0] == SOURCE_AVITO:
            continue
        ads = ads_by_key.get(key) or []
        if not ads:
            continue
        for user in group_users:
            if user.get("role") != "vip":
                continue
            user_match_started = time.perf_counter()
            matched = match_ads_for_user(user, ads, market_cache)
            match_seconds += time.perf_counter() - user_match_started
            chat_id = int(user["chat_id"])
            matched_by_chat[chat_id] = matched
            if not matched:
                continue
            source = user_primary_source(user)
            links = [ad["link"] for ad in matched if ad.get("link")]
            already_seen = seen_links_for(chat_id, links, source=source)
            first_run = not has_seen_any(chat_id)
            candidates = _description_candidates(
                matched,
                already_seen,
                first_run=first_run,
            )
            user["_poll_first_run"] = first_run
            for ad in candidates:
                link = ad["link"]
                by_link.setdefault(link, ad)
    enrich_started = time.perf_counter()
    if by_link:
        await enrich_ads_descriptions(list(by_link.values()), session=session)
    _last_description_metrics = (
        match_seconds,
        time.perf_counter() - enrich_started,
        len(by_link),
    )
    return matched_by_chat


async def _fetch_catalog_groups(
    groups: dict[FetchKey, list[dict]],
    *,
    session: aiohttp.ClientSession,
    fresh_keys: set[FetchKey] | None = None,
) -> dict[FetchKey, list[dict]]:
    keys = list(groups.keys())
    if not keys:
        return {}
    now = time.time()
    _evict_stale_fetch_cache(now)
    ads_by_key: dict[FetchKey, list[dict]] = {}
    keys_to_fetch: list[FetchKey] = []
    forced = fresh_keys or set()
    for key in keys:
        cached = _fetch_cache.get(key)
        if key not in forced and cached and now - cached[0] < FEED_REFRESH_SECONDS:
            ads_by_key[key] = cached[1]
        else:
            keys_to_fetch.append(key)

    if keys_to_fetch:
        sem = asyncio.Semaphore(FETCH_KEY_CONCURRENCY)

        async def _one(key: FetchKey) -> tuple[FetchKey, list[dict], bool]:
            lock = _fetch_key_locks.setdefault(key, asyncio.Lock())
            async with lock:
                current_time = time.time()
                cached = _fetch_cache.get(key)
                if key not in forced and cached and current_time - cached[0] < FEED_REFRESH_SECONDS:
                    return key, cached[1], False
                async with sem:
                    ads = await get_adapter(key[0]).fetch_for_key(key, session=session)
                _fetch_cache[key] = (time.time(), ads)
                return key, ads, True

        batches = await asyncio.gather(*(_one(key) for key in keys_to_fetch))
        for key, ads, was_fetched in batches:
            ads_by_key[key] = ads
            if was_fetched and fresh_keys is not None:
                fresh_keys.add(key)

    return ads_by_key


async def _dispatch_due(
    bot: Bot,
    due: list[dict],
    *,
    source: str = SOURCE_KUFAR,
) -> int:
    if not due:
        return 0
    sql_metrics_snapshot(reset=True)
    src = normalize_primary_source(source)
    group_started = time.perf_counter()
    groups = group_users_by_fetch_key(due)
    group_seconds = time.perf_counter() - group_started
    http_counts = {"total": 0, "catalog": 0, "description": 0}
    fresh_keys: set[FetchKey] = set()

    async def on_request_start(_session, _trace_context, params) -> None:
        http_counts["total"] += 1
        if "/item/" in str(params.url):
            http_counts["description"] += 1
        else:
            http_counts["catalog"] += 1

    trace_config = aiohttp.TraceConfig()
    trace_config.on_request_start.append(on_request_start)
    connector = aiohttp.TCPConnector(limit=8)
    async with aiohttp.ClientSession(
        headers=DEFAULT_HEADERS, connector=connector, trace_configs=[trace_config]
    ) as session:
        fetch_started = time.perf_counter()
        ads_by_key = await _fetch_catalog_groups(
            groups, session=session, fresh_keys=fresh_keys
        )
        fetch_seconds = time.perf_counter() - fetch_started
        ingest_ads: list[dict] = []
        seen_links: set[str] = set()
        for key in fresh_keys:
            for ad in ads_by_key.get(key) or []:
                link = ad.get("link")
                if not isinstance(link, str) or not link or link in seen_links:
                    continue
                seen_links.add(link)
                ingest_ads.append(ad)
        await asyncio.to_thread(_ingest_market_prices_from_ads, ingest_ads)
        market_cache: dict[str, int | None] = {}
        matched_by_chat = await _batch_enrich_vip_descriptions(
            due, groups, ads_by_key, market_cache, session=session
        )
        match_seconds, enrich_seconds, description_candidates = _last_description_metrics
        delivery_started = time.perf_counter()
        sent_count = 0
        log.info(
            "poll %s metrics users=%d keys=%d ads=%d http=%d catalog_http=%d "
            "description_http=%d description_candidates=%d group_s=%.3f "
            "fetch_s=%.3f vip_match_s=%.3f enrich_s=%.3f",
            src,
            len(due),
            len(groups),
            len(ingest_ads),
            http_counts["total"],
            http_counts["catalog"],
            http_counts["description"],
            description_candidates,
            group_seconds,
            fetch_seconds,
            match_seconds,
            enrich_seconds,
        )
        for key, group_users in groups.items():
            ads = ads_by_key.get(key) or []
            for user in group_users:
                chat_id = int(user["chat_id"])
                user_lock = _user_dispatch_locks.setdefault(chat_id, asyncio.Lock())
                async with user_lock:
                    try:
                        prematched = matched_by_chat.get(chat_id)
                        if prematched is None:
                            user_match_started = time.perf_counter()
                            prematched = match_ads_for_user(user, ads, market_cache)
                            match_seconds += time.perf_counter() - user_match_started
                        sent_count += await _process_user(
                            bot,
                            user,
                            ads,
                            market_cache,
                            matched=prematched,
                            session=session,
                        )
                        _mark_user_polled(user)
                    except Exception:
                        _mark_user_polled(user)
                        log_exception(
                            log, "poll user failed chat_id=%s", user["chat_id"]
                        )
        delivery_seconds = time.perf_counter() - delivery_started
        sql_count, sql_seconds = sql_metrics_snapshot(reset=True)
        log.info(
            "poll %s delivery_s=%.3f match_total_s=%.3f sent=%d sql_ops=%d sql_exec_s=%.3f",
            src,
            delivery_seconds,
            match_seconds,
            sent_count,
            sql_count,
            sql_seconds,
        )
        return sent_count

async def load_user_ads_now(bot: Bot, user: dict) -> int:
    """Совместимый entrypoint: полная ручная загрузка разрешена только VIP."""
    return await load_all_vip_ads_now(bot, user)


async def load_all_vip_ads_now(bot: Bot, user: dict) -> int:
    """Свежий ручной поиск для VIP: не зависит от seen_ads и FIRST_RUN_LIMIT."""
    if not isinstance(user, dict) or user.get("chat_id") is None:
        raise ValueError("Не удалось определить пользователя.")
    if user.get("role") != "vip":
        raise ValueError("Полная ручная загрузка доступна только VIP.")
    chat_id = int(user["chat_id"])
    source = user_primary_source(user)
    if not (user.get("keywords") or []):
        raise ValueError("Сначала выберите хотя бы одну модель в разделе «Товары».")
    if source == SOURCE_AVITO and not user_is_avito_pollable(user):
        raise ValueError(
            "Источник Avito не подключён или недоступен. Настройте разрешённый канал данных и выберите город."
        )
    if source == SOURCE_KUFAR and not user_is_kufar_pollable(user):
        raise ValueError("Проверьте страну и город в настройках поиска.")
    groups = group_users_by_fetch_key([user])
    if not groups:
        raise ValueError("Для текущих фильтров нет доступного поискового источника.")

    # Синхронизируем ручную выгрузку с автоматической рассылкой для того же
    # пользователя: один и тот же лот не должен прийти двумя каналами одновременно.
    lock = _manual_load_locks.setdefault(chat_id, asyncio.Lock())
    dispatch_lock = _user_dispatch_locks.setdefault(chat_id, asyncio.Lock())
    async with lock:
        async with dispatch_lock:
            now = time.monotonic()
            last = _manual_load_at.get(chat_id, 0.0)
            remaining = MANUAL_LOAD_COOLDOWN_SECONDS - (now - last)
            if remaining > 0:
                raise ValueError(
                    f"Повторная полная загрузка будет доступна через {max(1, int(remaining))} сек."
                )
            _manual_load_at[chat_id] = now
            if len(_manual_load_at) > 5000:
                cutoff = now - MANUAL_LOAD_COOLDOWN_SECONDS * 2
                for stale_chat_id, loaded_at in list(_manual_load_at.items()):
                    if loaded_at < cutoff:
                        _manual_load_at.pop(stale_chat_id, None)

            timeout = aiohttp.ClientTimeout(total=30)
            connector = aiohttp.TCPConnector(limit=8, ttl_dns_cache=300)
            headers = dict(DEFAULT_HEADERS)
            async with aiohttp.ClientSession(timeout=timeout, connector=connector, headers=headers) as session:
                ads_by_key = await _fetch_catalog_groups(groups, session=session, fresh_keys=set(groups))
                all_ads: list[dict] = []
                for items in ads_by_key.values():
                    all_ads.extend(items or [])
                # Уникальность по источнику и ссылке, но никакой фильтрации по seen_ads.
                unique: dict[tuple[str, str], dict] = {}
                for ad in all_ads:
                    link = str(ad.get("link") or "").strip()
                    if link:
                        unique[(source, link)] = ad
                candidates = list(unique.values())
                _ingest_market_prices_from_ads(candidates)
                market_cache: dict[str, int | None] = {}
                # Ручная полная выгрузка показывает все объявления, совпавшие с
                # основными фильтрами пользователя. VIP-режимы потока (ниже рынка,
                # обмен, идеальные) остаются настройкой автоматических уведомлений.
                manual_user = dict(user)
                manual_user["vip_feed_mode"] = "normal"
                matched = match_ads_for_user(manual_user, candidates, market_cache)
                if not matched:
                    return 0
                # VIP full-load order is predictable and easy to compare.
                matched.sort(key=lambda item: (int(item.get("price") or 0) <= 0, int(item.get("price") or 0)))
                delivered = 0
                for ad in matched:
                    dk = ad_device_key(ad)
                    market_avg = market_cache.get(f"{source}:{dk}") if dk else None
                    if market_avg is None and dk:
                        market_avg = avg_market_price(dk, source=source)
                        market_cache[f"{source}:{dk}"] = market_avg
                    ok, deactivated = await _send_ad(
                        bot, chat_id, ad, market_avg_price=market_avg,
                        include_photos=True, compact=False,
                        country=str(user.get("country") or "by").strip().lower(),
                        is_vip=True,
                    )
                    if ok:
                        delivered += 1
                        # Запоминаем успешную ручную доставку, чтобы обычный poller
                        # не прислал тот же товар повторно на следующем тике.
                        mark_seen(chat_id, str(ad.get("link") or ""), source=source)
                        increment_sent(chat_id)
                    elif deactivated:
                        break
                    # Карточка может сопровождаться дополнительным альбомом фото.
                    await asyncio.sleep(1.05)
                return delivered


async def _send_vip_lifecycle(bot: Bot) -> None:
    """Send 8/4/2/1h reminders once per subscription and one lifetime 50% offer."""
    now = int(time.time())
    active = await asyncio.to_thread(get_vip_expiring_users, now=now, within_seconds=8 * 3600)
    for user in active:
        chat_id = int(user["chat_id"])
        vip_until = int(user["vip_until"])
        remaining = vip_until - now
        for hours in VIP_REMINDER_HOURS:
            boundary = int(hours) * 3600
            if boundary - VIP_REMINDER_WINDOW_SECONDS <= remaining <= boundary:
                event_key = f"reminder_{int(hours)}h"
                claimed = await asyncio.to_thread(claim_vip_lifecycle_event, chat_id, vip_until, event_key)
                if not claimed:
                    continue
                text = (
                    "💎 <b>Твой Kufi VIP ещё активен</b>\n\n"
                    f"До окончания осталось около <b>{hours} ч.</b>\n"
                    "Продли доступ заранее, чтобы сохранить расширенные модели, фотографии и режимы поиска."
                )
                markup = InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="Посмотреть тарифы", callback_data="nav:vip:plans")
                ]]) if ROLLYPAY_ENABLED else None
                sent = False
                try:
                    await bot.send_message(chat_id, text, parse_mode=ParseMode.HTML, reply_markup=markup)
                    sent = True
                except TelegramForbiddenError:
                    await asyncio.to_thread(set_active, chat_id, False)
                    sent = True  # blocked account: do not retry an undeliverable reminder
                except Exception as exc:
                    log_exception(log, "vip reminder failed chat_id=%s hours=%s: %s", chat_id, hours, exc)
                finally:
                    await asyncio.to_thread(complete_vip_lifecycle_event, chat_id, vip_until, event_key, sent=sent)

    if not ROLLYPAY_ENABLED:
        return
    candidates = await asyncio.to_thread(get_expired_vip_offer_candidates, limit=100)
    for user in candidates:
        chat_id = int(user["chat_id"])
        expired_at = int(user["vip_until"])
        claimed = await asyncio.to_thread(claim_vip_discount_offer, chat_id, expired_at)
        if not claimed:
            continue
        discounted_plan = get_vip_plan("month_discount50") or {"usd": 1.5}
        local_price = format_vip_plan_price(
            discounted_plan["usd"], country=str(user.get("country") or "by")
        )
        text = (
            "🎁 <b>Спасибо, что был с Kufi VIP!</b>\n\n"
            "Твой VIP-доступ завершился. Для возвращения доступна персональная скидка <b>50% на 30 дней</b>.\n"
            f"Стоимость по предложению: <b>{local_price}</b>.\n\n"
            "Это одноразовое предложение для аккаунта. Обычный поиск продолжит работать и без VIP."
        )
        markup = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Вернуть VIP со скидкой 50%", callback_data="vip:discount50")
        ]])
        sent = False
        try:
            await bot.send_message(chat_id, text, parse_mode=ParseMode.HTML, reply_markup=markup)
            sent = True
        except TelegramForbiddenError:
            await asyncio.to_thread(set_active, chat_id, False)
            sent = True  # blocked account: do not retry an undeliverable offer
        except Exception as exc:
            log_exception(log, "vip discount offer failed chat_id=%s: %s", chat_id, exc)
        finally:
            await asyncio.to_thread(complete_vip_discount_offer, chat_id, sent=sent)


async def _verify_saved_favorites(bot: Bot) -> None:
    """Remove a Kufar favorite only after two explicit unavailable responses."""
    now = int(time.time())
    rows = await asyncio.to_thread(
        get_favorites_to_verify,
        older_than=now - FAVORITE_VERIFY_INTERVAL_SECONDS,
        limit=FAVORITE_VERIFY_BATCH_SIZE,
    )
    targets = [row for row in rows if row.get("source") == SOURCE_KUFAR]
    if not targets:
        return
    timeout = aiohttp.ClientTimeout(total=15, connect=8)
    async with aiohttp.ClientSession(headers=DEFAULT_HEADERS, timeout=timeout) as session:
        semaphore = asyncio.Semaphore(3)

        async def verify(row: dict) -> tuple[dict, bool | None]:
            async with semaphore:
                result = await check_listing_availability(session, row["link"])
                return row, result

        results = await asyncio.gather(*(verify(row) for row in targets), return_exceptions=True)
    for item in results:
        if isinstance(item, Exception):
            log.warning("favorite verification failed: %s", item)
            continue
        row, availability = item
        removed = await asyncio.to_thread(
            record_favorite_availability,
            row["source"], row["link"], available=availability,
        )
        for entry in removed:
            chat_id = int(entry["chat_id"])
            title = escape(str(entry.get("title") or "Объявление")[:120])
            try:
                await bot.send_message(
                    chat_id,
                    f"🧹 <b>Избранное обновлено</b>\n\nОбъявление «{title}» больше недоступно на Kufar и удалено из избранного. Это не обязательно означает, что оно продано.",
                    parse_mode=ParseMode.HTML,
                )
            except TelegramForbiddenError:
                await asyncio.to_thread(set_active, chat_id, False)
            except Exception as exc:
                log_exception(log, "favorite removal notice failed chat_id=%s: %s", chat_id, exc)

async def poller(bot: Bot) -> None:
    # Тяжёлые операции (expire/prune) не обязательно делать каждый цикл.
    # Это снижает нагрузку на SQLite при большом количестве пользователей.
    last_expire_at = 0.0
    last_lifecycle_at = 0.0
    last_prune_at = 0.0
    last_favorite_verify_at = 0.0
    lifecycle_every_s = max(60.0, CHECK_INTERVAL)
    expire_every_s = max(60.0, CHECK_INTERVAL)
    prune_every_s = max(600.0, CHECK_INTERVAL * 10)

    while True:
        users: list[dict] = []
        try:
            now = time.time()
            if now - last_expire_at >= expire_every_s:
                expired = await asyncio.to_thread(expire_all_vip)
                last_expire_at = now
                if expired and not ROLLYPAY_ENABLED:
                    await _notify_vip_expired(bot, expired)

            if now - last_lifecycle_at >= lifecycle_every_s:
                try:
                    await _send_vip_lifecycle(bot)
                except Exception:
                    log_exception(log, "VIP lifecycle processing failed")
                finally:
                    last_lifecycle_at = now

            if now - last_favorite_verify_at >= FAVORITE_VERIFY_INTERVAL_SECONDS:
                try:
                    await _verify_saved_favorites(bot)
                except Exception:
                    log_exception(log, "favorite verification pass failed")
                last_favorite_verify_at = now

            if now - last_prune_at >= prune_every_s:
                pruned = await asyncio.to_thread(prune_price_tables)
                if pruned[0] or pruned[1]:
                    log.debug(
                        "price tables pruned market=%s sent=%s", pruned[0], pruned[1]
                    )
                seen_pruned = await asyncio.to_thread(prune_seen_ads)
                if seen_pruned:
                    log.debug("seen_ads pruned deleted=%s", seen_pruned)
                stale = await asyncio.to_thread(prune_unknown_market_prices)
                if stale:
                    log.debug("market_prices unknown models deleted=%s", stale)
                await asyncio.to_thread(checkpoint_wal)
                last_prune_at = now

            users_load_started = time.perf_counter()
            users = await asyncio.to_thread(get_active_users, expire_vip=False)
            users_load_seconds = time.perf_counter() - users_load_started
            now = time.time()
            due_by_source = _due_users_by_source(users, now)
            kufar_due = due_by_source[SOURCE_KUFAR]
            avito_due = due_by_source[SOURCE_AVITO]
            log.info(
                "poll users active=%d load_s=%.3f kufar_due=%d avito_due=%d",
                len(users),
                users_load_seconds,
                len(kufar_due),
                len(avito_due),
            )

            if not (kufar_due or avito_due):
                log.debug("poll skip — no due subscribers")
            else:
                for source, source_due in due_by_source.items():
                    if not source_due:
                        continue
                    try:
                        await _dispatch_due(bot, source_due, source=source)
                    except Exception:
                        failures = _source_failures.get(source, 0) + 1
                        _source_failures[source] = failures
                        delay = min(30.0 * (2 ** (failures - 1)), 300.0)
                        _source_retry_after[source] = time.time() + delay
                        log_exception(
                            log,
                            "poll %s dispatch failed; retry in %.0fs",
                            source,
                            delay,
                        )
                    else:
                        _source_failures.pop(source, None)
                        _source_retry_after.pop(source, None)
        except Exception:
            log_exception(log, "poll cycle failed")

        await asyncio.sleep(_poll_sleep_seconds(users, time.time()))
