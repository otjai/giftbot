import asyncio
import os
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message

BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(Command("start"))
async def start(message: Message):
    await message.answer("ЭТО ТЕСТОВЫЙ БОТ. Я РАБОТАЮ!")

@dp.message(Command("createbot"))
async def createbot(message: Message):
    await message.answer("КОМАНДА CREATEBOT РАБОТАЕТ!")

async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
