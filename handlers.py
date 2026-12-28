import logging
from datetime import datetime

from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from aiogram.exceptions import TelegramBadRequest

from api import api
from keyboards import (
    main_menu_kb,
    cabinet_kb,
    devices_kb,
    install_kb,
    back_to_menu_kb,
    confirm_delete_kb,
)

logger = logging.getLogger(__name__)
router = Router()


def format_bytes(num: int | float) -> str:
    if not num:
        return "0 B"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(num) < 1024.0:
            return f"{num:.1f} {unit}"
        num /= 1024.0
    return f"{num:.1f} PB"


def format_date(date_str: str | None) -> str:
    if not date_str:
        return "—"
    try:
        dt = datetime.fromisoformat(str(date_str).replace("Z", "+00:00"))
        return dt.strftime("%d.%m.%Y %H:%M")
    except Exception:
        return str(date_str)[:16]


def is_active_status(status: str) -> bool:
    status = (status or "").upper()
    return status in ("ACTIVE", "ENABLED", "TRUE", "1")


async def safe_edit(message, text: str, reply_markup=None, parse_mode="HTML"):
    """edit_text без ошибки 'message is not modified'."""
    try:
        await message.edit_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e):
            raise


async def build_start_text(telegram_id: int) -> tuple[str, bool]:
    """Возвращает (текст, has_subscription)."""
    user = await api.get_user_by_telegram_id(telegram_id)

    if not user:
        text = (
            "👋 Привет!\n\n"
            "К сожалению, я не нашёл твою подписку.\n\n"
            "Возможные причины:\n"
            "• Твой Telegram ещё не привязан к аккаунту\n"
            "• Подписка ещё не создана\n\n"
            "Обратись в поддержку — они помогут."
        )
        return text, False

    info = await api.get_subscription_info(user)
    active = is_active_status(info["status"])

    if active:
        text = (
            "✅ <b>Подписка активна, вы в безопасности</b>\n\n"
            "🔒 Ваш трафик зашифрован, личные данные в безопасности.\n"
            "Подключайтесь в один клик — и пользуйтесь интернетом уверенно.\n\n"
            f"📅 Активна до: <b>{format_date(info['expire_at'])}</b>\n"
            f"👤 Логин: <code>{info['username']}</code>"
        )
    else:
        text = (
            "⚠️ <b>Подписка неактивна</b>\n\n"
            f"Статус: {info['status']}\n"
            f"Дата окончания: {format_date(info['expire_at'])}\n\n"
            "Обратитесь в поддержку для продления."
        )
    return text, True


@router.message(CommandStart())
async def cmd_start(message: Message):
    text, has_sub = await build_start_text(message.from_user.id)
    await message.answer(text, reply_markup=main_menu_kb(has_subscription=has_sub), parse_mode="HTML")


@router.message(Command("install"))
async def cmd_install(message: Message):
    user = await api.get_user_by_telegram_id(message.from_user.id)
    if not user:
        await message.answer("❌ Подписка не найдена.", reply_markup=back_to_menu_kb())
        return
    info = await api.get_subscription_info(user)
    sub_url = info["subscription_url"]
    text = (
        "📥 <b>Установка VPN</b>\n\n"
        "Для установки подписки на ваше устройство добавьте ссылку в приложение.\n\n"
    )
    if sub_url:
        text += f"🔗 Ваша ссылка:\n<code>{sub_url}</code>"
    else:
        text += "⚠️ Ссылка пока недоступна."
    await message.answer(text, reply_markup=install_kb(sub_url), parse_mode="HTML")


@router.message(Command("cabinet"))
async def cmd_cabinet(message: Message):
    user = await api.get_user_by_telegram_id(message.from_user.id)
    if not user:
        await message.answer("❌ Подписка не найдена.", reply_markup=back_to_menu_kb())
        return
    info = await api.get_subscription_info(user)
    active = is_active_status(info["status"])
    status_emoji = "✅" if active else "❌"
    status_text = "Активна" if active else "Неактивна"
    text = (
        f"🏠 <b>Личный кабинет</b>\n\n"
        f"Статус: {status_emoji} <b>{status_text}</b>\n"
        f"Активна до: <b>{format_date(info['expire_at'])}</b>\n"
        f"Логин: <code>{info['username']}</code>\n"
    )
    used = format_bytes(info["traffic_used"])
    if info["traffic_limit"]:
        text += f"\n📊 Трафик: {used} / {format_bytes(info['traffic_limit'])}"
    else:
        text += f"\n📊 Трафик: {used} / ∞"
    await message.answer(text, reply_markup=cabinet_kb(), parse_mode="HTML")


@router.message(Command("devices"))
async def cmd_devices(message: Message):
    user, devices = await _load_devices(message.from_user.id)
    if not user:
        await message.answer("❌ Подписка не найдена.", reply_markup=back_to_menu_kb())
        return
    text = _format_devices_text(devices)
    await message.answer(text, reply_markup=devices_kb(devices), parse_mode="HTML")


@router.message(Command("help"))
async def cmd_help(message: Message):
    text = (
        "🆘 <b>Помощь</b>\n\n"
        "Если у вас возникли проблемы с подключением или подпиской — "
        "напишите в поддержку.\n\n"
        "Команды бота:\n"
        "/start — главное меню\n"
        "/install — установить VPN\n"
        "/cabinet — личный кабинет\n"
        "/devices — мои устройства\n"
        "/help — эта справка"
    )
    await message.answer(text, reply_markup=back_to_menu_kb(), parse_mode="HTML")


@router.callback_query(F.data == "main_menu")
async def cb_main_menu(callback: CallbackQuery):
    await callback.answer()
    text, has_sub = await build_start_text(callback.from_user.id)
    await safe_edit(callback.message, text, reply_markup=main_menu_kb(has_subscription=has_sub))


@router.callback_query(F.data == "cabinet")
async def cb_cabinet(callback: CallbackQuery):
    await callback.answer()
    user = await api.get_user_by_telegram_id(callback.from_user.id)

    if not user:
        await safe_edit(
            callback.message,
            "❌ Подписка не найдена.\nОбратитесь в поддержку.",
            reply_markup=back_to_menu_kb(),
        )
        return

    info = await api.get_subscription_info(user)
    active = is_active_status(info["status"])

    status_emoji = "✅" if active else "❌"
    status_text = "Активна" if active else "Неактивна"

    text = (
        f"🏠 <b>Личный кабинет</b>\n\n"
        f"Статус: {status_emoji} <b>{status_text}</b>\n"
        f"Активна до: <b>{format_date(info['expire_at'])}</b>\n"
        f"Логин: <code>{info['username']}</code>\n"
    )

    # Показываем трафик всегда (0 = безлимит)
    used = format_bytes(info["traffic_used"])
    if info["traffic_limit"]:
        text += f"\n📊 Трафик: {used} / {format_bytes(info['traffic_limit'])}"
    else:
        text += f"\n📊 Трафик: {used} / ∞"

    await safe_edit(callback.message, text, reply_markup=cabinet_kb())


@router.callback_query(F.data == "install_vpn")
async def cb_install(callback: CallbackQuery):
    await callback.answer()
    user = await api.get_user_by_telegram_id(callback.from_user.id)

    if not user:
        await safe_edit(
            callback.message,
            "❌ Подписка не найдена.",
            reply_markup=back_to_menu_kb(),
        )
        return

    info = await api.get_subscription_info(user)
    sub_url = info["subscription_url"]

    text = (
        "📥 <b>Установка VPN</b>\n\n"
        "Для установки подписки на ваше устройство выберите приложение "
        "и добавьте ссылку подписки.\n\n"
    )

    if sub_url:
        text += f"🔗 Ваша ссылка:\n<code>{sub_url}</code>\n\n"
        text += "Нажмите кнопку ниже, чтобы открыть её."
    else:
        text += "⚠️ Ссылка на подписку пока недоступна. Обратитесь в поддержку."

    await safe_edit(callback.message, text, reply_markup=install_kb(sub_url))


async def _load_devices(telegram_id: int) -> tuple[dict | None, list]:
    """Возвращает (user, devices)."""
    user = await api.get_user_by_telegram_id(telegram_id)
    if not user:
        return None, []
    user_uuid = str(user.get("uuid") or user.get("id") or "")
    devices = []
    if user_uuid:
        raw = await api.get_user_hwid_devices(user_uuid)
        if isinstance(raw, list):
            devices = raw
        elif isinstance(raw, dict):
            devices = (
                raw.get("devices")
                or raw.get("data")
                or raw.get("response")
                or raw.get("items")
                or []
            )
            if not isinstance(devices, list):
                devices = []
    return user, devices


def _format_devices_text(devices: list) -> str:
    if not devices:
        return (
            "📱 <b>Активные устройства</b>\n\n"
            "Устройства пока не обнаружены.\n"
            "Они появятся после первого подключения через приложение, "
            "которое поддерживает HWID.\n\n"
            "Лимит обычно 5 устройств — удаляй ненужные, чтобы подключить новое."
        )
    text = f"📱 <b>Активные устройства</b> ({len(devices)})\n\n"
    for i, dev in enumerate(devices[:15], 1):
        if not isinstance(dev, dict):
            text += f"{i}. {dev}\n"
            continue
        platform = dev.get("platform") or dev.get("os") or ""
        model = (
            dev.get("deviceModel")
            or dev.get("model")
            or dev.get("deviceName")
            or dev.get("name")
            or ""
        )
        hwid = str(dev.get("hwid") or dev.get("id") or "")
        last_seen = format_date(
            dev.get("updatedAt")
            or dev.get("updated_at")
            or dev.get("lastSeen")
            or dev.get("createdAt")
        )
        title = model or platform or (hwid[:16] + "…" if len(hwid) > 16 else hwid) or "Устройство"
        text += f"{i}. <b>{title}</b>"
        if platform and model:
            text += f" ({platform})"
        elif platform and not model:
            text += f" ({platform})"
        if last_seen != "—":
            text += f"\n    └ {last_seen}"
        text += "\n"
    text += "\nНажми на устройство ниже, чтобы удалить его."
    return text


@router.callback_query(F.data == "devices")
async def cb_devices(callback: CallbackQuery):
    await callback.answer()
    user, devices = await _load_devices(callback.from_user.id)
    if not user:
        await safe_edit(
            callback.message,
            "❌ Подписка не найдена.",
            reply_markup=back_to_menu_kb(),
        )
        return
    text = _format_devices_text(devices)
    await safe_edit(callback.message, text, reply_markup=devices_kb(devices))


@router.callback_query(F.data.startswith("del_dev:"))
async def cb_del_dev_ask(callback: CallbackQuery):
    """Спросить подтверждение удаления одного устройства."""
    await callback.answer()
    idx = callback.data.split(":")[1]
    text = (
        f"🗑 <b>Удалить устройство #{int(idx) + 1}?</b>\n\n"
        "После удаления это устройство сможет заново подключиться "
        "(если не превышен лимит)."
    )
    from keyboards import confirm_delete_kb
    await safe_edit(callback.message, text, reply_markup=confirm_delete_kb(f"del_dev:{idx}"))


@router.callback_query(F.data == "del_all_dev")
async def cb_del_all_ask(callback: CallbackQuery):
    await callback.answer()
    text = (
        "🗑 <b>Удалить ВСЕ устройства?</b>\n\n"
        "Все текущие подключения будут сброшены. "
        "Устройства смогут подключиться заново."
    )
    from keyboards import confirm_delete_kb
    await safe_edit(callback.message, text, reply_markup=confirm_delete_kb("del_all_dev"))


@router.callback_query(F.data.startswith("confirm:"))
async def cb_confirm_delete(callback: CallbackQuery):
    # Сразу отвечаем, чтобы Telegram не ругался на timeout
    await callback.answer("Удаляю…")

    action = callback.data[len("confirm:"):]  # del_dev:N  или  del_all_dev

    user, devices = await _load_devices(callback.from_user.id)
    if not user:
        await safe_edit(callback.message, "❌ Подписка не найдена.", reply_markup=back_to_menu_kb())
        return

    user_uuid = str(user.get("uuid") or user.get("id") or "")
    result_msg = ""

    if action == "del_all_dev":
        ok = await api.delete_all_hwid_devices(user_uuid)
        result_msg = "✅ Все устройства удалены." if ok else "❌ Не удалось удалить. Нужен Write на Hwid User Devices в API-токене."
    elif action.startswith("del_dev:"):
        try:
            idx = int(action.split(":")[1])
        except ValueError:
            idx = -1
        if 0 <= idx < len(devices):
            dev = devices[idx]
            import json
            print("DELETING DEVICE:", json.dumps(dev, ensure_ascii=False, default=str)[:500])
            ok = await api.delete_hwid_device(dev, user_uuid)
            name = (
                dev.get("deviceModel")
                or dev.get("model")
                or dev.get("deviceName")
                or dev.get("platform")
                or "устройство"
            )
            result_msg = f"✅ Удалено: {name}" if ok else "❌ Не удалось удалить. Нужен Write на Hwid User Devices."
        else:
            result_msg = "❌ Устройство не найдено (список изменился). Нажми Обновить."

    # Обновляем список
    user, devices = await _load_devices(callback.from_user.id)
    text = _format_devices_text(devices)
    if result_msg:
        text = result_msg + "\n\n" + text
    await safe_edit(callback.message, text, reply_markup=devices_kb(devices))


@router.callback_query(F.data == "help")
async def cb_help(callback: CallbackQuery):
    await callback.answer()
    text = (
        "🆘 <b>Помощь</b>\n\n"
        "Если у вас возникли проблемы с подключением или подпиской — "
        "напишите в поддержку.\n\n"
        "Мы поможем:\n"
        "• Настроить приложение\n"
        "• Восстановить доступ\n"
        "• Ответить на любые вопросы"
    )
    await safe_edit(callback.message, text, reply_markup=back_to_menu_kb())


@router.callback_query(F.data == "how_to_install")
async def cb_how_to_install(callback: CallbackQuery):
    await callback.answer()
    text = (
        "❓ <b>Как установить</b>\n\n"
        "1. Скачайте одно из приложений:\n"
        "   • <b>Happ</b> / <b>Streisand</b> (iOS)\n"
        "   • <b>v2rayNG</b> / <b>Hiddify</b> (Android)\n"
        "   • <b>Hiddify</b> / <b>Clash Verge</b> (Windows / macOS)\n\n"
        "2. Нажмите «Открыть ссылку подписки» выше\n"
        "   или скопируйте ссылку и добавьте её в приложение.\n\n"
        "3. Подключитесь и пользуйтесь!"
    )
    await safe_edit(callback.message, text, reply_markup=back_to_menu_kb())
