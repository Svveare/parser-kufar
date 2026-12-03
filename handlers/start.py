"""Старт, рефералка."""
import logging

from aiogram import Bot, F, Router
from aiogram.filters import CommandStart, StateFilter
from aiogram.types import CallbackQuery
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, InlineKeyboardButton, InlineKeyboardMarkup, FSInputFile
from pathlib import Path

from config import REFERRAL_VIP_DAYS_PER_FRIEND
from db import add_user, get_user, process_referral_signup
from bot_ui import home_keyboard, home_text, country_keyboard
from handlers.helpers import actor_user_id, is_admin

log = logging.getLogger(__name__)
router = Router()


def extract_referral_code(text: str | None) -> str | None:
    if not text:
        return None
    parts = text.split(maxsplit=1)
    if len(parts) < 2:
        return None
    payload = parts[1].strip()
    if payload.lower().startswith("ref_"):
        return payload[4:].strip()
    return None


async def present_home(
    msg: Message,
    state: FSMContext,
    *,
    bot: Bot | None = None,
) -> None:
    """Главное меню: регистрация при первом обращении и показ home."""
    await state.clear()
    chat_id = msg.chat.id
    un = msg.from_user.username if msg.from_user else None
    is_new = add_user(chat_id, username=un)
    if is_new:
        ref_code = extract_referral_code(msg.text)
        referrer_id = (
            process_referral_signup(chat_id, ref_code) if ref_code else None
        )
        if referrer_id is not None and bot is not None:
            try:
                await bot.send_message(
                    referrer_id,
                    "🎁 <b>Приглашение сработало!</b>\n"
                    f"На твой счёт начислено <b>+{REFERRAL_VIP_DAYS_PER_FRIEND} дней VIP</b>.\n\n"
                    "Спасибо, что рекомендуешь Kufi.",
                    parse_mode=ParseMode.HTML,
                )
            except TelegramForbiddenError:
                pass
    user = get_user(chat_id)
    uid = actor_user_id(msg)
    if is_new:
        caption = (
            "<b>Kufi — выгодные предложения без ручного поиска</b>\n\n"
            "Выбери модели и город. Бот будет автоматически отслеживать новые объявления, "
            "а ты сможешь сохранять интересные варианты и следить за изменением цены.\n\n"
            "Настройка займёт пару минут."
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Начать настройку →", callback_data="onboarding:begin")]])
        assets_dir = Path(__file__).resolve().parents[1] / "assets"
        image_path = assets_dir / "kufi-welcome-banner.png"
        if not image_path.is_file():
            image_path = assets_dir / "onboarding-placeholder.png"
        if image_path.is_file():
            await msg.answer_photo(FSInputFile(image_path), caption=caption, reply_markup=kb, parse_mode=ParseMode.HTML)
        else:
            await msg.answer(caption, reply_markup=kb, parse_mode=ParseMode.HTML)
        return
    await msg.answer(
        home_text(user, is_new=False),
        reply_markup=home_keyboard(is_admin=is_admin(uid), user=user),
        parse_mode=ParseMode.HTML,
    )


@router.callback_query(F.data == "onboarding:begin")
async def on_onboarding_begin(cb: CallbackQuery, state: FSMContext) -> None:
    if cb.message is None:
        await cb.answer()
        return
    await state.clear()
    await state.update_data(onboarding=True)
    user = get_user(cb.message.chat.id)
    try:
        await cb.message.delete()
    except Exception:
        pass
    await cb.message.answer(
        "<b>Шаг 1 из 4 · Страна</b>\nВыбери рынок, где будем искать объявления.",
        reply_markup=country_keyboard(user, onboarding=True), parse_mode=ParseMode.HTML,
    )
    await cb.answer()


@router.message(CommandStart())
async def on_start(msg: Message, state: FSMContext, bot: Bot) -> None:
    log.debug("start chat_id=%s", msg.chat.id)
    await present_home(msg, state, bot=bot)


@router.message(F.text, ~F.text.startswith("/"), StateFilter(None))
async def on_any_text(msg: Message, state: FSMContext, bot: Bot) -> None:
    """Любой текст вне FSM → главное меню (удобнее, чем молчание)."""
    await present_home(msg, state, bot=bot)
