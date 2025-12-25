from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import CommandStart
import logging

router = Router()
logger = logging.getLogger(__name__)

@router.message(CommandStart())
async def cmd_start(message: Message):
    welcome_text = """
🎁 Добро пожаловать в бот для создания вишлистов!

Я помогу вам создать список желаемых подарков и поделиться им с друзьями.

📋 Что я умею:
• Создавать Google таблицу с вашими подарками
• Автоматически добавлять товары по ссылкам
• Управлять приоритетом подарков

🛍️ Просто отправьте мне ссылку на товар с:
• Wildberries
• OZON
• Яндекс Маркет

Начните с отправки ссылки на товар! 🎯
"""
    await message.answer(welcome_text)