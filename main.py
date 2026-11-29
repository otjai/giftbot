import asyncio
import logging
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# --- НАСТРОЙКИ (ЗАМЕНИТЕ ЭТИ СТРОКИ) ---
BOT_TOKEN = "ВАШ_ТОКЕН_ЗДЕСЬ"       # Токен от @BotFather
BOT_USERNAME = "your_bot_username"  # Юзернейм вашего бота (без @)
GIFT_RECIPIENT = "@Gift_3330"       # Получатель подарка
DEFAULT_IMAGE_URL = "https://i.ibb.co/6P0Z8Xb/snoop-dogg.jpg" # Ссылка на картинку по умолчанию

# Инициализация
logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# --- КОМАНДА /START ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer(
        f"Привет, {message.from_user.first_name}!\n\n"
        "Чтобы создать оффер, напиши:\n"
        "<code>/create_vip Название NFT</code>\n\n"
        "Пример:\n"
        "<code>/create_vip Snoop Dogg #232482</code>"
    )

# --- КОМАНДА /CREATE_VIP (ДИНАМИЧЕСКОЕ СОЗДАНИЕ ОФФЕРА) ---
@dp.message(Command("create_vip"))
async def cmd_create_vip(message: types.Message):
    # Получаем аргументы после команды (название NFT)
    command_args = message.text.split(maxsplit=1)
    
    if len(command_args) < 2:
        await message.answer(
            "⚠️ <b>Ошибка!</b>\n"
            "Вы не указали название NFT.\n\n"
            "Правильный формат:\n"
            "<code>/create_vip Название NFT</code>\n\n"
            "Пример:\n"
            "<code>/create_vip Snoop Dogg #232482</code>"
        )
        return

    nft_name = command_args[1] # Например: "Snoop Dogg #232482"

    # Создаем инлайн-клавиатуру
    builder = InlineKeyboardBuilder()
    
    # 1. Верхняя кнопка "Передать"
    share_url = f"https://t.me/{BOT_USERNAME}?start=send_gift"
    builder.row(InlineKeyboardButton(text="↗ Передать", url=share_url))
    
    # 2. Нижняя кнопка "Забрать 700" (зеленая в клиенте Telegram)
    # Мы передаем название NFT в callback_data, чтобы при нажатии знать, что проверять
    # Внимание: callback_data имеет лимит 64 байта, поэтому передаем только ID или короткое название
    builder.row(InlineKeyboardButton(text="⭐ Забрать 700", callback_data=f"check_nft_{nft_name[:40]}"))

    # Текст сообщения (динамический)
    text = (
        f"🎁 <b>Отправьте {nft_name}</b>\n"
        f"получателю {GIFT_RECIPIENT} и 700 ⭐\n"
        "автоматически пополнятся на Ваш\n"
        "аккаунт.\n\n"
        "<i>Закроется через 58 МИНУТ</i>"
    )

    # Отправляем фото с текстом и кнопками
    try:
        await message.answer_photo(
            photo=DEFAULT_IMAGE_URL, # Картинка остается стандартной (заглушка)
            caption=text,
            reply_markup=builder.as_markup()
        )
    except Exception as e:
        logging.error(f"Ошибка загрузки фото: {e}")
        await message.answer(text=text, reply_markup=builder.as_markup())

# --- ОБРАБОТКА НАЖАТИЯ НА КНОПКУ "ЗАБРАТЬ 700" ---
# Ловим все callback'и, начинающиеся на "check_nft_"
@dp.callback_query(F.data.startswith("check_nft_"))
async def process_check_nft(callback: CallbackQuery):
    # Достаем название NFT из callback_data
    nft_name = callback.data.replace("check_nft_", "")
    
    # Показываем всплывающее окно
    await callback.answer(
        text=f"Вы еще не передали {nft_name}, ожидаем передачу.",
        show_alert=True
    )
    
    # --- ЛОГИКА ПРОВЕРКИ NFT ---
    # Здесь в будущем вы будете делать запрос к TON API:
    # Проверять, перевел ли пользователь NFT с именем nft_name на кошелек GIFT_RECIPIENT.
    # Если перевел - начислять звезды и менять текст сообщения.

# --- ЗАПУСК БОТА ---
async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен.")
