from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import settings


def main_menu_kb(has_subscription: bool = True) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if has_subscription:
        builder.row(
            InlineKeyboardButton(text="📥 Установить VPN", callback_data="install_vpn"),
        )
        builder.row(
            InlineKeyboardButton(text="🏠 Личный кабинет", callback_data="cabinet"),
        )
        builder.row(
            InlineKeyboardButton(text="📱 Активные устройства", callback_data="devices"),
        )

    builder.row(
        InlineKeyboardButton(text="🆘 Помощь", callback_data="help"),
    )

    if settings.SUPPORT_URL or settings.SUPPORT_USERNAME:
        support_url = settings.SUPPORT_URL or f"https://t.me/{settings.SUPPORT_USERNAME.lstrip('@')}"
        builder.row(
            InlineKeyboardButton(text="💬 Написать в поддержку", url=support_url),
        )

    return builder.as_markup()


def cabinet_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📥 Установить VPN", callback_data="install_vpn"),
    )
    builder.row(
        InlineKeyboardButton(text="📱 Активные устройства", callback_data="devices"),
    )
    builder.row(
        InlineKeyboardButton(text="🔄 Обновить", callback_data="cabinet"),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Вернуться в меню", callback_data="main_menu"),
    )
    return builder.as_markup()


def devices_kb(devices: list | None = None) -> InlineKeyboardMarkup:
    """
    Клавиатура устройств.
    Для каждого устройства — кнопка удаления.
    callback_data: del_dev:{index}  (индекс в списке, чтобы не светить uuid)
    """
    builder = InlineKeyboardBuilder()

    if devices:
        for i, dev in enumerate(devices[:10]):
            if not isinstance(dev, dict):
                continue
            model = (
                dev.get("deviceModel")
                or dev.get("model")
                or dev.get("deviceName")
                or dev.get("name")
                or ""
            )
            platform = dev.get("platform") or ""
            label = model or platform or f"Устройство {i + 1}"
            if len(label) > 28:
                label = label[:25] + "…"
            builder.row(
                InlineKeyboardButton(
                    text=f"🗑 {label}",
                    callback_data=f"del_dev:{i}",
                )
            )
        builder.row(
            InlineKeyboardButton(text="🗑 Удалить все", callback_data="del_all_dev"),
        )

    builder.row(
        InlineKeyboardButton(text="🔄 Обновить", callback_data="devices"),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="cabinet"),
    )
    return builder.as_markup()


def install_kb(sub_url: str | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if sub_url:
        builder.row(
            InlineKeyboardButton(text="🔗 Открыть ссылку подписки", url=sub_url),
        )
    builder.row(
        InlineKeyboardButton(text="❓ Как установить?", callback_data="how_to_install"),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="cabinet"),
    )
    return builder.as_markup()


def back_to_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="◀️ Вернуться в меню", callback_data="main_menu"),
    )
    return builder.as_markup()


def confirm_delete_kb(action: str) -> InlineKeyboardMarkup:
    """action = del_dev:N  или  del_all_dev"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"confirm:{action}"),
        InlineKeyboardButton(text="❌ Отмена", callback_data="devices"),
    )
    return builder.as_markup()
