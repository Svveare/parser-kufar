"""Тексты и клавиатуры бота — отдельно от обработчиков."""
import time
from html import escape

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from avito_catalog import AVITO_QUICK_CITIES
from config import (
    AVITO_ENABLED,
    AVITO_PROVIDER_CONFIGURED,
    DEFAULT_MEMORY_VOLUMES,
    MEMORY_VOLUME_OPTIONS,
    REFERRAL_VIP_DAYS_PER_FRIEND,
    ROLLYPAY_ENABLED,
    VIP_PLANS,
    VIP_PRICE_USD,
    format_local_datetime,
    format_memory_volume,
    format_price_for_country,
    format_price_for_user,
)
from currency_display import (
    format_vip_checkout_price,
    format_vip_plan_price,
)
from db import count_referrals, ensure_referral_code, get_vip_plan_sales_counts
from kufar_catalog import QUICK_RGN_BUTTONS, user_city_label
from marketplace.types import (
    COUNTRY_BY,
    COUNTRY_LABELS,
    COUNTRY_RU,
    FLAG_BY,
    FLAG_RU,
    normalize_country,
)
from product_catalog import (
    category_label,
    is_phones_category,
)

GOODS_CRUMB = "<b>Товары</b>"

BOT_USERNAME: str = ""

PRIVACY_POLICY_URL = "https://telegra.ph/POLITIKA-KONFIDENCIALNOSTI-08-12-99"
TERMS_OF_SERVICE_URL = "https://telegra.ph/PUBLICHNAYA-OFERTA-08-12-15"
SUPPORT_URL = "https://t.me/kufiBY"

HELP_TEXT_BY = (
    "✨ <b>Kufi · помощь</b>\n"
    "<i>Поиск техники на Kufar</i>\n\n"
    "<b>Как начать</b>\n"
    "1. Выбери категорию и модели.\n"
    "2. Укажи бюджет и город.\n"
    "3. Включи уведомления — Kufi будет присылать новые подходящие объявления.\n\n"
    "<b>Полезные возможности</b>\n"
    "⭐ Сохраняй объявления и следи за изменением цены.\n"
    "📊 Сравнивай цены по собранной ботом выборке.\n"
    "💎 В VIP доступны ручная проверка рынка, расширенный выбор моделей, фотографии и режимы «Ниже рынка», «Обмен», «Идеальные» и «Договорная цена».\n\n"
    "<i>Нужна помощь? Напиши в поддержку.</i>"
)

HELP_TEXT_RU = (
    "✨ <b>Kufi · помощь</b>\n"
    "<i>Поиск техники на Avito</i>\n\n"
    "<b>Как начать</b>\n"
    "1. Выбери категорию и модели.\n"
    "2. Укажи бюджет и город.\n"
    "3. Включи уведомления — Kufi будет присылать новые подходящие объявления, когда источник подключён.\n\n"
    "<b>Полезные возможности</b>\n"
    "⭐ Сохраняй объявления и следи за изменением цены.\n"
    "📊 Сравнивай цены по собранной ботом выборке.\n"
    "💎 В VIP доступны ручная проверка рынка, расширенный выбор моделей, фотографии и режимы «Ниже рынка», «Обмен», «Идеальные» и «Договорная цена».\n\n"
    "<i>Нужна помощь? Напиши в поддержку.</i>"
)


def help_text(user: dict | None = None) -> str:
    country = normalize_country((user or {}).get("country"))
    if country == COUNTRY_RU:
        return HELP_TEXT_RU
    return HELP_TEXT_BY


def _kw_count(user: dict | None) -> int:
    if not user:
        return 0
    return len(user.get("keywords") or [])


def _memory_display(volumes: list[str] | None) -> str:
    vols = volumes or list(DEFAULT_MEMORY_VOLUMES)
    parts = [format_memory_volume(v) for v in vols]
    return ", ".join(parts) if parts else format_memory_volume("64")


def condition_filter_label(user: dict | None) -> str:
    value = str((user or {}).get("condition_filter") or "any")
    return {
        "any": "Любое состояние",
        "good": "Хорошее и лучше",
        "new": "Только новое",
    }.get(value, "Любое состояние")


def _vip_status_lines(user: dict | None) -> list[str]:
    if not user:
        return ["Сейчас: —"]
    now = int(time.time())
    vip_until = int(user.get("vip_until") or 0)
    if user.get("role") == "vip" and vip_until > now:
        until = format_local_datetime(vip_until, fmt="%d.%m.%Y в %H:%M")
        return [f"Сейчас: ⭐ <b>VIP</b> до {until}"]
    return ["Сейчас: обычный аккаунт"]


def referral_link_for_user(user: dict | None) -> str:
    if not user or not BOT_USERNAME:
        return ""
    chat_id = user.get("chat_id")
    if chat_id is None:
        return ""
    code = ensure_referral_code(int(chat_id), user=user)
    if not code:
        return ""
    return f"https://t.me/{BOT_USERNAME}?start=ref_{code}"


def back_row() -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton(text="⬅️ Назад", callback_data="nav:home")]


def settings_back_row() -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton(text="← Настройки", callback_data="nav:settings")]


def location_back_row() -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton(text="← Местоположение", callback_data="nav:location")]


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[back_row()])


def help_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🛟 Написать в поддержку", callback_data="support:open")],
            [InlineKeyboardButton(text="📰 Новости", url=SUPPORT_URL)],
            [
                InlineKeyboardButton(text="🔒 Политика", url=PRIVACY_POLICY_URL),
                InlineKeyboardButton(text="📄 Оферта", url=TERMS_OF_SERVICE_URL),
            ],
            back_row(),
        ]
    )


def user_source_label(user: dict | None) -> str:
    country = normalize_country((user or {}).get("country"))
    if country == COUNTRY_RU:
        return "Россия · Avito"
    return "Беларусь · Kufar"


def user_avito_city_label(user: dict | None) -> str:
    label = ((user or {}).get("avito_city_label") or "").strip()
    return label or "не выбран"


def home_text(user: dict | None, *, is_new: bool) -> str:
    if user is None:
        return "✨ <b>Kufi</b>\nНажми <code>/start</code>, чтобы открыть меню."

    active = bool(user.get("active"))
    models_n = _kw_count(user)
    max_p = user.get("max_price") or 0
    status = "🟢 <b>Поиск включён</b>" if active else "⏸ <b>Поиск на паузе</b>"
    source_line = user_source_label(user)
    cat = category_label(user.get("product_category"))
    country = normalize_country(user.get("country"))
    geo = user_avito_city_label(user) if country == COUNTRY_RU else user_city_label(user)

    lines = [
        "✨ <b>Kufi</b>  <i>умный поиск техники</i>",
        f"{status} · {source_line}",
        "┈┈┈┈┈┈┈┈┈┈",
        "<b>ТВОЙ ПОИСК</b>",
        f"📦 Категория: <b>{cat}</b>",
        f"🔎 Моделей: <b>{models_n}</b>",
        f"💰 Бюджет: <b>{format_price_for_user(max_p, user)}</b>",
        f"📍 Город: <b>{escape(str(geo))}</b>",
    ]
    if is_phones_category(user.get("product_category")):
        mem = user.get("memory_volumes") or list(DEFAULT_MEMORY_VOLUMES)
        mem_txt = ", ".join(format_memory_volume(v, short=True) for v in mem)
        lines.append(f"💾 Память: <b>{mem_txt}</b>")

    mode = user.get("vip_feed_mode") or "normal"
    if user.get("role") == "vip":
        flow_labels = {
            "below_market": "🔥 Ниже рынка",
            "exchange": "🔄 Только обмен",
            "ideal": "✨ Идеальные",
            "negotiable": "🤝 Договорная цена",
        }
        if mode in flow_labels:
            lines.append(f"💎 VIP-поток: <b>{flow_labels[mode]}</b>")

    hint = ""
    if country == COUNTRY_RU:
        if not AVITO_ENABLED:
            hint = "Avito сейчас отключён. Поиск недоступен."
        elif not AVITO_PROVIDER_CONFIGURED:
            hint = "Источник Avito ещё не подключён администратором."
        elif not user.get("avito_city_id"):
            hint = "Выбери город в настройках, чтобы завершить поиск."
        elif models_n == 0:
            hint = "Добавь модели в разделе «Настройки поиска»."
        elif not active:
            hint = "Включи поиск, чтобы получать новые объявления."
    else:
        if models_n == 0:
            hint = "Добавь модели в разделе «Настройки поиска»."
        elif not active:
            hint = "Включи поиск, чтобы получать новые объявления."
    if is_new and not hint:
        hint = "Проверь фильтры и включи уведомления."
    if hint:
        lines.extend(["", f"💡 <i>{hint}</i>"])

    return "\n".join(lines)

def _plural_models(n: int) -> str:
    n = abs(n) % 100
    n1 = n % 10
    if 11 <= n <= 19:
        return "моделей"
    if n1 == 1:
        return "модель"
    if 2 <= n1 <= 4:
        return "модели"
    return "моделей"


def home_keyboard(*, is_admin: bool, user: dict | None = None) -> InlineKeyboardMarkup:
    """Короткое главное меню: действия — здесь, параметры — в настройках."""
    rows: list[list[InlineKeyboardButton]] = []

    if user:
        if user.get("active"):
            rows.append([InlineKeyboardButton(text="⏸ Пауза поиска", callback_data="nav:stop")])
        else:
            rows.append([InlineKeyboardButton(text="🔔 Включить поиск", callback_data="nav:resume")])

    rows.append([InlineKeyboardButton(text="⚙️ Настройки поиска", callback_data="nav:settings")])
    if user and user.get("role") != "vip" and not int(user.get("vip_trial_claimed_at") or 0):
        rows.append([InlineKeyboardButton(text="🎁 Попробовать VIP · 24 часа", callback_data="vip:trial")])
    rows.append([
        InlineKeyboardButton(text="⭐ Избранное", callback_data="nav:favorites"),
        InlineKeyboardButton(text="📊 Аналитика", callback_data="nav:analytics"),
    ])

    if user and user.get("role") == "vip":
        rows.append([InlineKeyboardButton(text="🔎 Проверить рынок", callback_data="nav:load_ads")])

    rows.append([
        InlineKeyboardButton(text="⭐ VIP", callback_data="nav:vip"),
        InlineKeyboardButton(text="💡 Помощь", callback_data="nav:help"),
    ])

    if is_admin:
        rows.append([InlineKeyboardButton(text="🔐 Админ-панель", callback_data="nav:admin")])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def settings_screen_text(user: dict | None) -> str:
    """Сводка параметров поиска в едином компактном стиле."""
    if not user:
        return "⚙️ <b>Настройки поиска</b>\n<i>Персонализируй выдачу под себя.</i>"

    models_n = _kw_count(user)
    category = category_label(user.get("product_category"))
    max_price = int(user.get("max_price") or 0)
    price = format_price_for_user(max_price, user) if max_price > 0 else "без ограничения"
    country = normalize_country(user.get("country"))
    city = user_avito_city_label(user) if country == COUNTRY_RU else user_city_label(user)

    lines = [
        "⚙️ <b>Настройки поиска</b>",
        "<i>Здесь можно изменить параметры выдачи.</i>",
        "┈┈┈┈┈┈┈┈┈┈",
        f"📦 <b>Товары</b>\n{category} · {models_n} {_plural_models(models_n)}",
        f"💰 <b>Бюджет</b>\n{price}",
        f"✨ <b>Состояние</b>\n{condition_filter_label(user)}",
        f"📍 <b>Местоположение</b>\n{user_source_label(user)} · {escape(str(city))}",
    ]
    if is_phones_category(user.get("product_category")):
        volumes = user.get("memory_volumes") or list(DEFAULT_MEMORY_VOLUMES)
        lines.append(f"💾 <b>Память</b>\n{_memory_display(volumes)}")
    lines.extend(["", "<i>Выбери раздел ниже.</i>"])
    return "\n\n".join(lines)

def settings_keyboard(user: dict | None = None) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="📱 Товары", callback_data="nav:goods"),
            InlineKeyboardButton(text="💰 Цена и состояние", callback_data="nav:price"),
        ],
    ]
    if is_phones_category((user or {}).get("product_category")):
        rows.append([
            InlineKeyboardButton(text="💾 Память", callback_data="nav:memory"),
            InlineKeyboardButton(text="📍 Местоположение", callback_data="nav:location"),
        ])
    else:
        rows.append([InlineKeyboardButton(text="📍 Местоположение", callback_data="nav:location")])
    rows.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="nav:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def location_screen_text(user: dict | None) -> str:
    country_label = user_source_label(user)
    country = normalize_country((user or {}).get("country"))
    city = user_avito_city_label(user) if country == COUNTRY_RU else user_city_label(user)
    return (
        "📍 <b>Местоположение</b>\n"
        "<i>Регион, в котором Kufi ищет объявления.</i>\n"
        "┈┈┈┈┈┈┈┈┈┈\n"
        f"🌍 Страна и площадка: <b>{country_label}</b>\n"
        f"🏙 Город: <b>{escape(str(city))}</b>\n\n"
        "<i>Выбери, что нужно изменить.</i>"
    )

def location_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🌍 Страна", callback_data="nav:country"),
            InlineKeyboardButton(text="🏙 Город", callback_data="nav:city"),
        ],
        settings_back_row(),
    ])


def vip_text(user: dict | None) -> str:
    lines = ["💎 <b>Kufi VIP</b>", *_vip_status_lines(user), "┈┈┈┈┈┈┈┈┈┈"]

    if user and user.get("role") == "vip":
        mode = user.get("vip_feed_mode") or "normal"
        flow_labels = {
            "below_market": "🔥 Ниже рынка",
            "exchange": "🔄 Только обмен",
            "ideal": "✨ Идеальные",
            "negotiable": "🤝 Договорная цена",
        }
        flow = flow_labels.get(mode, "Обычная рассылка")
        lines.extend([f"<b>Твой режим</b>\n{flow}"])
        lines.append("<i>Нажми активный режим ещё раз, чтобы вернуться к обычной рассылке.</i>")
        if ROLLYPAY_ENABLED:
            lines.append("<i>Выбери другой режим или продли подписку кнопками ниже.</i>")
    else:
        lines.extend([
            "<b>Что даёт VIP</b>",
            "♾ Безлимитный выбор моделей",
            "🔎 Ручная проверка рынка по запросу",
            "📸 До 5 фотографий в карточке объявления",
            "🔥 «Ниже рынка» — предложения с подтверждённой скидкой",
            "🤝 «Договорная цена» — объявления без указанной цены",
            "🔄 Обмен и ✨ «Идеальные» (бета)",
        ])
        if not ROLLYPAY_ENABLED:
            lines.extend([
                "",
                f"Стоимость: <b>{format_vip_plan_price(VIP_PRICE_USD, country=normalize_country((user or {}).get('country')))}</b> за 30 дней · @manohio",
            ])
        else:
            month = VIP_PLANS["month"]
            week = VIP_PLANS["week"]
            country = normalize_country((user or {}).get("country"))
            lines.extend([
                "",
                f"От <b>{format_vip_plan_price(week['usd'], country=country, short=True)}</b> · 30 дней <b>{format_vip_plan_price(month['usd'], country=country, short=True)}</b>",
            ])

    if user and user.get("role") != "vip" and not int(user.get("vip_trial_claimed_at") or 0):
        lines.extend([
            "",
            "🎁 <b>Первый VIP-доступ — бесплатно на 24 часа</b>",
            "Попробуй фотографии в карточках, больше моделей и режимы расширенного поиска.",
        ])

    if user and user.get("chat_id") is not None:
        cid = int(user["chat_id"])
        ref_n = count_referrals(cid)
        link = referral_link_for_user(user)
        days = REFERRAL_VIP_DAYS_PER_FRIEND
        lines.extend([
            "┈┈┈┈┈┈┈┈┈┈",
            "<b>Приглашай друзей</b>",
            f"🎁 За каждого нового пользователя: <b>+{days} дн. VIP</b>",
            f"Уже приглашено: <b>{ref_n}</b>",
        ])
        if link:
            lines.append(f"<code>{link}</code>")

    return "\n".join(line for line in lines if line is not None).strip()

def vip_keyboard(user: dict | None) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    is_vip = bool(user and user.get("role") == "vip")
    if is_vip:
        mode = user.get("vip_feed_mode") or "normal"
        bm = "🔥 Ниже рынка ✓" if mode == "below_market" else "🔥 Ниже рынка"
        ex = "🔄 Обмен ✓" if mode == "exchange" else "🔄 Обмен"
        idl = "✨ Идеальные ✓" if mode == "ideal" else "✨ Идеальные"
        ng = "🤝 Договорная ✓" if mode == "negotiable" else "🤝 Договорная"
        rows.append(
            [
                InlineKeyboardButton(text=bm, callback_data="nav:vipf:bm"),
                InlineKeyboardButton(text=ex, callback_data="nav:vipf:ex"),
            ]
        )
        rows.append(
            [InlineKeyboardButton(text=idl, callback_data="nav:vipf:ideal")]
        )
        rows.append(
            [InlineKeyboardButton(text=ng, callback_data="nav:vipf:negotiable")]
        )
    if user and not is_vip and not int(user.get("vip_trial_claimed_at") or 0):
        rows.append([InlineKeyboardButton(text="🎁 Бесплатный VIP на 24 часа", callback_data="vip:trial")])
    if ROLLYPAY_ENABLED:
        buy_label = "⭐ Продлить VIP" if is_vip else "⭐ Выбрать тариф"
        rows.append([InlineKeyboardButton(text=buy_label, callback_data="nav:vip:plans")])
    rows.append([InlineKeyboardButton(text="🎟 Промокод", callback_data="nav:promo")])
    rows.append(back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def vip_plans_text(user: dict | None = None) -> str:
    week = VIP_PLANS["week"]
    month = VIP_PLANS["month"]
    quarter = VIP_PLANS["quarter"]
    is_vip = bool(user and user.get("role") == "vip")
    action = "Продлить доступ" if is_vip else "Выбери подходящий срок"
    country = normalize_country((user or {}).get("country"))
    sales = get_vip_plan_sales_counts()
    ranked_sales = sorted(sales.items(), key=lambda item: (-item[1], item[0]))
    most_bought = (
        ranked_sales[0][0]
        if ranked_sales and ranked_sales[0][1] >= 3
        and (len(ranked_sales) == 1 or ranked_sales[0][1] > ranked_sales[1][1])
        else None
    )
    # Popularity labels are based on completed payments only. Do not label
    # plans from a tiny sample: this keeps the catalog honest, not manipulative.
    sales_total = sum(sales.values())
    def plan_badge(plan_id: str) -> str:
        count = int(sales.get(plan_id, 0))
        if most_bought == plan_id:
            return f" · <b>Чаще выбирают · {count} покупок</b>"
        top_count = int(sales.get(most_bought, 0)) if most_bought else 0
        if sales_total >= 10 and top_count >= 5 and count * 2 <= top_count:
            return f" · <i>Реже выбирают · {count} покупок</i>"
        return ""
    month_badge = plan_badge("month")
    week_badge = plan_badge("week")
    quarter_badge = plan_badge("quarter")
    quarter_daily = float(quarter["usd"]) / max(1, int(quarter["days"]))
    month_daily = float(month["usd"]) / max(1, int(month["days"]))
    saving_percent = max(0, round((1 - quarter_daily / month_daily) * 100)) if month_daily > 0 else 0
    quarter_value = f" · <b>Экономия {saving_percent}% за день</b>" if saving_percent > 0 else ""
    trial_available = bool(
        user
        and user.get("role") != "vip"
        and not int(user.get("vip_trial_claimed_at") or 0)
    )
    trial_line = (
        "\n🎁 <b>Сначала попробуй бесплатно:</b> один раз можно включить VIP на 24 часа.\n"
        if trial_available else ""
    )
    return (
        "💎 <b>Kufi VIP</b>\n"
        f"<i>{action}. Все тарифы открывают одинаковые функции — отличается только срок.</i>\n"
        f"{trial_line}"
        "━━━━━━━━━━━━━━\n"
        f"<b>7 дней</b>{week_badge}\n"
        f"{format_vip_plan_price(week['usd'], country=country)}\n"
        "Короткий доступ, чтобы попробовать расширенный поиск.\n\n"
        f"<b>30 дней</b>{month_badge}\n"
        f"{format_vip_plan_price(month['usd'], country=country)}\n"
        "Оптимально для регулярного поиска.\n\n"
        f"<b>90 дней</b>{quarter_badge}{quarter_value}\n"
        f"{format_vip_plan_price(quarter['usd'], country=country)}\n"
        "Самая низкая стоимость одного дня, если нужен VIP надолго.\n"
        "━━━━━━━━━━━━━━\n"
        "✨ <b>В VIP:</b> до 5 фото в карточке, больше моделей и объёмов памяти, ручная проверка рынка, а также режимы «Ниже рынка», «Договорная цена», «Обмен» и «Идеальные».\n\n"
        "<i>Обычный поиск продолжает работать и без VIP. Метки популярности основаны на завершённых оплатах Kufi. Местные суммы приблизительные; оплата идёт через тот же RollyPay. Точная сумма в ₽ указана на экране оплаты.</i>"
    )


def vip_plans_keyboard(user: dict | None = None) -> InlineKeyboardMarkup:
    week = VIP_PLANS["week"]
    month = VIP_PLANS["month"]
    quarter = VIP_PLANS["quarter"]
    country = normalize_country((user or {}).get("country"))
    rows: list[list[InlineKeyboardButton]] = []
    if user and user.get("role") != "vip" and not int(user.get("vip_trial_claimed_at") or 0):
        rows.append([InlineKeyboardButton(text="🎁 Получить VIP бесплатно · 24 часа", callback_data="vip:trial")])
    quarter_daily = float(quarter["usd"]) / max(1, int(quarter["days"]))
    month_daily = float(month["usd"]) / max(1, int(month["days"]))
    sales = get_vip_plan_sales_counts()
    ranked = sorted(sales.items(), key=lambda item: (-item[1], item[0]))
    popular = (
        ranked[0][0]
        if ranked and ranked[0][1] >= 3
        and (len(ranked) == 1 or ranked[0][1] > ranked[1][1])
        else None
    )
    sales_total = sum(sales.values())

    def button_sales_tag(plan_id: str) -> str:
        count = int(sales.get(plan_id, 0))
        if popular == plan_id:
            return " · 🔥 часто"
        top_count = int(sales.get(popular, 0)) if popular else 0
        if sales_total >= 10 and top_count >= 5 and count * 2 <= top_count:
            return " · ↘ реже"
        return ""

    quarter_label = "90 дней · выгоднее за день" if quarter_daily < month_daily else "90 дней"
    rows.extend([
        [InlineKeyboardButton(
            text=f"7 дней{button_sales_tag('week')} · {format_vip_plan_price(week['usd'], country=country, short=True)}",
            callback_data="vip:buy:week",
        )],
        [InlineKeyboardButton(
            text=f"30 дней{button_sales_tag('month')} · {format_vip_plan_price(month['usd'], country=country, short=True)}",
            callback_data="vip:buy:month",
        )],
        [InlineKeyboardButton(
            text=f"{quarter_label}{button_sales_tag('quarter')} · {format_vip_plan_price(quarter['usd'], country=country, short=True)}",
            callback_data="vip:buy:quarter",
        )],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="nav:vip")],
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def vip_pay_text(row: dict, user: dict | None = None) -> str:
    days = int(row.get("days") or 0)
    country = normalize_country((user or {}).get("country"))
    amount = format_vip_checkout_price(
        row.get("amount_usd"),
        row.get("amount_rub"),
        country=country,
    )
    plan_label = "VIP на 30 дней · скидка 50%" if row.get("plan") == "month_discount50" else f"VIP на {days} дней"
    return (
        "💳 <b>Оплата Kufi VIP</b>\n"
        "┈┈┈┈┈┈┈┈┈┈\n"
        f"Тариф: <b>{plan_label}</b>\n"
        f"К оплате: <b>{amount}</b>\n\n"
        "<b>Как активировать</b>\n"
        "1. Нажми «Оплатить».\n"
        "2. Заверши платёж на странице провайдера.\n"
        "3. Вернись в бот — VIP включится автоматически."
    )

def vip_pay_keyboard(row: dict) -> InlineKeyboardMarkup:
    order_id = str(row.get("order_id") or "")
    pay_url = str(row.get("pay_url") or "")
    rows: list[list[InlineKeyboardButton]] = []
    if pay_url:
        rows.append([InlineKeyboardButton(text="💳 Оплатить", url=pay_url)])
    if order_id:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🔄 Проверить оплату",
                    callback_data=f"vip:check:{order_id}",
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text="⭐ К тарифам", callback_data="nav:vip:plans")]
    )
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="nav:vip")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def memory_screen_text(user: dict | None) -> str:
    vols = (user or {}).get("memory_volumes") or list(DEFAULT_MEMORY_VOLUMES)
    selected = _memory_display(vols)
    hint = (
        "VIP позволяет выбрать несколько объёмов."
        if user and user.get("role") == "vip"
        else "На обычном тарифе доступен один объём памяти."
    )
    return (
        "💾 <b>Объём памяти</b>\n"
        "<i>Фильтр для объявлений о смартфонах.</i>\n"
        "┈┈┈┈┈┈┈┈┈┈\n"
        f"Сейчас выбрано: <b>{selected}</b>\n\n"
        f"<i>{hint}</i>"
    )

def memory_keyboard(user: dict | None) -> InlineKeyboardMarkup:
    selected = set((user or {}).get("memory_volumes") or DEFAULT_MEMORY_VOLUMES)
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for vol in MEMORY_VOLUME_OPTIONS:
        label = format_memory_volume(vol, short=True)
        mark = " ✅" if vol in selected else ""
        row.append(
            InlineKeyboardButton(
                text=f"{label}{mark}",
                callback_data=f"mem:t:{vol}",
            )
        )
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append(settings_back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def country_screen_text(user: dict | None) -> str:
    country = normalize_country((user or {}).get("country"))
    flag = FLAG_RU if country == COUNTRY_RU else FLAG_BY
    current = COUNTRY_LABELS.get(country, country)
    ru_note = "Avito" if AVITO_PROVIDER_CONFIGURED else "источник пока не подключён"
    return (
        "🌍 <b>Страна поиска</b>\n"
        "<i>Выбери площадку, на которой искать объявления.</i>\n"
        "┈┈┈┈┈┈┈┈┈┈\n"
        f"Сейчас: {flag} <b>{current}</b>\n\n"
        f"{FLAG_BY} Беларусь — Kufar\n"
        f"{FLAG_RU} Россия — {ru_note}\n\n"
        "<i>Казахстан и Украина пока не подключены. Цены для доступных рынков показываются в местной валюте.</i>"
    )

def country_keyboard(user: dict | None, *, onboarding: bool = False) -> InlineKeyboardMarkup:
    country = normalize_country((user or {}).get("country"))
    by_mark = " ✅" if country == COUNTRY_BY else ""
    ru_mark = " ✅" if country == COUNTRY_RU else ""
    ru_suffix = " · Avito" if AVITO_PROVIDER_CONFIGURED else " · источник не подключён"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{FLAG_BY} Беларусь · Kufar{by_mark}",
                    callback_data="country:by",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"{FLAG_RU} Россия{ru_suffix}{ru_mark}",
                    callback_data="country:ru",
                )
            ],
            [InlineKeyboardButton(text="🇰🇿 Казахстан · скоро", callback_data="country:coming:kz")],
            [InlineKeyboardButton(text="🇺🇦 Украина · скоро", callback_data="country:coming:ua")],
            back_row() if onboarding else location_back_row(),
        ]
    )


def avito_city_screen_text(user: dict | None) -> str:
    current = user_avito_city_label(user)
    hint = (
        "После выбора города можно настраивать товары и фильтры."
        if AVITO_PROVIDER_CONFIGURED
        else "Источник Avito ещё не подключён. Сохранение города не запустит поиск."
    )
    return (
        "🏙 <b>Город поиска</b>\n"
        f"Сейчас: <b>{escape(str(current))}</b>\n\n"
        f"<i>{hint}</i>"
    )

def avito_city_typed_prompt_text() -> str:
    return (
        "⌨️ <b>Ввести город</b>\n"
        "Отправь название одним сообщением.\n"
        "Например: <code>Москва</code>."
    )

def avito_city_pick_keyboard(options: list[dict], *, onboarding: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for idx, opt in enumerate(options):
        label = str(opt.get("label") or "")
        rows.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"avito:pick:{idx}",
                )
            ]
        )
    rows.append(back_row() if onboarding else location_back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def avito_city_keyboard(user: dict | None, *, onboarding: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    current_city = str((user or {}).get("avito_city_id") or "").strip()
    for idx, (label, region_id, city_id) in enumerate(AVITO_QUICK_CITIES):
        mark = " ✅" if current_city and current_city == city_id else ""
        row.append(
            InlineKeyboardButton(
                text=f"{label}{mark}",
                callback_data=f"avito:quick:{idx}",
            )
        )
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append(
        [
            InlineKeyboardButton(
                text="⌨️ Ввести город",
                callback_data="avito:city:typed",
            )
        ]
    )
    rows.append(back_row() if onboarding else location_back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def city_screen_text(user: dict | None) -> str:
    current = user_city_label(user)
    return (
        "🏙 <b>Город поиска</b>\n"
        f"Сейчас: <b>{escape(str(current))}</b>\n\n"
        "<i>Выбери область или введи название конкретного города.</i>"
    )

def city_typed_prompt_text() -> str:
    return (
        "⌨️ <b>Ввести город</b>\n"
        "Отправь название одним сообщением.\n"
        "Например: <code>Барановичи</code>."
    )

def city_pick_keyboard(options: list[dict], *, onboarding: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for idx, opt in enumerate(options):
        label = str(opt.get("label") or "")
        rows.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"city:pick:{idx}",
                )
            ]
        )
    rows.append(back_row() if onboarding else location_back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _region_selected(user: dict | None, rgn: int) -> bool:
    if not user:
        return False
    return int(user.get("city_rgn") or 0) == rgn and user.get("city_ar") is None


def city_keyboard(user: dict | None, *, onboarding: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for rgn, label in QUICK_RGN_BUTTONS:
        mark = " ✅" if _region_selected(user, rgn) else ""
        row.append(
            InlineKeyboardButton(
                text=f"{label}{mark}",
                callback_data=f"city:rgn:{rgn}",
            )
        )
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append(
        [
            InlineKeyboardButton(
                text="⌨️ Ввести город",
                callback_data="nav:city:typed",
            )
        ]
    )
    rows.append(back_row() if onboarding else location_back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def price_screen_text(user: dict | None) -> str:
    cur = user.get("max_price") if user else None
    cur_txt = f"<b>{format_price_for_user(cur, user)}</b>" if cur is not None else "не задана"
    country = normalize_country((user or {}).get("country"))
    hint = "Kufi будет показывать объявления не дороже указанной суммы."
    if country == COUNTRY_RU:
        hint = "Лимит задаётся в рублях. Будут показаны объявления не дороже этой суммы."
    if user and user.get("role") == "vip":
        hint += " Можно указать собственный лимит."
    return (
        "💰 <b>Бюджет поиска</b>\n"
        "┈┈┈┈┈┈┈┈┈┈\n"
        f"Максимальная цена: {cur_txt}\n"
        f"Состояние: <b>{condition_filter_label(user)}</b>\n\n"
        f"<i>{hint}</i>"
    )

def promo_prompt_text() -> str:
    return (
        "🎟 <b>Активация промокода</b>\n"
        "Отправь код одним сообщением."
    )

def promo_back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="nav:vip")],
        ]
    )


def custom_price_prompt_text(user: dict | None = None) -> str:
    country = normalize_country((user or {}).get("country"))
    sign = "₽" if country == COUNTRY_RU else "Br"
    example = "25000" if country == COUNTRY_RU else "1200"
    return (
        "🎯 <b>Свой бюджет</b>\n"
        f"Введи максимальную цену в {sign} одним числом.\n"
        f"Например: <code>{example}</code>."
    )

