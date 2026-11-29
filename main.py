import os
import re
import asyncio
import logging

import requests
from bs4 import BeautifulSoup

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command, CommandStart
from aiogram.types import BotCommand

# --- НАСТРОЙКИ ---
# Токен теперь берется из переменных окружения Railway
API_TOKEN = os.getenv("BOT_TOKEN")

# Список каналов (без @)
CHANNELS_LIST = [
    "nft_gifts",
    "gift_exchange",
    "nft_trading",
    "star_gram",
    "gift_bot",
]

UPGRADE_KEYWORDS = ["улучшил", "улучшение", "апгрейд", "upgrade", "upgraded", "повысил"]
GIFT_KEYWORDS = ["подарок", "подарки", "gift", "gifts", "nft", "unique", "collectible"]
USERNAME_RE = re.compile(r"@[A-Za-z0-9_]{4,32}")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0 Safari/537.36"
}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Хранилище уже выданных юзернеймов (чтобы /parser каждый раз давал новых)
already_shown = set()


def looks_like_upgrade(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in UPGRADE_KEYWORDS) and any(k in low for k in GIFT_KEYWORDS)


def fetch_channel_posts(channel: str) -> list[str]:
    """Тянет последние посты из веб-превью канала"""
    url = f"https://t.me/s/{channel}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200:
            logger.warning(f"{channel}: HTTP {r.status_code}")
            return []
        soup = BeautifulSoup(r.text, "html.parser")
        posts = soup.select(".tgme_widget_message_text")
        return [p.get_text(" ", strip=True) for p in posts]
    except Exception as e:
        logger.warning(f"{channel}: {e}")
        return []


def collect_upgraders() -> list[str]:
    """
    Проходит по всем каналам, собирает юзернеймы из постов об улучшении подарков.
    """
    found = []
    seen_local = set()

    for channel in CHANNELS_LIST:
        posts = fetch_channel_posts(channel)
        for post in posts:
            if not looks_like_upgrade(post):
                continue
            for username in USERNAME_RE.findall(post):
                if username not in seen_local:
                    seen_local.add(username)
                    found.append(username)

    return found


def pick_next_batch(all_usernames: list[str], batch_size: int = 10) -> list[str]:
    """
    Берёт из общего списка те юзернеймы, которые ещё не показывали.
    Если новых меньше 10 — добивает уже показанными, чтобы всегда было 10.
    """
    global already_shown

    fresh = [u for u in all_usernames if u not in already_shown]

    if len(fresh) >= batch_size:
        batch = fresh[:batch_size]
    else:
        # добиваем старыми, которые уже показывали
        old = [u for u in all_usernames if u in already_shown]
        batch = fresh + old[: batch_size - len(fresh)]

        if not batch:
            return []

    already_shown.update(batch)
    return batch


async def cmd_start(message: types.Message):
    await message.answer(
        "Привет! Я парсер улучшений подарков.\n\n"
        "Команда /parser — выдаст 10 юзернеймов тех, кто улучшил подарки.\n"
        "Каждый раз стараюсь давать новых."
    )


async def cmd_parser(message: types.Message):
    await message.answer("🔍 Сканирую каналы и ищу улучшения подарков...")

    # Парсинг синхронный (requests), поэтому уводим в поток, чтобы не блокировать бота
    loop = asyncio.get_running_loop()
    try:
        all_usernames = await loop.run_in_executor(None, collect_upgraders)
    except Exception as e:
        logger.exception("Ошибка парсинга")
        await message.answer(f"⚠️ Ошибка при парсинге: {e}")
        return

    if not all_usernames:
        await message.answer(
            "😕 Не нашёл ни одного юзернейма в постах об улучшении подарков.\n\n"
            "Возможные причины:\n"
            "• каналы приватные или скрыли веб-превью;\n"
            "• в последних постах нет упоминаний @username;\n"
            "• посты не содержат ключевых слов об улучшении."
        )
        return

    batch = pick_next_batch(all_usernames, batch_size=10)
    if not batch:
        await message.answer("😕 Пока нечего показать.")
        return

    text = "🎁 **Юзернеймы, которые улучшили подарки:**\n\n"
    for i, username in enumerate(batch, 1):
        text += f"{i}. {username}\n"

    text += f"\n📊 Всего в базе найдено: {len(all_usernames)}"
    await message.answer(text, parse_mode="Markdown")


async def main():
    # Проверка, что токен вообще передан
    if not API_TOKEN:
        logger.error("ОШИБКА: Переменная окружения BOT_TOKEN не найдена! Добавь её в Railway.")
        return

    bot = Bot(token=API_TOKEN)
    dp = Dispatcher()

    dp.message.register(cmd_start, CommandStart())
    dp.message.register(cmd_parser, Command("parser"))

    await bot.set_my_commands([
        BotCommand(command="start", description="Начать"),
        BotCommand(command="parser", description="10 юзернеймов улучшивших подарки"),
    ])

    logger.info("Бот успешно запущен и готов к работе...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен.")
