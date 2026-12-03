import re
from html import escape
from html.parser import HTMLParser
from datetime import datetime, timezone

from config import (
    AD_DESCRIPTION_MAX_CHARS,
    DISPLAY_TZ,
    MARKET_DISCOUNT_THRESHOLD,
    format_local_datetime,
    format_memory_volume,
    format_price,
)
from currency_display import format_triple_price
from kufar_catalog import user_city_label
from marketplace.types import SOURCE_AVITO
from product_catalog import category_label

_CAPTION_SAFE_MAX = 980


def _esc(value) -> str:
    if value is None:
        return ""
    return escape(str(value))


def _format_list_time(raw) -> str:
    if raw is None:
        return ""
    if isinstance(raw, (int, float)):
        try:
            ts = float(raw)
            if ts > 1e12:
                ts /= 1000.0
            return format_local_datetime(ts)
        except (OSError, OverflowError, ValueError):
            return ""
    text = str(raw).strip()
    if not text:
        return ""
    try:
        normalized = text.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(DISPLAY_TZ).strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return text[:32]


class _HTMLTruncator(HTMLParser):
    """Обрезает HTML по видимым символам, закрывая все открытые теги."""

    def __init__(self, limit: int):
        super().__init__(convert_charrefs=True)
        self.limit = max(0, limit)
        self.used = 0
        self.parts: list[str] = []
        self.stack: list[str] = []
        self.truncated = False

    def handle_starttag(self, tag: str, attrs):
        if self.truncated:
            return
        self.parts.append(self.get_starttag_text() or f"<{tag}>")
        if tag not in {"br", "hr", "img", "meta", "link", "input"}:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs):
        if not self.truncated:
            self.parts.append(self.get_starttag_text() or f"<{tag}/>")

    def handle_endtag(self, tag: str):
        if self.truncated or tag not in self.stack:
            return
        while self.stack:
            current = self.stack.pop()
            self.parts.append(f"</{current}>")
            if current == tag:
                break

    def handle_data(self, data: str):
        if self.truncated or not data:
            return
        remaining = self.limit - self.used
        if remaining <= 0:
            self.parts.append("…")
            self.truncated = True
            return
        if len(data) <= remaining:
            self.parts.append(escape(data))
            self.used += len(data)
        else:
            self.parts.append(escape(data[:remaining].rstrip()) + "…")
            self.used = self.limit
            self.truncated = True

    def get_result(self) -> str:
        result = "".join(self.parts)
        for tag in reversed(self.stack):
            result += f"</{tag}>"
        return result


def truncate_ad_caption(text: str, *, max_len: int = _CAPTION_SAFE_MAX) -> str:
    """Сохраняет ссылку и не обрезает HTML-теги посередине."""
    if len(text) <= max_len:
        return text
    link_match = re.search(
        r'(\n🔗 <a href="[^"]+">Открыть на (?:Kufar|Avito)</a>\s*)$',
        text,
    )
    suffix = link_match.group(1).strip() if link_match else ""
    body = text[: len(text) - len(link_match.group(1))] if link_match else text
    limit = max(100, max_len - (len(suffix) if suffix else 0) - 24)
    parser = _HTMLTruncator(limit)
    parser.feed(body)
    parser.close()
    trimmed = parser.get_result().rstrip()
    return f"{trimmed}\n\n{suffix}" if suffix else trimmed


def format_ad(
    ad: dict,
    *,
    market_avg_price: int | None = None,
    below_market: bool = False,
    ideal_feed: bool = False,
    negotiable_feed: bool = False,
    show_market_average: bool = True,
    compact: bool = False,
    country: str | None = None,
) -> str:
    """Формирует аккуратную карточку объявления в HTML для Telegram."""
    title_raw = str(ad.get("title") or "Без названия")
    title = _esc(title_raw[:160] + ("…" if len(title_raw) > 160 else ""))
    user_country = str(country or "by").strip().lower()

    price = ad.get("price")
    has_numeric_price = (
        isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0
    )
    price_usd = ad.get("price_usd")
    if has_numeric_price:
        price_str = format_triple_price(
            price,
            country=user_country,
            price_usd_hint=price_usd if isinstance(price_usd, int) and price_usd > 0 else None,
        )
    else:
        price_str = "договорная"

    location = _esc(ad.get("location") or "")
    summary = _esc((ad.get("summary") or "").strip())
    description = ""
    if not compact:
        desc_raw = (ad.get("description") or "").strip()
        if len(desc_raw) > AD_DESCRIPTION_MAX_CHARS:
            desc_raw = desc_raw[: AD_DESCRIPTION_MAX_CHARS - 1].rstrip() + "…"
        description = _esc(desc_raw)
    link = _esc(ad.get("link") or "")
    listed = _format_list_time(ad.get("list_time"))

    parts: list[str] = []
    # Labels are decided from a real numeric price and a comparable market
    # average. Negotiable listings must never receive a "below market" badge.
    below_market = bool(
        has_numeric_price
        and market_avg_price is not None
        and market_avg_price > 0
        and price < market_avg_price * MARKET_DISCOUNT_THRESHOLD
    )
    if below_market:
        discount_pct = round((market_avg_price - price) / market_avg_price * 100)
        parts.extend([f"🔥 <b>НИЖЕ РЫНКА · −{discount_pct}%</b>", ""])
    if negotiable_feed and not has_numeric_price:
        parts.extend(["🤝 <b>ЦЕНА ДОГОВОРНАЯ</b>", ""])
    if ideal_feed:
        parts.extend(["✨ <b>Подходит под фильтр «Идеальные»</b>", ""])

    parts.extend([
        f"📱 <b>{title}</b>",
        f"💰 <b>{_esc(price_str)}</b>",
    ])

    if (
        show_market_average
        and has_numeric_price
        and market_avg_price is not None
        and market_avg_price > 0
    ):
        avg_str = format_triple_price(market_avg_price, country=user_country)
        market_line = f"📊 Типичная цена рынка: {_esc(avg_str)}"
        if isinstance(price, int) and price > 0:
            difference = round((market_avg_price - price) / market_avg_price * 100)
            if difference > 0:
                market_line += f"\n🟢 Ниже средней на <b>{difference}%</b>"
            elif difference < 0:
                market_line += f"\n🟠 Выше средней на <b>{abs(difference)}%</b>"
            else:
                market_line += "\n⚪ На уровне средней цены"
        parts.extend(["", market_line])

    details: list[str] = []
    if location:
        details.append(f"📍 {location}")
    if summary:
        details.append(f"ℹ️ {summary[:180]}")
    if listed and not compact:
        details.append(f"🕒 Опубликовано: {listed}")
    if details:
        parts.extend(["", *details])

    if description:
        parts.extend(["", "<b>Описание</b>", description])

    source_name = "Avito" if ad.get("source") == SOURCE_AVITO else "Kufar"
    parts.extend(["", f'🔗 <a href="{link}">Открыть на {source_name}</a>'])
    return "\n".join(parts)

def format_status(user: dict) -> str:
    active = "🟢 включена" if user.get("active") else "⏸ на паузе"
    keywords = user.get("keywords") or []
    kw = ", ".join(keywords) if keywords else "не выбраны"
    mem_vols = user.get("memory_volumes") or ["64"]
    mem = ", ".join(format_memory_volume(v) for v in mem_vols)
    max_price = user.get("max_price") or 0
    sent = user.get("sent_count", 0)
    role = "VIP 💎" if user.get("role") == "vip" else "Обычный"
    condition = {
        "any": "Любое состояние",
        "good": "Хорошее и лучше",
        "new": "Только новое",
    }.get(str(user.get("condition_filter") or "any"), "Любое состояние")
    vip_until = int(user.get("vip_until") or 0)
    vip_until_text = format_local_datetime(vip_until, fmt="%d.%m.%Y в %H:%M") if vip_until > 0 else "—"

    vip_feed = ""
    if user.get("role") == "vip":
        mode = user.get("vip_feed_mode") or "normal"
        labels = {
            "below_market": "ниже рынка",
            "exchange": "только обмен",
            "ideal": "идеальные",
            "negotiable": "договорная цена",
        }
        if mode in labels:
            vip_feed = f"\n🎯 <b>Режим VIP:</b> {labels[mode]}"

    paused = "\n\n💡 <i>Поиск приостановлен. Включи уведомления в главном меню.</i>" if not user.get("active") else ""

    cid = user.get("chat_id")
    un = (user.get("username") or "").strip()
    if un:
        uq = _esc(un)
        username_line = f'🆔 <b>Telegram:</b> <a href="https://t.me/{uq}">@{uq}</a>\n'
    elif cid is not None:
        cid_i = int(cid)
        username_line = f'🆔 <b>Telegram:</b> <a href="tg://user?id={cid_i}">профиль</a>\n'
    else:
        username_line = "🆔 <b>Telegram:</b> —\n"

    return (
        "👤 <b>Профиль Kufi</b>\n"
        "┈┈┈┈┈┈┈┈┈┈\n"
        f"{username_line}"
        f"💎 <b>Тариф:</b> {role}\n"
        f"⭐ <b>VIP до:</b> {vip_until_text}\n"
        f"🔔 <b>Уведомления:</b> {active}\n"
        f"💰 <b>Бюджет:</b> {format_price(max_price)}\n"
        f"✨ <b>Состояние:</b> {_esc(condition)}\n"
        f"📦 <b>Категория:</b> {_esc(category_label(user.get('product_category')))}\n"
        f"💾 <b>Память:</b> {_esc(mem)}\n"
        f"📍 <b>Город:</b> {_esc(user_city_label(user))}\n"
        f"🔎 <b>Модели:</b> {_esc(kw)}\n"
        f"📨 <b>Получено объявлений:</b> {sent}"
        f"{vip_feed}{paused}"
    )

