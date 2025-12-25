from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import re
import logging

from parser import ProductParser
from sheets_manager import SheetsManager
from config import SUPPORTED_DOMAINS

router = Router()
logger = logging.getLogger(__name__)
parser = ProductParser()

# Храним данные пользователей
user_data = {}

class UserState(StatesGroup):
    waiting_for_priority = State()

@router.message(F.text)
async def handle_message(message: Message, state: FSMContext):
    user_id = message.from_user.id
    text = message.text.strip()
    
    # Проверяем, является ли сообщение приоритетом (1-5)
    if re.match(r'^[1-5]$', text):
        await handle_priority(message, state, text)
        return
    
    # Проверяем, является ли сообщение URL
    if any(domain in text for domain in SUPPORTED_DOMAINS):
        await handle_product_url(message, text)
        return
    
    # Если не URL и не приоритет
    await message.answer(
        "Пожалуйста, отправьте ссылку на товар с одного из поддерживаемых маркетплейсов:\n"
        "• Wildberries\n• OZON\n• Яндекс Маркет\n\n"
        "Или укажите приоритет от 1 до 5 для последнего добавленного товара."
    )

async def handle_product_url(message: Message, url: str):
    """Обработка URL товара"""
    user_id = message.from_user.id
    
    # Парсим информацию о товаре
    await message.answer("🔍 Ищу информацию о товаре...")
    product_info = parser.parse_product(url)
    
    if not product_info:
        await message.answer("❌ Не удалось получить информацию о товаре. Проверьте ссылку и попробуйте снова.")
        return
    
    # Создаем или обновляем вишлист
    sheets_manager = SheetsManager('credentials.json')
    
    if user_id not in user_data or 'spreadsheet_url' not in user_data[user_id]:
        # Создаем новый вишлист
        spreadsheet_url = sheets_manager.create_wishlist(
            user_id, 
            message.from_user.username, 
            product_info
        )
        
        if spreadsheet_url:
            user_data[user_id] = {'spreadsheet_url': spreadsheet_url}
            
            response_text = f"""
🎉 Ваш вишлист готов!

{spreadsheet_url}

📊 Вы можете указать приоритет подарка, который Вы только что добавили. 
Где «1» – самый низкий приоритет, а «5» – самый высокий. 
Благодаря этому Ваши близкие смогут понять, что вы хотите больше.

Далее Вы сможете добавить еще другие подарки в Ваш вишлист, просто отправив новые ссылки!
"""
            await message.answer(response_text)
        else:
            await message.answer("❌ Ошибка при создании вишлиста. Попробуйте позже.")
    
    else:
        # Добавляем в существующий вишлист
        spreadsheet_url = user_data[user_id]['spreadsheet_url']
        success = sheets_manager.add_item(spreadsheet_url, product_info)
        
        if success:
            response_text = f"""
✅ Товар добавлен в ваш вишлист!

{spreadsheet_url}

Теперь вы можете указать приоритет для этого подарка от 1 до 5.
"""
            await message.answer(response_text)
        else:
            await message.answer("❌ Ошибка при добавлении товара. Попробуйте позже.")

async def handle_priority(message: Message, state: FSMContext, priority: str):
    """Обработка приоритета товара"""
    user_id = message.from_user.id
    
    if user_id not in user_data or 'spreadsheet_url' not in user_data[user_id]:
        await message.answer("❌ Сначала добавьте товар в вишлист, отправив ссылку.")
        return
    
    # Обновляем приоритет в таблице
    sheets_manager = SheetsManager('credentials.json')
    spreadsheet_url = user_data[user_id]['spreadsheet_url']
    success = sheets_manager.update_priority(spreadsheet_url, priority)
    
    if success:
        priority_text = {
            '1': 'самый низкий',
            '2': 'низкий', 
            '3': 'средний',
            '4': 'высокий',
            '5': 'самый высокий'
        }
        
        await message.answer(
            f"✅ Приоритет обновлен! Вы установили {priority} ({priority_text[priority]} приоритет)\n\n"
            f"Продолжайте добавлять товары или устанавливать приоритеты!"
        )
    else:
        await message.answer("❌ Ошибка при обновлении приоритета. Попробуйте позже.")