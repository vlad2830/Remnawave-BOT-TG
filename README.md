# Remnawave-BOT-TG
Базовый бот для интеграции с Remnawave

# Remnawave Client Bot

Простой Telegram-бот для клиентов Remnawave — личный кабинет без оплаты.

## Возможности

- Показывает статус подписки и дату окончания
- Кнопка «Установить VPN» + ссылка на подписку
- Список активных устройств (HWID)
- Кнопка помощи / поддержки
- Интерфейс в стиле твоих скринов

## Быстрый старт

### 1. Создай бота

1. Напиши [@BotFather](https://t.me/BotFather)
2. `/newbot` → получи `BOT_TOKEN`

### 2. Создай API-токен в Remnawave

В панели: **Настройки → API Tokens → Создать**

Нужные права (только **Read**):
- Users
- Hwid User Devices
- Subscriptions

### 3. Привяжи Telegram ID клиентам

В карточке пользователя в панели обязательно укажи его **Telegram ID**.  
Без этого бот не сможет найти подписку.

### 4. Настройка

```bash
cd remnawave-client-bot
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Отредактируй .env
```

Пример `.env`:

```env
BOT_TOKEN=123456:ABC-DEF...
REMNAWAVE_BASE_URL=https://panel.твой-домен.com
REMNAWAVE_TOKEN=твой_api_токен

SUPPORT_USERNAME=твой_саппорт
# или
SUPPORT_URL=https://t.me/твой_саппорт
```

### 5. Запуск

```bash
python main.py
```

## Структура

```
remnawave-client-bot/
├── main.py          # Точка входа
├── config.py        # Настройки из .env
├── api.py           # Работа с Remnawave API
├── handlers.py      # Обработчики команд и кнопок
├── keyboards.py     # Клавиатуры
├── requirements.txt
└── .env.example
```

## Важно

- Бот ищет пользователя **строго по Telegram ID**.  
  Если ID не прописан в панели — бот скажет «подписка не найдена».
- API-эндпоинты могут немного отличаться в разных версиях панели.  
  В `api.py` есть несколько fallback-вариантов.
- Если что-то не работает — смотри логи и пиши, разберёмся.
