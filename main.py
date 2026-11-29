import asyncio
import logging
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# --- НАСТРОЙКИ ---
BOT_TOKEN = "ВАШ_ТОКЕН_ЗДЕСЬ"  # Замените на токен от @BotFather
BOT_USERNAME = "@Offers_official_nft_bot" # Замените на username вашего бота (без @)
GIFT_RECIPIENT = "@Offers_official_nft_bot" # Получатель из скриншота
GIFT_IMAGE_URL = "https://i.ibb.co/6P0Z8Xb/snoop-dogg.jpg" # Ссылка на картинку (замените на свою)

# Инициализация
logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# --- КОМАНДА /START ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer(
        f"Привет, {message.from_user.first_name}!\n\n"
        "Используй команду /create_vip, чтобы создать VIP-оффер."
    )

# --- КОМАНДА /CREATE_VIP ---
@dp.message(Command("create_vip"))
async def cmd_create_vip(message: types.Message):
    # Создаем инлайн-клавиатуру
    builder = InlineKeyboardBuilder()
    
    # 1. Зеленая кнопка (Ссылка на бота для отправки подарка)
    # Обычно ссылка ведет на бота, где открывается меню отправки подарка
    accept_url = f"https://t.me/{BOT_USERNAME}?start=send_gift"
    builder.row(InlineKeyboardButton(text="🤝 Передать", url=accept_url))
    
    # 2. Желтая кнопка (Callback для проверки)
    # Примечание: В Telegram нельзя задать цвет кнопки напрямую. 
    # Кнопки с ссылками (URL) автоматически становятся зелеными/синими,
    # а кнопки с callback_data — стандартными. 
    # На скриншоте, скорее всего, используется кастомный клиент или WebApp.
    builder.row(InlineKeyboardButton(text="⭐ Забрать 700", callback_data="check_nft_gift"))

    # Текст сообщения (как на вашем скриншоте)
    text = (
        "🎁 <b>Отправьте Snoop Dogg #232 482</b>\n"
        f"получателю {GIFT_RECIPIENT} и 700 ⭐\n"
        "автоматически пополнятся на Ваш\n"
        "аккаунт.\n\n"
        "Закроется через 58 МИНУТ"
    )

    # Отправляем фото с текстом и кнопками
    try:
        await message.answer_photo(
            photo=GIFT_IMAGE_URL,
            caption=text,
            reply_markup=builder.as_markup()
        )
    except Exception as e:
        # Если картинка не загрузилась, отправляем просто текст
        logging.error(f"Ошибка загрузки фото: {e}")
        await message.answer(text=text, reply_markup=builder.as_markup())

# --- ОБРАБОТКА ЖЕЛТОЙ КНОПКИ (ПРОВЕРКА NFT) ---
@dp.callback_query(F.data == "check_nft_gift")
async def process_check_nft(callback: CallbackQuery):
    # show_alert=True делает окно модальным (всплывающим), как вы просили
    await callback.answer(
        text="Вы еще не передали NFT, ожидаем передачу.",
        show_alert=True
    )
    
    # --- ЗДЕСЬ В БУДУЩЕМ БУДЕТ ВАША ЛОГИКА ПРОВЕРКИ ---
    # 1. Запрос к API (TON / Fragment), чтобы проверить, пришел ли NFT на кошелек.
    # 2. Если NFT пришел: 
    #    await callback.message.edit_text("Успех! 700 звезд зачислены.")
    #    (и начислить баланс в БД)

# --- ЗАПУСК БОТА ---
async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен.")
