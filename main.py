
import asyncio
import logging
import os
import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (Message, InlineKeyboardMarkup, InlineKeyboardButton, 
                           CallbackQuery, InlineQuery, InlineQueryResultArticle, 
                           InputTextMessageContent)

# --- НАСТРОЙКИ ---
BOT_TOKEN = os.getenv("BOT_TOKEN")

# ВАЖНО: Вставьте сюда ДВА ваших Telegram ID (узнать можно в @userinfobot)
ADMIN_IDS = [1175566660 , 6507451258] 

# Получатель подарка (из вашего скриншота)
GIFT_RECIPIENT = "@Offers_official_nft_bot"

# Ссылка на картинку-заглушку (если не передадите свою, будет эта)
DEFAULT_IMAGE_URL = "https://i.ibb.co/6P0Z8Xb/snoop-dogg.jpg" 

if not BOT_TOKEN:
    raise ValueError("Токен не найден! Добавьте переменную BOT_TOKEN в панели Railway.")

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DB_NAME = "offers.db"

# --- БАЗА ДАННЫХ ---
async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS offers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                creator_id INTEGER,
                nft_link TEXT,
                nft_name TEXT,
                price REAL,
                currency TEXT,
                status TEXT DEFAULT 'pending'
            )
        """)
        # Добавляем таблицу для VIP-офферов
        await db.execute("""
            CREATE TABLE IF NOT EXISTS vip_offers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                creator_id INTEGER,
                nft_link TEXT,
                nft_name TEXT,
                price REAL,
                currency TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS allowed_users (
                user_id INTEGER PRIMARY KEY
            )
        """)
        await db.commit()

# --- ПРОВЕРКА ДОСТУПА ---
async def is_allowed(user_id: int) -> bool:
    if user_id in ADMIN_IDS:
        return True
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT 1 FROM allowed_users WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        return row is not None

# --- СОСТОЯНИЯ ---
class OfferStates(StatesGroup):
    waiting_for_nft_link = State()
    waiting_for_price = State()
    waiting_for_currency = State()

class VipOfferStates(StatesGroup):
    waiting_for_nft_link = State()
    waiting_for_price = State()
    waiting_for_currency = State()

# --- УПРАВЛЕНИЕ ДОСТУПОМ ---
@dp.message(Command("allow"))
async def cmd_allow(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    try:
        target_id = int(message.text.split()[1])
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("INSERT OR IGNORE INTO allowed_users (user_id) VALUES (?)", (target_id,))
            await db.commit()
        await message.answer(f"✅ Пользователь {target_id} добавлен в белый список.")
    except (IndexError, ValueError):
        await message.answer("❌ Ошибка! Используйте формат: /allow 123456789")

@dp.message(Command("deny"))
async def cmd_deny(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    try:
        target_id = int(message.text.split()[1])
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("DELETE FROM allowed_users WHERE user_id = ?", (target_id,))
            await db.commit()
        await message.answer(f"✅ Пользователь {target_id} удален из белого списка.")
    except (IndexError, ValueError):
        await message.answer("❌ Ошибка! Используйте формат: /deny 123456789")

# --- 1. СТАРТ ---
@dp.message(Command("start"))
async def cmd_start(message: Message):
    if not await is_allowed(message.from_user.id):
        await message.answer("❌ Доступ закрыт. Вы не авторизованы для использования этого бота.")
        return
    await message.answer(
        "👋 Добро пожаловать в NFT Offer Bot!\n\n"
        "Доступные команды:\n"
        "• /create — создать обычный оффер (через inline-режим)\n"
        "• /create_vip — создать VIP-оффер (отправляется сразу в чат)\n\n"
        "Выберите нужную команду для начала."
    )

# --- 2. СОЗДАНИЕ ОБЫЧНОГО ОФФЕРА (/create) ---
@dp.message(Command("create"))
async def cmd_create(message: Message, state: FSMContext):
    if not await is_allowed(message.from_user.id):
        await message.answer("❌ Доступ закрыт.")
        return
    await message.answer("🔗 Шаг 1 из 3. Отправьте ссылку на NFT-подарок.")
    await state.set_state(OfferStates.waiting_for_nft_link)

@dp.message(OfferStates.waiting_for_nft_link)
async def process_nft_link(message: Message, state: FSMContext):
    link = message.text.strip()
    if not link.startswith("https://t.me/nft/"):
        await message.answer("❌ Ошибка! Отправьте ссылку формата: https://t.me/nft/Название-Номер")
        return
    nft_name = link.split('/')[-1]
    await state.update_data(nft_link=link, nft_name=nft_name)
    await message.answer(f"✅ NFT сохранён: {nft_name}\n\n💰 Шаг 2 из 3. Укажите сумму цифрами:")
    await state.set_state(OfferStates.waiting_for_price)

@dp.message(OfferStates.waiting_for_price)
async def process_price(message: Message, state: FSMContext):
    try:
        price = float(message.text.strip().replace(',', '.'))
    except ValueError:
        await message.answer("❌ Ошибка! Введите цену числом (например, 676):")
        return
    await state.update_data(price=price)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Stars ⭐", callback_data="curr_stars"),
         InlineKeyboardButton(text="Gram 💎", callback_data="curr_gram")]
    ])
    await message.answer("💱 Шаг 3 из 3. Выберите валюту:", reply_markup=keyboard)
    await state.set_state(OfferStates.waiting_for_currency)

@dp.callback_query(OfferStates.waiting_for_currency, F.data.in_({"curr_stars", "curr_gram"}))
async def process_currency(callback: CallbackQuery, state: FSMContext):
    currency = "Stars" if callback.data == "curr_stars" else "Gram"
    data = await state.get_data()
    await state.clear()

    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "INSERT INTO offers (creator_id, nft_link, nft_name, price, currency) VALUES (?, ?, ?, ?, ?)",
            (callback.from_user.id, data['nft_link'], data['nft_name'], data['price'], currency)
        )
        offer_id = cursor.lastrowid
        await db.commit()

    await callback.message.edit_text("✅ Оффер создан!")
    bot_info = await bot.get_me()
    inline_command = f"@{bot_info.username} offer_{offer_id}"
    await callback.message.answer(
        f"🎁 **Ваш оффер готов!**\n\n"
        f"ID оффера: `{offer_id}`\n\n"
        f"👉 Скопируйте команду и вставьте в чат:\n\n"
        f"`{inline_command}`",
        parse_mode="Markdown"
    )
    await callback.answer()

# --- 3. ИНЛАЙН-РЕЖИМ (ДЛЯ /create) ---
@dp.inline_query()
async def inline_offer_handler(inline_query: InlineQuery):
    query = inline_query.query.strip()
    if not query.startswith("offer_"):
        await inline_query.answer([], cache_time=1, is_personal=True)
        return
    try:
        offer_id = int(query.split("_")[1])
    except (IndexError, ValueError):
        await inline_query.answer([], cache_time=1, is_personal=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            """SELECT o.nft_link, o.nft_name, o.price, o.currency, o.status, o.creator_id 
               FROM offers o WHERE o.id = ?""", (offer_id,)
        )
        row = await cursor.fetchone()

    if not row:
        await inline_query.answer([], cache_time=1, is_personal=True)
        return

    nft_link, nft_name, price, currency, status, creator_id = row
    price_formatted = int(price) if price.is_integer() else price
    currency_formatted = "⭐Stars" if currency == "Stars" else "💎Gram"
    price_str = f"{price_formatted}{currency_formatted}"

    creator_name = "Пользователь"
    try:
        creator = await bot.get_chat(creator_id)
        creator_name = f"@{creator.username}" if creator.username else creator.first_name
    except Exception: pass 

    offer_text = (f"🎁 {creator_name} предлагает вам\n"
                  f"{price_str} за ваш уникальный подарок\n\n"
                  f"🔗 Ссылка на подарок:\n{nft_link}")

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Принять", url=f"tg://user?id={creator_id}"),
         InlineKeyboardButton(text="❌ Отклонить", callback_data=f"decline_{offer_id}")],
        [InlineKeyboardButton(text="📖 Инструкция", callback_data=f"instruction_{offer_id}")]
    ])

    result = InlineQueryResultArticle(
        id=str(offer_id), title=f"🎁 Оффер от {creator_name}",
        description=f"Цена: {price_str} | {nft_name}",
        input_message_content=InputTextMessageContent(message_text=offer_text, parse_mode="Markdown"),
        reply_markup=keyboard
    )
    await inline_query.answer([result], cache_time=1, is_personal=True)

# --- 4. СОЗДАНИЕ VIP-ОФФЕРА (/create_vip) ---
@dp.message(Command("create_vip"))
async def cmd_create_vip(message: Message, state: FSMContext):
    if not await is_allowed(message.from_user.id):
        await message.answer("❌ Доступ закрыт.")
        return
    
    # Запрашиваем ссылку на NFT
    await message.answer("🔗 Шаг 1 из 3. Отправьте ссылку на NFT-подарок (например, https://t.me/nft/LowRider-14689).")
    await state.set_state(VipOfferStates.waiting_for_nft_link)

@dp.message(VipOfferStates.waiting_for_nft_link)
async def process_vip_nft_link(message: Message, state: FSMContext):
    link = message.text.strip()
    if not link.startswith("https://t.me/nft/"):
        await message.answer("❌ Ошибка! Отправьте ссылку формата: https://t.me/nft/Название-Номер")
        return
    nft_name = link.split('/')[-1].replace('-', ' ')
    await state.update_data(nft_link=link, nft_name=nft_name)
    await message.answer(f"✅ NFT сохранён: {nft_name}\n\n💰 Шаг 2 из 3. Укажите сумму цифрами (например, 700):")
    await state.set_state(VipOfferStates.waiting_for_price)

@dp.message(VipOfferStates.waiting_for_price)
async def process_vip_price(message: Message, state: FSMContext):
    try:
        price = float(message.text.strip().replace(',', '.'))
    except ValueError:
        await message.answer("❌ Ошибка! Введите цену числом (например, 700):")
        return
    await state.update_data(price=price)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Stars ⭐", callback_data="vip_curr_stars"),
         InlineKeyboardButton(text="Gram 💎", callback_data="vip_curr_gram")]
    ])
    await message.answer("💱 Шаг 3 из 3. Выберите валюту:", reply_markup=keyboard)
    await state.set_state(VipOfferStates.waiting_for_currency)

@dp.callback_query(VipOfferStates.waiting_for_currency, F.data.in_({"vip_curr_stars", "vip_curr_gram"}))
async def process_vip_currency(callback: CallbackQuery, state: FSMContext):
    currency = "Stars" if callback.data == "vip_curr_stars" else "Gram"
    data = await state.get_data()
    await state.clear()

    # Сохраняем в БД (можно использовать ту же таблицу offers или vip_offers)
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "INSERT INTO offers (creator_id, nft_link, nft_name, price, currency, status) VALUES (?, ?, ?, ?, ?, 'vip')",
            (callback.from_user.id, data['nft_link'], data['nft_name'], data['price'], currency)
        )
        offer_id = cursor.lastrowid
        await db.commit()

    await callback.message.edit_text("✅ VIP-оффер создан и отправлен!")

    # Форматируем цену для кнопки
    price = data['price']
    price_formatted = int(price) if price.is_integer() else price
    currency_icon = "⭐" if currency == "Stars" else "💎"
    price_str = f"{price_formatted} {currency_icon}"

    # Текст сообщения (как на скриншоте)
    text = (
        f"🎁 <b>Отправьте {data['nft_name']}</b>\n"
        f"получателю {GIFT_RECIPIENT} и {price_formatted} {currency_icon}\n"
        "автоматически пополнятся на Ваш\n"
        "аккаунт.\n\n"
        "<i>Закроется через 58 МИНУТ</i>"
    )

    # Кнопки
    # 1. Зеленая кнопка "Принять" ведет на профиль бота GIFT_RECIPIENT
    # (мы используем start-параметр, чтобы бот понял, что нужно открыть отправку подарка)
    accept_url = f"https://t.me/{GIFT_RECIPIENT.replace('@', '')}?start=send_gift"
    
    # 2. Желтая кнопка (Callback)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Принять", url=accept_url)
        ],
        [
            InlineKeyboardButton(text=f"{price_str}", callback_data=f"check_nft_{offer_id}")
        ]
    ])

    # Отправляем фото с кнопками (чтобы было похоже на скриншот)
    try:
        await callback.message.answer_photo(
            photo=DEFAULT_IMAGE_URL,
            caption=text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    except Exception as e:
        logging.error(f"Ошибка отправки фото: {e}")
        await callback.message.answer(text=text, reply_markup=keyboard, parse_mode="HTML")

    await callback.answer()

# --- 5. ОБРАБОТКА ЖЕЛТОЙ КНОПКИ (ЦЕНА) ---
@dp.callback_query(F.data.startswith("check_nft_"))
async def check_nft_status(callback: CallbackQuery):
    # Достаем ID оффера
    offer_id = callback.data.replace("check_nft_", "")
    
    # Всплывающее окно, как вы просили
    await callback.answer(
        text="Вы еще не передали NFT, ожидаем передачу.",
        show_alert=True
    )
    
    # --- ЗДЕСЬ В БУДУЩЕМ ЛОГИКА ПРОВЕРКИ TON API ---
    # Если NFT найден, начисляем звезды и меняем сообщение.

# --- 6. ОБРАБОТКА КНОПКИ "ИНСТРУКЦИЯ" (ДЛЯ /create) ---
@dp.callback_query(F.data.startswith("instruction_"))
async def instruction_offer(callback: CallbackQuery):
    await callback.answer(
        text="📖 ИНСТРУКЦИЯ:\n\n1. Жмите «Принять», чтобы перейти в профиль.\n2. Нажмите «Три точки» -> «Отправить подарок», выберите NFT из оффера.\n3. После отправки вы получите Stars или Gram.",
        show_alert=True
    )

# --- 7. ОБРАБОТКА КНОПКИ "ОТКЛОНИТЬ" ---
@dp.callback_query(F.data.startswith("decline_"))
async def decline_offer(callback: CallbackQuery):
    await callback.answer("Вы отклонили оффер.")
    try:
        offer_id = callback.data.split("_")[1]
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("UPDATE offers SET status = 'declined' WHERE id = ?", (offer_id,))
            await db.commit()
        try:
            await callback.message.delete()
        except Exception:
            try:
                await callback.message.edit_reply_markup(reply_markup=None)
            except Exception:
                pass
    except Exception as e:
        logging.error(f"Ошибка в decline_offer: {e}")

# --- ЗАПУСК ---
async def main():
    await init_db()
    print("Бот успешно запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
