"""Меню: главная, цена, память, VIP, пауза, промокод."""
import asyncio
import logging
import time
from html import escape

from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from avito_catalog import AVITO_QUICK_CITIES
from currency_display import format_triple_price
from config import (
    AVITO_ENABLED,
    AVITO_PROVIDER_CONFIGURED,
    DEFAULT_MEMORY_VOLUMES,
    PRICE_DATA_RETENTION_DAYS,
    ROLLYPAY_ENABLED,
    VIP_TRIAL_DAYS,
    format_price_for_country,
    format_price_for_user,
    get_vip_plan,
    MAX_PRICE_PRESETS,
    MAX_PRICE_PRESETS_RUB,
    MEMORY_VOLUME_OPTIONS,
)
from kufar_catalog import QUICK_RGN_BUTTONS
from kufar_geo import search_places as kufar_search_places
from avito_geo import place_to_option, search_places as avito_search_places
from product_catalog import is_phones_category, model_label
from filters import ad_device_key
from db import (
    get_user,
    claim_vip_trial,
    get_vip_discount_offer_sent_at,
    get_pending_discount_payment,
    get_vip_payment_by_order,
    get_ad_snapshot,
    add_favorite,
    remove_favorite,
    get_favorites,
    count_favorites,
    market_price_stats,
    redeem_promo_code,
    set_active,
    set_vip,
    update_avito_geo,
    update_city,
    update_country,
    update_geo,
    update_max_price,
    update_memory_volumes,
    update_vip_feed_mode,
    update_condition_filter,
)
from marketplace.types import COUNTRY_BY, COUNTRY_RU, FLAG_BY, FLAG_RU, normalize_country
from bot_ui import (
    help_text,
    avito_city_keyboard,
    avito_city_pick_keyboard,
    avito_city_screen_text,
    avito_city_typed_prompt_text,
    back_keyboard,
    back_row,
    settings_back_row,
    settings_keyboard,
    settings_screen_text,
    location_keyboard,
    location_screen_text,
    city_keyboard,
    city_pick_keyboard,
    city_screen_text,
    city_typed_prompt_text,
    country_keyboard,
    country_screen_text,
    custom_price_prompt_text,
    help_keyboard,
    home_keyboard,
    home_text,
    memory_keyboard,
    memory_screen_text,
    price_screen_text,
    promo_back_keyboard,
    promo_prompt_text,
    vip_keyboard,
    vip_pay_keyboard,
    vip_pay_text,
    vip_plans_keyboard,
    vip_plans_text,
    vip_text,
    user_source_label,
)
from handlers.goods_ui import (
    _goods_categories_keyboard,
    _goods_categories_text,
    _goods_mobile_brands_text,
    _goods_mobile_brands_keyboard,
)
from handlers.admin import admin_home_text, admin_main_keyboard
from poller import load_user_ads_now
from handlers.helpers import (
    actor_user_id,
    is_admin,
    is_vip_user,
    load_user_from_message,
    flush_screen,
    require_user_cb,
    safe_cb_answer,
    safe_edit_message,
    sync_username_from_callback,
)
from handlers.states import CityInputState, CustomPriceState, PromoCodeState
from logging_setup import log_exception
from payments.fulfillment import check_and_fulfill_payment, start_vip_checkout
from payments.rollypay import RollyPayError

log = logging.getLogger(__name__)
router = Router()


@router.callback_query(F.data == "vip:trial")
async def on_vip_trial(cb: CallbackQuery) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    chat_id = cb.message.chat.id
    granted_until = await asyncio.to_thread(claim_vip_trial, chat_id, days=VIP_TRIAL_DAYS)
    if granted_until is None:
        await cb.answer("Пробный VIP уже использован или подписка активна", show_alert=True)
        fresh = get_user(chat_id) or user
        await flush_screen(cb, vip_text(fresh), reply_markup=vip_keyboard(fresh))
        return
    fresh = get_user(chat_id) or user
    await flush_screen(
        cb,
        vip_text(fresh),
        reply_markup=vip_keyboard(fresh),
        notice="🎁 VIP активирован на 24 часа",
    )


@router.callback_query(lambda c: (c.data or "").startswith("vip:buy:"))
async def on_vip_buy(cb: CallbackQuery) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    if not ROLLYPAY_ENABLED:
        await cb.answer("Оплата временно недоступна", show_alert=True)
        return
    plan_id = (cb.data or "").split(":")[-1]
    if get_vip_plan(plan_id) is None:
        await cb.answer("Неизвестный тариф", show_alert=True)
        return
    chat_id = cb.message.chat.id
    if plan_id == "month_discount50" and get_vip_discount_offer_sent_at(chat_id) <= 0:
        await cb.answer("Персональная скидка недоступна", show_alert=True)
        return
    try:
        row = await start_vip_checkout(chat_id, plan_id)
    except RollyPayError as exc:
        log.warning("vip checkout failed chat_id=%s: %s", chat_id, exc)
        await cb.answer("Не удалось создать оплату. Попробуйте позже.", show_alert=True)
        return
    except Exception:
        log_exception(log, "vip checkout error chat_id=%s", chat_id)
        await cb.answer("Ошибка оплаты. Попробуйте позже.", show_alert=True)
        return
    await flush_screen(
        cb,
        vip_pay_text(row, user),
        reply_markup=vip_pay_keyboard(row),
        notice="Счёт создан",
    )


@router.callback_query(F.data == "vip:discount50")
async def on_vip_discount50(cb: CallbackQuery) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    chat_id = cb.message.chat.id
    user = get_user(chat_id) or user
    if user.get("role") == "vip" and int(user.get("vip_until") or 0) > int(time.time()):
        await cb.answer("VIP уже активен", show_alert=True)
        return
    if get_vip_discount_offer_sent_at(chat_id) <= 0:
        await cb.answer("Это предложение уже недоступно", show_alert=True)
        return
    if not ROLLYPAY_ENABLED:
        await flush_screen(cb, vip_text(user), reply_markup=vip_keyboard(user))
        return
    pending = get_pending_discount_payment(chat_id)
    if pending is None:
        try:
            pending = await start_vip_checkout(chat_id, "month_discount50")
        except RollyPayError as exc:
            log.warning("discount checkout failed chat_id=%s: %s", chat_id, exc)
            await cb.answer("Не удалось создать оплату. Попробуйте позже.", show_alert=True)
            return
        except Exception:
            log_exception(log, "discount checkout error chat_id=%s", chat_id)
            await cb.answer("Ошибка оплаты. Попробуйте позже.", show_alert=True)
            return
    await flush_screen(
        cb,
        vip_pay_text(pending, user),
        reply_markup=vip_pay_keyboard(pending),
        notice="Персональная скидка 50% применена",
    )


@router.callback_query(lambda c: (c.data or "").startswith("vip:check:"))
async def on_vip_check(cb: CallbackQuery) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    if not ROLLYPAY_ENABLED:
        await cb.answer("Оплата временно недоступна", show_alert=True)
        return
    order_id = (cb.data or "")[len("vip:check:") :]
    row = get_vip_payment_by_order(order_id)
    if row is None or int(row.get("chat_id") or 0) != cb.message.chat.id:
        await cb.answer("Счёт не найден", show_alert=True)
        return
    if row.get("status") == "paid":
        user = get_user(cb.message.chat.id) or user
        await flush_screen(
            cb,
            vip_text(user),
            reply_markup=vip_keyboard(user),
            notice="VIP уже активен",
        )
        return
    try:
        granted = await check_and_fulfill_payment(
            order_id, bot=cb.bot
        )
    except RollyPayError:
        await cb.answer("Не удалось проверить оплату", show_alert=True)
        return
    except Exception:
        log_exception(log, "vip check error order=%s", order_id)
        await cb.answer("Ошибка проверки", show_alert=True)
        return
    if granted:
        user = get_user(cb.message.chat.id) or user
        await flush_screen(
            cb,
            vip_text(user),
            reply_markup=vip_keyboard(user),
            notice="VIP активирован",
        )
        return
    await cb.answer("Оплата ещё не поступила", show_alert=True)

def _price_presets_for_user(user: dict | None) -> tuple[int, ...]:
    if normalize_country((user or {}).get("country")) == COUNTRY_RU:
        return MAX_PRICE_PRESETS_RUB
    return MAX_PRICE_PRESETS


def price_presets_keyboard(user: dict | None, *, onboarding: bool = False) -> InlineKeyboardMarkup:
    cur = user.get("max_price") if user else None
    country = normalize_country((user or {}).get("country"))
    source = (user or {}).get("primary_source")
    presets = _price_presets_for_user(user)
    row: list[InlineKeyboardButton] = []
    rows: list[list[InlineKeyboardButton]] = []
    for p in presets:
        short = format_price_for_country(p, country, primary_source=source)
        label = f"✅ {short}" if cur is not None and int(cur) == int(p) else short
        row.append(InlineKeyboardButton(text=label, callback_data=f"nav:set:{p}"))
        if len(row) >= 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    if is_vip_user(user):
        rows.append([InlineKeyboardButton(text="🎯 Своя цена", callback_data="nav:price:custom")])
    condition = str((user or {}).get("condition_filter") or "any")
    labels = (("any", "Любое"), ("good", "Хорошее+"), ("new", "Только новое"))
    rows.append([InlineKeyboardButton(text=(f"Состояние: {label}" + (" ✓" if condition == value else "")), callback_data=f"nav:condition:{value}") for value, label in labels])
    rows.append(back_row() if onboarding else settings_back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(lambda c: (c.data or "").startswith("mem:t:"))
async def on_memory_toggle(cb: CallbackQuery) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    chat_id = cb.message.chat.id
    vol = (cb.data or "")[6:]
    if vol not in MEMORY_VOLUME_OPTIONS:
        await cb.answer("Неизвестный объём", show_alert=True)
        return

    current = list(user.get("memory_volumes") or DEFAULT_MEMORY_VOLUMES)
    selected = set(current)
    if is_vip_user(user):
        if vol in selected:
            if len(selected) <= 1:
                await cb.answer("Нельзя снять последний объём (минимум 64 GB)", show_alert=True)
                return
            selected.remove(vol)
        else:
            selected.add(vol)
        new_vols = [v for v in MEMORY_VOLUME_OPTIONS if v in selected]
    else:
        new_vols = [vol]

    user["memory_volumes"] = update_memory_volumes(chat_id, new_vols)
    await flush_screen(
        cb,
        memory_screen_text(user),
        reply_markup=memory_keyboard(user),
        notice="💾 Сохранено",
    )


@router.callback_query(lambda c: (c.data or "").startswith("city:rgn:"))
async def on_city_region(cb: CallbackQuery, state: FSMContext) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    chat_id = cb.message.chat.id
    raw = (cb.data or "")[9:]
    if not raw.isdigit():
        await cb.answer("Неизвестный регион", show_alert=True)
        return
    rgn = int(raw)
    label = next((lbl for rg, lbl in QUICK_RGN_BUTTONS if rg == rgn), "")
    if not label:
        await cb.answer("Неизвестный регион", show_alert=True)
        return
    fsm_data = await state.get_data()
    onboarding = bool(fsm_data.get("onboarding"))
    await state.clear()
    if onboarding:
        await state.update_data(onboarding=True)
    geo = update_geo(chat_id, rgn, None, label)
    user.update(geo)
    if onboarding:
        await _continue_onboarding_callback(cb, "<b>Шаг 3 из 4 · Модели</b>\nВыбери несколько моделей. Список компактный: видны только счётчик и выбранные первые позиции.", _goods_mobile_brands_keyboard(user), _goods_mobile_brands_text(user))
    else:
        await flush_screen(
            cb,
            location_screen_text(user),
            reply_markup=location_keyboard(),
            notice="📍 Сохранено",
        )


@router.callback_query(lambda c: (c.data or "").startswith("city:pick:"))
async def on_city_pick(cb: CallbackQuery, state: FSMContext) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    chat_id = cb.message.chat.id
    raw = (cb.data or "")[10:]
    if not raw.isdigit():
        await cb.answer("Неизвестный вариант", show_alert=True)
        return
    idx = int(raw)
    data = await state.get_data()
    options = data.get("city_options") or []
    if idx < 0 or idx >= len(options):
        await cb.answer("Список устарел — введите город снова", show_alert=True)
        return
    opt = options[idx]
    geo = update_geo(
        chat_id,
        int(opt["rgn"]),
        int(opt["ar"]),
        str(opt.get("label") or ""),
    )
    user.update(geo)
    fsm_data = await state.get_data()
    onboarding = bool(fsm_data.get("onboarding"))
    await state.clear()
    if onboarding:
        await state.update_data(onboarding=True)
        await _continue_onboarding_callback(cb, "<b>Шаг 3 из 4 · Модели</b>\nВыбери несколько моделей.", _goods_mobile_brands_keyboard(user), _goods_mobile_brands_text(user))
    else:
        await flush_screen(
            cb,
            location_screen_text(user),
            reply_markup=location_keyboard(),
            notice=f"📍 {geo['city_label']}",
        )


@router.callback_query(lambda c: (c.data or "").startswith("city:t:"))
async def on_city_select(cb: CallbackQuery) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    chat_id = cb.message.chat.id
    slug = (cb.data or "")[7:]
    from kufar_catalog import CITY_RGN

    if slug not in CITY_RGN:
        await cb.answer("Неизвестный город", show_alert=True)
        return

    user["city"] = update_city(chat_id, slug)
    await flush_screen(
        cb,
        location_screen_text(user),
        reply_markup=location_keyboard(),
        notice="📍 Сохранено",
    )


async def _continue_onboarding_callback(
    cb: CallbackQuery,
    text: str,
    markup: InlineKeyboardMarkup,
    fallback_text: str | None = None,
) -> None:
    """Переходит со стартовой фотокарточки на обычные экраны настройки."""
    message = cb.message
    if message is None:
        return
    body = text + (f"\n\n{fallback_text}" if fallback_text else "")
    try:
        await message.edit_text(body, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        try:
            await message.delete()
        except Exception:
            pass
        await message.answer(body, reply_markup=markup, parse_mode=ParseMode.HTML)


@router.callback_query(lambda c: (c.data or "").startswith("country:"))
async def on_country(cb: CallbackQuery, state: FSMContext) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    chat_id = cb.message.chat.id
    data = cb.data or ""

    if data in ("country:coming:kz", "country:coming:ua"):
        country_name = "Казахстан" if data.endswith(":kz") else "Украина"
        await cb.answer(f"{country_name}: подключение источника ещё не готово", show_alert=True)
        return

    if data == "country:by":
        fsm_data = await state.get_data()
        onboarding = bool(fsm_data.get("onboarding"))
        await state.clear()
        if onboarding:
            await state.update_data(onboarding=True)
        geo = update_country(chat_id, COUNTRY_BY)
        user["country"] = geo["country"]
        user["primary_source"] = geo["primary_source"]
        if geo.get("max_price") is not None:
            user["max_price"] = geo["max_price"]
        uid = cb.from_user.id if cb.from_user else 0
        if onboarding:
            await _continue_onboarding_callback(cb, "<b>Шаг 2 из 4 · Город</b>\nВыбери область или введи город.", city_keyboard(user, onboarding=True))
        else:
            await flush_screen(
                cb,
                location_screen_text(user),
                reply_markup=location_keyboard(),
                notice=f"{FLAG_BY} Беларусь · Kufar",
            )
        return

    if data == "country:ru":
        if not AVITO_ENABLED or not AVITO_PROVIDER_CONFIGURED:
            await cb.answer("Россия пока недоступна: сначала подключите разрешённый источник объявлений Avito.", show_alert=True)
            return
        fsm_data = await state.get_data()
        onboarding = bool(fsm_data.get("onboarding"))
        await state.clear()
        if onboarding:
            await state.update_data(onboarding=True)
        geo = update_country(chat_id, COUNTRY_RU)
        user["country"] = geo["country"]
        user["primary_source"] = geo["primary_source"]
        if geo.get("max_price") is not None:
            user["max_price"] = geo["max_price"]
        uid = cb.from_user.id if cb.from_user else 0
        notice = f"{FLAG_RU} Россия · Avito"
        if geo.get("max_price") is not None:
            notice += f" · {format_price_for_user(user['max_price'], user)}"
        if not user.get("avito_city_id"):
            await flush_screen(
                cb,
                avito_city_screen_text(user),
                reply_markup=avito_city_keyboard(user, onboarding=onboarding),
                notice=notice,
            )
            return
        await flush_screen(
            cb,
            location_screen_text(user),
            reply_markup=location_keyboard(),
            notice=notice,
        )
        return

    await cb.answer()


@router.callback_query(lambda c: (c.data or "").startswith("avito:"))
async def on_avito_city(cb: CallbackQuery, state: FSMContext) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    chat_id = cb.message.chat.id
    data = cb.data or ""
    fsm_data = await state.get_data()
    onboarding = bool(fsm_data.get("onboarding"))

    if data == "avito:city:typed":
        back_callback = "nav:home" if onboarding else "nav:city"
        await state.set_state(CityInputState.waiting_text)
        await state.update_data(avito_city=True)
        await flush_screen(
            cb,
            avito_city_typed_prompt_text(),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data=back_callback)]]),
        )
        return

    if data.startswith("avito:quick:"):
        raw_idx = data[12:]
        if not raw_idx.isdigit() or int(raw_idx) >= len(AVITO_QUICK_CITIES):
            await cb.answer("Неизвестный город", show_alert=True)
            return
        label, region_id, city_id = AVITO_QUICK_CITIES[int(raw_idx)]
        geo = update_avito_geo(chat_id, region_id, city_id, label)
        user.update(geo)
        await state.clear()
        if onboarding:
            await _continue_onboarding_callback(cb, "<b>Шаг 3 из 4 · Модели</b>\nВыбери модели для поиска.", _goods_mobile_brands_keyboard(user), _goods_mobile_brands_text(user))
        else:
            await flush_screen(
                cb,
                location_screen_text(user),
                reply_markup=location_keyboard(),
                notice=f"📍 {label}",
            )
        return

    if data.startswith("avito:pick:"):
        raw = data[11:]
        if not raw.isdigit():
            await cb.answer("Неизвестный вариант", show_alert=True)
            return
        idx = int(raw)
        fsm_data = await state.get_data()
        options = fsm_data.get("avito_city_options") or []
        if idx < 0 or idx >= len(options):
            await cb.answer("Список устарел — введите город снова", show_alert=True)
            return
        opt = options[idx]
        geo = update_avito_geo(
            chat_id,
            str(opt.get("region_id") or ""),
            str(opt.get("city_id") or ""),
            str(opt.get("label") or ""),
        )
        user.update(geo)
        onboarding = bool(fsm_data.get("onboarding"))
        await state.clear()
        if onboarding:
            await state.update_data(onboarding=True)
            await _continue_onboarding_callback(cb, "<b>Шаг 3 из 4 · Модели</b>\nВыбери модели для поиска.", _goods_mobile_brands_keyboard(user), _goods_mobile_brands_text(user))
        else:
            await flush_screen(
                cb,
                location_screen_text(user),
                reply_markup=location_keyboard(),
                notice=f"📍 {geo['avito_city_label']}",
            )
        return

    await cb.answer()


ANALYTICS_PAGE_SIZE = 4


def _analytics_screen(user: dict, page: int = 0) -> tuple[str, InlineKeyboardMarkup]:
    """Постраничная аналитика: медиана, диапазон и качество выборки."""
    keywords = list(user.get("keywords") or [])
    source = user.get("primary_source") or "kufar"
    if not keywords:
        return (
            "📊 <b>Аналитика цен</b>\n\n"
            "<i>Сначала добавь модели в настройках поиска — здесь появится статистика по ним.</i>",
            back_keyboard(),
        )

    total_pages = max(1, (len(keywords) + ANALYTICS_PAGE_SIZE - 1) // ANALYTICS_PAGE_SIZE)
    page = max(0, min(int(page), total_pages - 1))
    start = page * ANALYTICS_PAGE_SIZE
    current = keywords[start : start + ANALYTICS_PAGE_SIZE]
    country = str(user.get("country") or "by").strip().lower()
    max_price = int(user.get("max_price") or 0)

    lines = [
        "📊 <b>Аналитика цен</b>",
        f"<i>{user_source_label(user)} · период {PRICE_DATA_RETENTION_DAYS} дней</i>",
        "┈┈┈┈┈┈┈┈┈┈",
        f"Модели <b>{start + 1}–{start + len(current)}</b> из <b>{len(keywords)}</b>",
        "",
        "<i>Ориентир — медиана цен объявлений за выбранный период. Крайне низкие и завышенные значения отсекаются; это не гарантия фактической цены продажи.</i>",
        "",
    ]

    for index, keyword in enumerate(current):
        device = ad_device_key({"title": keyword})
        if not device:
            continue
        stats = market_price_stats(device, source=source)
        lines.append(f"📱 <b>{escape(model_label(keyword))}</b>")
        raw_count = int(stats.get("count") or 0)
        count = int(stats.get("usable_count") or 0)
        if count < 5:
            lines.extend([
                f"⏳ Пока мало надёжных данных: <b>{raw_count}</b> объявл.",
                "Для надёжного ценового ориентира нужно минимум 5 объявлений после очистки выбросов.",
                "",
            ])
            continue

        minimum = int(stats["min"])
        median = int(stats["median"])
        maximum = int(stats["max"])
        outliers = int(stats.get("outlier_count") or 0)
        fmt = lambda value: format_triple_price(value, country=country)
        span = max(0, maximum - minimum)
        marker = 4 if span == 0 else max(0, min(8, round((median - minimum) / span * 8)))
        bar = "━" * marker + "●" + "━" * (8 - marker)
        confidence = (
            "хорошая выборка" if count >= 15
            else "уверенная оценка" if count >= 7
            else "предварительная оценка"
        )
        lines.extend([
            f"💰 Типичная цена: <b>{fmt(median)}</b>",
            f"<code>{bar}</code>",
            f"Обычный диапазон: {fmt(minimum)} — {fmt(maximum)}",
            f"📦 <b>{count}</b> объявл. · {confidence}",
        ])
        if outliers:
            lines.append(f"🧹 Исключено аномальных цен: {outliers}")
        if max_price > 0 and median > 0:
            delta = round((max_price - median) / median * 100)
            if delta < 0:
                lines.append(f"🎯 Бюджет на <b>{abs(delta)}%</b> ниже типичной цены")
            else:
                lines.append(f"✅ Бюджет выше медианы на <b>{delta}%</b>")
        lines.append("")

    if page + 1 < total_pages:
        lines.append("<i>Переключай страницы, чтобы посмотреть остальные модели.</i>")
    keyboard: list[list[InlineKeyboardButton]] = []
    page_row: list[InlineKeyboardButton] = []
    if page > 0:
        page_row.append(InlineKeyboardButton(text="⬅️", callback_data=f"nav:analytics:page:{page - 1}"))
    if total_pages > 1:
        page_row.append(InlineKeyboardButton(text=f"{page + 1}/{total_pages}", callback_data="nav:analytics:page:0"))
    if page + 1 < total_pages:
        page_row.append(InlineKeyboardButton(text="➡️", callback_data=f"nav:analytics:page:{page + 1}"))
    if page_row:
        keyboard.append(page_row)
    keyboard.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="nav:home")])
    return "\n".join(lines).strip(), InlineKeyboardMarkup(inline_keyboard=keyboard)

def _favorites_screen(chat_id: int, page: int = 0) -> tuple[str, InlineKeyboardMarkup]:
    page_size = 8
    total = count_favorites(chat_id)
    page = max(0, int(page))
    rows = get_favorites(chat_id, limit=page_size, offset=page * page_size)
    if not rows:
        return (
            "⭐ <b>Избранное</b>\n"
            "<i>Здесь собраны объявления, за которыми ты хочешь следить.</i>\n\n"
            "Открой любую карточку и нажми «В избранное» — Kufi сохранит её и будет проверять изменения цены.",
            InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🏠 Главное меню", callback_data="nav:home")]]),
        )
    lines = [
        "⭐ <b>Избранное</b>",
        f"<i>Сохранено объявлений: {total}</i>",
        "┈┈┈┈┈┈┈┈┈┈",
        "",
    ]
    keyboard: list[list[InlineKeyboardButton]] = []
    for item in rows:
        payload = item.get("payload") or {}
        title = str(item.get("title") or payload.get("title") or "Объявление")[:52]
        price = item.get("price")
        price_text = format_price_for_country(price, payload.get("country"), primary_source=item.get("source")) if price else "цена не указана"
        lines.append(f"<b>{escape(title)}</b>\n💰 {escape(str(price_text))}")
        link = str(item.get("link") or "")
        if link.startswith(("https://", "http://")):
            keyboard.append([
                InlineKeyboardButton(text="↗ Открыть", url=link),
                InlineKeyboardButton(text="Убрать", callback_data=f"fav:r:{item['favorite_id']}"),
            ])
        lines.append("")
    nav_row: list[InlineKeyboardButton] = []
    if page > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️", callback_data=f"fav:page:{page-1}"))
    if (page + 1) * page_size < total:
        nav_row.append(InlineKeyboardButton(text="➡️", callback_data=f"fav:page:{page+1}"))
    if nav_row:
        keyboard.append(nav_row)
    keyboard.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="nav:home")])
    return "\n".join(lines).strip(), InlineKeyboardMarkup(inline_keyboard=keyboard)

def _ad_favorite_keyboard(item_id: str, *, saved: bool, is_vip: bool) -> InlineKeyboardMarkup:
    action = "r" if saved else "a"
    label = "⭐ В избранном · убрать" if saved else "☆ В избранное"
    rows = [[InlineKeyboardButton(text=label, callback_data=f"fav:{action}:{item_id}")]]
    if not is_vip:
        upgrade = "nav:vip:plans" if ROLLYPAY_ENABLED else "nav:vip"
        rows.append([InlineKeyboardButton(text="💎 Подробнее с VIP", callback_data=upgrade)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def on_favorite_callback(cb: CallbackQuery) -> None:
    if cb.message is None:
        await cb.answer()
        return
    user = await require_user_cb(cb)
    if user is None:
        return
    chat_id = cb.message.chat.id
    parts = (cb.data or "").split(":", 2)
    if len(parts) != 3:
        await cb.answer("Неизвестное действие", show_alert=True)
        return
    action, item_id = parts[1], parts[2]
    try:
        if action == "a":
            ad = get_ad_snapshot(chat_id, item_id)
            if not ad:
                await cb.answer("Карточка устарела. Повторите поиск.", show_alert=True)
                return
            created = add_favorite(chat_id, ad)
            await cb.answer("Добавлено в избранное ⭐" if created else "Уже в избранном")
            try:
                await cb.message.edit_reply_markup(
                    reply_markup=_ad_favorite_keyboard(
                        item_id, saved=True, is_vip=user.get("role") == "vip"
                    )
                )
            except Exception:
                pass
            return
        if action == "r":
            removed = remove_favorite(chat_id, item_id)
            await cb.answer("Удалено из избранного" if removed else "Уже удалено")
            try:
                if "Избранное" in (cb.message.text or cb.message.caption or ""):
                    text, markup = _favorites_screen(chat_id, 0)
                    await cb.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
                else:
                    await cb.message.edit_reply_markup(
                        reply_markup=_ad_favorite_keyboard(
                            item_id, saved=False, is_vip=user.get("role") == "vip"
                        )
                    )
            except Exception:
                pass
            return
        if action == "page" and item_id.isdigit():
            text, markup = _favorites_screen(chat_id, int(item_id))
            await safe_edit_message(cb, text, reply_markup=markup)
            await cb.answer()
            return
    except Exception:
        log_exception(log, "favorite callback failed chat_id=%s", chat_id)
        await cb.answer("Не удалось обновить избранное", show_alert=True)
        return
    await cb.answer("Неизвестное действие", show_alert=True)


@router.callback_query(lambda c: (c.data or "").startswith("nav:"))
async def on_nav_callback(cb: CallbackQuery, state: FSMContext) -> None:
    if cb.message is None:
        await cb.answer()
        return
    chat_id = cb.message.chat.id
    uid = cb.from_user.id if cb.from_user else 0
    data = (cb.data or "").strip()
    parts = data.split(":")

    user = get_user(chat_id)
    if user is not None:
        sync_username_from_callback(user, cb)
    user_is_admin = is_admin(uid)

    try:
        if data == "nav:home":
            await state.clear()
            if user is None:
                await cb.answer()
                await safe_edit_message(
                    cb,
                    "Сначала нажмите <code>/start</code>.",
                    reply_markup=None,
                )
                return
            await flush_screen(
                cb,
                home_text(user, is_new=False),
                reply_markup=home_keyboard(is_admin=user_is_admin, user=user),
            )
            return

        if user is None:
            await cb.answer("Сначала /start", show_alert=True)
            return

        if data == "nav:settings":
            await state.clear()
            await flush_screen(
                cb,
                settings_screen_text(user),
                reply_markup=settings_keyboard(user),
            )
            return

        if data == "nav:location":
            await state.clear()
            await flush_screen(
                cb,
                location_screen_text(user),
                reply_markup=location_keyboard(),
            )
            return

        if data == "nav:load_ads":
            if not is_vip_user(user):
                await cb.answer("Полная загрузка всех объявлений доступна только VIP ⭐", show_alert=True)
                return
            if not (user.get("keywords") or []):
                await cb.answer(
                    "Сначала выберите модели: «Настройки поиска» → «Товары».",
                    show_alert=True,
                )
                return
            if normalize_country(user.get("country")) == COUNTRY_RU:
                if not AVITO_ENABLED:
                    await cb.answer("Avito сейчас отключён.", show_alert=True)
                    return
                if not AVITO_PROVIDER_CONFIGURED:
                    await cb.answer(
                        "Источник Avito не подключён. Администратору нужно настроить разрешённый API или партнёрский фид.",
                        show_alert=True,
                    )
                    return
                if not user.get("avito_city_id"):
                    await cb.answer("Сначала выберите город Avito.", show_alert=True)
                    return
            elif user.get("country") is None:
                await cb.answer("Сначала выберите страну.", show_alert=True)
                return

            await cb.answer("Загрузка объявлений запущена")
            status_message = await cb.message.answer(
                "🔎 <b>Проверяю рынок</b>\n"
                "┈┈┈┈┈┈┈┈┈┈\n"
                "<i>Ищу объявления по твоим текущим фильтрам…</i>",
                parse_mode=ParseMode.HTML
            )
            try:
                sent_count = await load_user_ads_now(cb.bot, user)
                if sent_count:
                    result_text = (
                        "✅ <b>Проверка завершена</b>\n"
                        "┈┈┈┈┈┈┈┈┈┈\n"
                        f"Найдено и отправлено: <b>{sent_count}</b> объявл."
                    )
                else:
                    result_text = (
                        "🔎 <b>Проверка завершена</b>\n"
                        "┈┈┈┈┈┈┈┈┈┈\n"
                        "Подходящих активных объявлений сейчас не найдено.\n"
                        "<i>Автоматический поиск продолжает работать отдельно.</i>"
                    )
                await status_message.edit_text(result_text, parse_mode=ParseMode.HTML)
            except ValueError as exc:
                await status_message.edit_text(
                    f"⚠️ <b>Не удалось выполнить проверку</b>\n\n{escape(str(exc))}",
                    parse_mode=ParseMode.HTML,
                )
            except Exception:
                log_exception(log, "manual load failed chat_id=%s", chat_id)
                await status_message.edit_text(
                    "⚠️ <b>Не удалось загрузить объявления</b>\n\n"
                    "Попробуй ещё раз немного позже. Подробности записаны в журнал.",
                    parse_mode=ParseMode.HTML,
                )
            return

        if data == "nav:resume":
            if user.get("active"):
                await cb.answer("Уведомления уже включены")
                return
            if not (user.get("keywords") or []):
                await cb.answer(
                    "Сначала выберите модели: «Настройки поиска» → «Товары».",
                    show_alert=True,
                )
                return
            if normalize_country(user.get("country")) == COUNTRY_RU and not AVITO_PROVIDER_CONFIGURED:
                await cb.answer(
                    "Источник Avito не подключён администратором.",
                    show_alert=True,
                )
                return
            if normalize_country(user.get("country")) == COUNTRY_RU and not (
                user.get("avito_city_id")
            ):
                await cb.answer(
                    "Сначала выберите город: «Настройки поиска» → «Местоположение».",
                    show_alert=True,
                )
                return
            set_active(chat_id, True)
            log.debug("resume chat_id=%s", chat_id)
            user["active"] = True
            await flush_screen(
                cb,
                home_text(user, is_new=False),
                reply_markup=home_keyboard(is_admin=user_is_admin, user=user),
                notice="🔔 Уведомления включены",
            )
            return

        if data in (
            "nav:vipf:bm",
            "nav:vipf:ex",
            "nav:vipf:ideal",
            "nav:vipf:negotiable",
        ):
            if user.get("role") != "vip":
                await cb.answer("Только для VIP", show_alert=True)
                return
            cur = user.get("vip_feed_mode") or "normal"
            if data == "nav:vipf:bm":
                new_mode = "normal" if cur == "below_market" else "below_market"
            elif data == "nav:vipf:ex":
                new_mode = "normal" if cur == "exchange" else "exchange"
            elif data == "nav:vipf:ideal":
                new_mode = "normal" if cur == "ideal" else "ideal"
            else:
                new_mode = "normal" if cur == "negotiable" else "negotiable"
            update_vip_feed_mode(chat_id, new_mode)
            user["vip_feed_mode"] = new_mode
            hint = (
                "🔥 Поток «ниже рынка»"
                if new_mode == "below_market"
                else (
                    "🔄 Поток «обмен»"
                    if new_mode == "exchange"
                    else (
                        "✨ Поток «идеальные»"
                        if new_mode == "ideal"
                        else (
                            "🤝 Поток «договорная цена»"
                            if new_mode == "negotiable"
                            else "📬 Обычная рассылка"
                        )
                    )
                )
            )
            await flush_screen(
                cb,
                vip_text(user),
                reply_markup=vip_keyboard(user),
                notice=hint,
            )
            return

        if data == "nav:favorites":
            text, markup = _favorites_screen(chat_id, 0)
            await flush_screen(cb, text, reply_markup=markup)
            return

        if data == "nav:analytics" or data.startswith("nav:analytics:page:"):
            page = 0
            if data.startswith("nav:analytics:page:"):
                raw_page = data.rsplit(":", 1)[-1]
                if not raw_page.isdigit():
                    await cb.answer("Страница недоступна", show_alert=True)
                    return
                page = int(raw_page)
            text, markup = _analytics_screen(user, page)
            await flush_screen(cb, text, reply_markup=markup)
            return

        if data == "nav:goods":
            fsm_data = await state.get_data()
            await flush_screen(
                cb,
                _goods_categories_text(user),
                reply_markup=_goods_categories_keyboard(user, onboarding=bool(fsm_data.get("onboarding"))),
            )
            return

        if data == "nav:price":
            await state.clear()
            await flush_screen(
                cb,
                price_screen_text(user),
                reply_markup=price_presets_keyboard(user),
            )
            return

        if data.startswith("nav:condition:"):
            value = data.rsplit(":", 1)[-1]
            if value not in ("any", "good", "new"):
                await cb.answer("Неизвестный фильтр", show_alert=True)
                return
            user["condition_filter"] = update_condition_filter(chat_id, value)
            await flush_screen(cb, price_screen_text(user), reply_markup=price_presets_keyboard(user), notice="Фильтр состояния сохранён")
            return

        if data == "nav:memory":
            if not is_phones_category(user.get("product_category")):
                await cb.answer("Память только для смартфонов", show_alert=True)
                return
            await state.clear()
            await flush_screen(
                cb,
                memory_screen_text(user),
                reply_markup=memory_keyboard(user),
            )
            return

        if data == "nav:country":
            await state.clear()
            await flush_screen(
                cb,
                country_screen_text(user),
                reply_markup=country_keyboard(user),
            )
            return

        if data == "nav:city":
            await state.clear()
            if normalize_country(user.get("country")) == COUNTRY_RU:
                await flush_screen(
                    cb,
                    avito_city_screen_text(user),
                    reply_markup=avito_city_keyboard(user),
                )
                return
            await flush_screen(
                cb,
                city_screen_text(user),
                reply_markup=city_keyboard(user),
            )
            return

        if data == "nav:city:typed":
            fsm_data = await state.get_data()
            back_callback = "nav:home" if fsm_data.get("onboarding") else "nav:city"
            if normalize_country(user.get("country")) == COUNTRY_RU:
                await state.set_state(CityInputState.waiting_text)
                await state.update_data(avito_city=True)
                await flush_screen(
                    cb,
                    avito_city_typed_prompt_text(),
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data=back_callback)]]),
                )
                return
            await state.set_state(CityInputState.waiting_text)
            await state.update_data(city_typing=True)
            await flush_screen(
                cb,
                city_typed_prompt_text(),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data=back_callback)]]),
            )
            return

        if data == "nav:price:custom":
            if not is_vip_user(user):
                await cb.answer("Только для VIP", show_alert=True)
                return
            await state.set_state(CustomPriceState.waiting_price)
            await flush_screen(
                cb,
                custom_price_prompt_text(user),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ К настройке цены", callback_data="nav:price")]]),
            )
            return

        if len(parts) == 3 and parts[0] == "nav" and parts[1] == "set" and parts[2].isdigit():
            price = int(parts[2])
            if 1 <= price <= 10_000_000:
                user["max_price"] = update_max_price(chat_id, price)
            fsm_data = await state.get_data()
            if fsm_data.get("onboarding"):
                await state.clear()
                set_active(chat_id, True)
                user["active"] = True
                await flush_screen(
                    cb,
                    "✅ <b>Поиск настроен</b>\n\nKufi начнёт автоматически отслеживать новые объявления. Избранное и историю цены можно открыть с главного экрана.",
                    reply_markup=home_keyboard(is_admin=user_is_admin, user=user),
                    notice="Настройка завершена · уведомления включены",
                )
            else:
                await flush_screen(
                    cb,
                    price_screen_text(user),
                    reply_markup=price_presets_keyboard(user),
                    notice="💰 Лимит сохранён",
                )
            return

        if data == "nav:promo":
            await state.set_state(PromoCodeState.waiting_code)
            await flush_screen(
                cb,
                promo_prompt_text(),
                reply_markup=promo_back_keyboard(),
            )
            return

        if data == "nav:vip":
            await flush_screen(
                cb,
                vip_text(user),
                reply_markup=vip_keyboard(user),
            )
            return

        if data == "nav:vip:plans":
            if not ROLLYPAY_ENABLED:
                await cb.answer("Оплата временно недоступна", show_alert=True)
                return
            await flush_screen(
                cb,
                vip_plans_text(user),
                reply_markup=vip_plans_keyboard(user),
            )
            return

        if data == "nav:help":
            await flush_screen(
                cb,
                help_text(user),
                reply_markup=help_keyboard(),
            )
            return

        if data == "nav:stop":
            set_active(chat_id, False)
            log.debug("stop chat_id=%s", chat_id)
            user["active"] = False
            await flush_screen(
                cb,
                home_text(user, is_new=False),
                reply_markup=home_keyboard(is_admin=user_is_admin, user=user),
                notice="🔕 На паузе",
            )
            return

        if data == "nav:admin":
            if not user_is_admin:
                await cb.answer("Нет доступа", show_alert=True)
                return
            await state.clear()
            await flush_screen(
                cb,
                admin_home_text(),
                reply_markup=admin_main_keyboard(),
            )
            return

        await cb.answer("Неизвестное действие", show_alert=True)
    except Exception:
        log_exception(log, "nav error data=%s", data)
        await safe_cb_answer(cb, "Не удалось обновить меню", show_alert=True)


@router.message(
    StateFilter(
        CityInputState.waiting_text,
        CustomPriceState.waiting_price,
        PromoCodeState.waiting_code,
    ),
    F.text,
    ~F.text.startswith("/"),
)
async def on_nav_fsm_text(msg: Message, state: FSMContext) -> None:
    st = await state.get_state()
    if st == CityInputState.waiting_text.state:
        await on_city_text(msg, state)
    elif st == CustomPriceState.waiting_price.state:
        await on_custom_price_text(msg, state)
    elif st == PromoCodeState.waiting_code.state:
        await on_promo_code_text(msg, state)


async def on_city_text(msg: Message, state: FSMContext) -> None:
    chat_id = msg.chat.id
    try:
        user = load_user_from_message(msg)
        if user is None:
            await state.clear()
            await msg.answer("Сначала нажми <code>/start</code>.", parse_mode=ParseMode.HTML)
            return

        text = (msg.text or "").strip()
        if len(text) < 2:
            await msg.answer(
                "⚠️ <b>Слишком короткий запрос</b>\nВведи хотя бы 2 символа, например <code>Брест</code>.",
                parse_mode=ParseMode.HTML,
            )
            return

        fsm_data = await state.get_data()
        is_avito = bool(fsm_data.get("avito_city")) or normalize_country(
            user.get("country")
        ) == COUNTRY_RU

        if is_avito:
            matches = avito_search_places(text, limit=5)
            if not matches:
                await msg.answer(
                    "🔎 <b>Город не найден</b>\nПроверь название или выбери город из списка.",
                    parse_mode=ParseMode.HTML,
                    reply_markup=avito_city_keyboard(user, onboarding=bool(fsm_data.get("onboarding"))),
                )
                return
            if len(matches) == 1:
                place = matches[0]
                geo = update_avito_geo(
                    chat_id,
                    place.region_id,
                    place.city_id,
                    place.label,
                )
                user.update(geo)
                onboarding = bool(fsm_data.get("onboarding"))
                await state.clear()
                if onboarding:
                    await state.update_data(onboarding=True)
                    from handlers.goods_ui import _goods_mobile_brands_text, _goods_mobile_brands_keyboard
                    await msg.answer(
                        "<b>Шаг 3 из 4 · Модели</b>\nВыбери модели, которые Kufi будет искать.",
                        reply_markup=_goods_mobile_brands_keyboard(user), parse_mode=ParseMode.HTML,
                    )
                    return
                uid = actor_user_id(msg)
                await msg.answer(
                    location_screen_text(user),
                    reply_markup=location_keyboard(),
                    parse_mode=ParseMode.HTML,
                )
                return
            options = [place_to_option(p) for p in matches[:5]]
            await state.update_data(avito_city_options=options)
            await msg.answer(
                "🏙 <b>Выбери город</b>\nНашлось несколько подходящих вариантов.",
                reply_markup=avito_city_pick_keyboard(options, onboarding=bool(fsm_data.get("onboarding"))),
                parse_mode=ParseMode.HTML,
            )
            return

        matches = kufar_search_places(text, limit=5)
        if not matches:
            await msg.answer(
                "🔎 <b>Город не найден</b>\nПроверь название или выбери область ниже.",
                parse_mode=ParseMode.HTML,
                reply_markup=city_keyboard(user, onboarding=bool(fsm_data.get("onboarding"))),
            )
            return

        if len(matches) == 1:
            place = matches[0]
            geo = update_geo(chat_id, place.rgn, place.ar, place.label)
            user.update(geo)
            onboarding = bool(fsm_data.get("onboarding"))
            await state.clear()
            if onboarding:
                await state.update_data(onboarding=True)
                from handlers.goods_ui import _goods_mobile_brands_text, _goods_mobile_brands_keyboard
                await msg.answer(
                    "<b>Шаг 3 из 4 · Модели</b>\nВыбери модели, которые Kufi будет искать.",
                    reply_markup=_goods_mobile_brands_keyboard(user), parse_mode=ParseMode.HTML,
                )
                return
            uid = actor_user_id(msg)
            await msg.answer(
                location_screen_text(user),
                reply_markup=location_keyboard(),
                parse_mode=ParseMode.HTML,
            )
            return

        if len(matches) <= 3:
            options = [
                {
                    "label": f"{p.label} ({p.region_label})",
                    "rgn": p.rgn,
                    "ar": p.ar,
                }
                for p in matches[:3]
            ]
            await state.update_data(city_options=options)
            await msg.answer(
                "🏙 <b>Нашлось несколько вариантов</b>\nВыбери нужный город:",
                reply_markup=city_pick_keyboard(options, onboarding=bool(fsm_data.get("onboarding"))),
                parse_mode=ParseMode.HTML,
            )
            return

        await msg.answer(
            "🔎 <b>Слишком много совпадений</b>\nУточни название города и отправь ещё раз.",
            parse_mode=ParseMode.HTML,
            reply_markup=city_keyboard(user, onboarding=bool(fsm_data.get("onboarding"))),
        )
    except Exception:
        log_exception(log, "city text failed chat_id=%s", chat_id)
        await msg.answer(
            "⚠️ <b>Не удалось сохранить город</b>\nПопробуй выбрать область кнопкой или начать заново командой /start.",
            parse_mode=ParseMode.HTML,
        )


async def on_custom_price_text(msg: Message, state: FSMContext) -> None:
    chat_id = msg.chat.id
    user = load_user_from_message(msg)
    if user is None:
        await state.clear()
        await msg.answer("Сначала нажми <code>/start</code>.", parse_mode=ParseMode.HTML)
        return
    if not is_vip_user(user):
        await state.clear()
        await msg.answer("💎 <b>Свой бюджет доступен в VIP</b>\nВыбери тариф в разделе VIP, чтобы использовать эту настройку.", parse_mode=ParseMode.HTML)
        return

    raw = (msg.text or "").strip().replace(" ", "")
    if not raw.isdigit():
        await msg.answer(
            "⚠️ <b>Нужна цена числом</b>\nНапиши только цифры, например <code>1200</code>.",
            parse_mode=ParseMode.HTML,
        )
        return
    price = int(raw)
    country = normalize_country(user.get("country"))
    sign = "₽" if country == COUNTRY_RU else "Br"
    if not 1 <= price <= 10_000_000:
        await msg.answer(
            f"⚠️ <b>Цена вне допустимого диапазона</b>\nВведи сумму от 1 до 10 000 000 {sign}.",
            parse_mode=ParseMode.HTML,
        )
        return

    user["max_price"] = update_max_price(chat_id, price)
    await state.clear()
    await msg.answer(
        price_screen_text(user),
        reply_markup=price_presets_keyboard(user),
        parse_mode=ParseMode.HTML,
    )


async def on_promo_code_text(msg: Message, state: FSMContext) -> None:
    chat_id = msg.chat.id
    user = load_user_from_message(msg)
    if user is None:
        await state.clear()
        await msg.answer(
            "Сначала нажми <code>/start</code>.",
            parse_mode=ParseMode.HTML,
        )
        return

    status, days = redeem_promo_code(chat_id, msg.text or "")
    if status == "ok" and days is not None:
        set_vip(chat_id, days=days)
        await state.clear()
        user = get_user(chat_id) or user
        uid = actor_user_id(msg)
        await msg.answer(
            f"🎉 <b>Промокод активирован!</b>\nТебе начислено <b>{days} дней VIP</b>.\n\n<i>Все возможности уже доступны в меню.</i>",
            reply_markup=home_keyboard(is_admin=is_admin(uid), user=user),
            parse_mode=ParseMode.HTML,
        )
        return

    if status == "exhausted":
        await msg.answer(
            "⚠️ <b>Лимит активаций исчерпан</b>\nЭтот промокод больше нельзя использовать. Отправь другой:",
            reply_markup=promo_back_keyboard(),
            parse_mode=ParseMode.HTML,
        )
        return

    if status == "already_used":
        await msg.answer(
            "⚠️ <b>Промокод уже использован</b>\nПопробуй другой код:",
            reply_markup=promo_back_keyboard(),
            parse_mode=ParseMode.HTML,
        )
        return

    await msg.answer(
        "⚠️ <b>Промокод не найден</b>\nПроверь написание и отправь код ещё раз:",
        reply_markup=promo_back_keyboard(),
        parse_mode=ParseMode.HTML,
    )
