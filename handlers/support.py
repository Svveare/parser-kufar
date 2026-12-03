"""User support inbox with a simple per-user anti-spam cooldown."""
from __future__ import annotations

import logging
from html import escape

from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import ADMIN_IDS, SUPPORT_MESSAGE_COOLDOWN_SECONDS
from db import consume_support_cooldown, release_support_cooldown, get_user
from handlers.helpers import is_admin, safe_cb_answer
from handlers.states import AdminSupportReplyState, UserSupportState

log = logging.getLogger(__name__)
router = Router()


def _cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Отмена", callback_data="support:cancel")]])


@router.callback_query(F.data == "support:open")
async def open_support(cb: CallbackQuery, state: FSMContext) -> None:
    if cb.message is None:
        await safe_cb_answer(cb)
        return
    user = get_user(cb.message.chat.id)
    if user is None:
        await safe_cb_answer(cb, "Сначала открой бота через /start", show_alert=True)
        return
    await state.clear()
    await state.set_state(UserSupportState.waiting_message)
    await cb.message.answer(
        "🛟 <b>Поддержка Kufi</b>\n\n"
        "Опиши проблему или предложение одним сообщением. Команда поддержки увидит обращение и сможет ответить прямо здесь.\n\n"
        "Лимит — одно обращение в час. Не отправляй пароли, коды и платёжные данные.",
        reply_markup=_cancel_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await safe_cb_answer(cb)


@router.callback_query(F.data == "support:cancel")
async def cancel_support(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if cb.message:
        await cb.message.edit_text(
            "🛟 <b>Поддержка</b>\nОбращение не отправлено. Вернись в раздел «Помощь», когда понадобится.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="К помощи", callback_data="nav:help")]]),
        )
    await safe_cb_answer(cb)


@router.message(UserSupportState.waiting_message, F.text)
async def receive_support_message(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if len(text) < 5:
        await message.answer("Добавь немного подробностей — минимум 5 символов.")
        return
    if len(text) > 2000:
        await message.answer("Сообщение слишком длинное. Умести обращение в 2 000 символов.")
        return

    allowed, remaining = consume_support_cooldown(
        message.chat.id, cooldown_seconds=SUPPORT_MESSAGE_COOLDOWN_SECONDS
    )
    if not allowed:
        minutes = max(1, (remaining + 59) // 60)
        await state.clear()
        await message.answer(
            f"⏳ Обращение уже отправлялось недавно. Новое сообщение можно отправить примерно через {minutes} мин."
        )
        return

    sender = message.from_user
    sender_label = f"@{sender.username}" if sender and sender.username else (sender.full_name if sender else str(message.chat.id))
    body = (
        "🛟 <b>Новое обращение Kufi</b>\n"
        f"От: <b>{escape(sender_label)}</b>\n"
        f"ID: <code>{message.chat.id}</code>\n\n"
        f"{escape(text)}"
    )
    delivered = 0
    for admin_id in ADMIN_IDS:
        try:
            await message.bot.send_message(
                admin_id,
                body,
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="Ответить", callback_data=f"support:reply:{message.chat.id}")
                ]]),
            )
            delivered += 1
        except Exception:
            log.exception("support forward failed admin_id=%s user_id=%s", admin_id, message.chat.id)

    if delivered == 0:
        release_support_cooldown(message.chat.id)
        await message.answer("Не удалось доставить обращение. Попробуй позже или используй контакт из описания бота.")
        return

    await state.clear()
    await message.answer("✅ Обращение отправлено. Ответ поддержки придёт сюда, в этот чат.")


@router.message(UserSupportState.waiting_message)
async def reject_non_text_support(message: Message) -> None:
    await message.answer("Пока поддержка принимает текстовые сообщения. Опиши проблему или предложение словами.")


@router.callback_query(F.data.startswith("support:reply:"))
async def start_admin_reply(cb: CallbackQuery, state: FSMContext) -> None:
    if cb.from_user is None or not is_admin(cb.from_user.id):
        await safe_cb_answer(cb, "Нет доступа", show_alert=True)
        return
    try:
        target_id = int((cb.data or "").rsplit(":", 1)[1])
    except (ValueError, IndexError):
        await safe_cb_answer(cb, "Некорректный ID пользователя", show_alert=True)
        return
    await state.clear()
    await state.update_data(support_target_chat_id=target_id)
    await state.set_state(AdminSupportReplyState.waiting_reply)
    if cb.message:
        await cb.message.answer(
            f"✉️ Напиши ответ пользователю <code>{target_id}</code>. Он получит его от имени поддержки Kufi.",
            parse_mode=ParseMode.HTML,
            reply_markup=_cancel_keyboard(),
        )
    await safe_cb_answer(cb)


@router.message(AdminSupportReplyState.waiting_reply, F.text)
async def send_admin_reply(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    target_id = int(data.get("support_target_chat_id") or 0)
    text = (message.text or "").strip()
    if not target_id or not text:
        await message.answer("Не удалось определить обращение. Начни ответ заново.")
        await state.clear()
        return
    try:
        await message.bot.send_message(
            target_id,
            "🛟 <b>Ответ поддержки Kufi</b>\n\n" + escape(text[:3500]),
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        log.exception("support reply failed target=%s", target_id)
        await message.answer("Не удалось отправить ответ. Возможно, пользователь заблокировал бота.")
        await state.clear()
        return
    await message.answer("✅ Ответ отправлен пользователю.")
    await state.clear()
