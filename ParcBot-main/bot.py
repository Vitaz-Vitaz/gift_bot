import asyncio
import logging
import re
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from supabase_manager import SupabaseManager

from config import BOT_TOKEN, SUPPORTED_DOMAINS
from supabase_manager import SupabaseManager
from stats_manager import StatsManager
from product_parser import ProductParser
from keyboards import Keyboards
from parser import ProductParser

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
supabase = SupabaseManager()
stats_manager = StatsManager()
parser = ProductParser()

# Состояния FSM
class AddItem(StatesGroup):
    waiting_for_url = State()

class EditItem(StatesGroup):
    waiting_for_name = State()
    waiting_for_price = State()
    waiting_for_url = State() 

user_sessions = {}
ADMIN_IDS = [6040373192, 6429524318]

def extract_name_from_url(url: str) -> str:
    """Извлекает читаемое название из URL товара"""
    try:
        from urllib.parse import urlparse
        
        parsed = urlparse(url)
        path = parsed.path
        
        if 'ozon.ru' in url:
            if '/product/' in path:
                product_part = path.split('/product/')[1].split('/')[0]
                if product_part:
                    words = re.split(r'[-_]', product_part)
                    filtered = []
                    for word in words:
                        if not word.isdigit() or len(word) < 6:
                            filtered.append(word)
                    
                    if filtered:
                        name_parts = []
                        for word in filtered[:5]:
                            if word:
                                name_parts.append(word.capitalize())
                        
                        if name_parts:
                            return ' '.join(name_parts)
        
        elif 'wildberries.ru' in url:
            if '/catalog/' in path:
                return "Товар с Wildberries"
        
        elif 'market.yandex.ru' in url or 'yandex.ru' in url:
            if '/product/' in path or '/--' in path:
                parts = path.split('/')
                for part in parts:
                    if part and not part.isdigit() and len(part) > 3 and '--' in part:
                        words = part.replace('--', '-').split('-')
                        filtered = [w.capitalize() for w in words if w and not w.isdigit()][:4]
                        if filtered:
                            return ' '.join(filtered)
        
        if path:
            parts = path.split('/')
            for part in parts:
                if part and len(part) > 5 and not part.isdigit():
                    clean = re.sub(r'[^a-zA-Zа-яА-Я0-9]+', ' ', part)
                    words = clean.split()
                    if words:
                        return ' '.join(w.capitalize() for w in words[:3])
        
        return "Новый товар"
        
    except Exception:
        return "Новый товар"

async def notify_wishlist_owner(item_id, reserved_by_username=None):
    """Уведомляет владельца вишлиста о бронировании"""
    try:
        item = supabase.get_item(item_id)
        if not item: return
        
        wishlist_info = supabase.get_wishlist_info(item['wishlist_id'])
        if not wishlist_info: return
        
        owner_user_id = int(wishlist_info['user_id'])
        is_anonymous = reserved_by_username is None
        
        text = f"""🎉 Кто-то забронировал ваш подарок{" анонимно" if is_anonymous else ""}!

🎁 **{item['name']}**
💰 {item['price']}

Забронировал: {"Анонимно" if is_anonymous else f"@{reserved_by_username}"}

Теперь этот подарок отмечен как забронированный в вашем вишлисте."""
        
        await bot.send_message(owner_user_id, text)
    except Exception as e:
        logger.error(f"Ошибка уведомления владельца: {e}")

@dp.message(CommandStart())
async def cmd_start(message: Message):
    """Команда старт с инлайн кнопками и обработка ссылок на вишлисты"""
    args = message.text.split()
    
    await stats_manager.track_user_action(
        user_id=message.from_user.id,
        username=message.from_user.username,
        action_type="start"
    )
    
    if len(args) > 1 and args[1].startswith('wishlist_'):
        wishlist_id = args[1].replace('wishlist_', '')
        stats_manager.track_wishlist_view(
            wishlist_id=wishlist_id,
            viewer_user_id=message.from_user.id,
            viewer_username=message.from_user.username
        )
        await view_shared_wishlist(message, wishlist_id)
        return
    
    welcome_text = """🎁 Добро пожаловать в бот для вишлистов!

Создайте свой список желаемых подарков и делитесь им с друзьями.

Начните с добавления первого товара!"""
    
    await message.answer(welcome_text, reply_markup=Keyboards.start_menu())

@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    """Показать статистику (только для администраторов)"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ Эта команда доступна только администраторам")
        return
    
    await message.answer("📊 Собираю статистику...")
    
    try:
        stats = stats_manager.get_overall_stats()
        if not stats:
            await message.answer("❌ Не удалось собрать статистику")
            return
        
        text = f"""
📈 **СТАТИСТИКА БОТА**

👥 **Пользователи:**
• Всего пользователей: {stats['total_users']}
• Активных (30 дней): {stats['active_users']}

🎁 **Вишлисты:**
• Всего вишлистов: {stats['total_wishlists']}
• Всего товаров: {stats['total_items']}
• Забронировано: {stats['reserved_items']}
• Процент броней: {stats['reservation_rate']:.1f}%

👀 **Просмотры:**
• Всего просмотров: {stats['total_views']}
• Уникальных вишлистов: {stats['unique_wishlist_views']}"""
        
        if stats['top_users']:
            text += "\n\n🏆 **Топ активных пользователей:**\n"
            for i, user in enumerate(stats['top_users'][:5], 1):
                username = user.get('username', f"user_{user['user_id']}")
                actions = user.get('total_actions', 0)
                text += f"{i}. @{username} - {actions} действий\n"
        
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="📊 Детальная статистика", callback_data="detailed_stats"),
            InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_stats")
        )
        
        await message.answer(text, reply_markup=builder.as_markup())
    except Exception as e:
        logger.error(f"Ошибка показа статистики: {e}")
        await message.answer("❌ Ошибка при получении статистики")

@dp.message(Command("mystats"))
async def cmd_mystats(message: Message):
    """Показать личную статистику"""
    try:
        user_stats = stats_manager.get_user_stats(message.from_user.id)
        if not user_stats:
            await message.answer("📊 У вас еще нет статистики. Начните использовать бот!")
            return
        
        text = f"""
📊 **ВАША СТАТИСТИКА**

👤 **Общее:**
• В боте с: {user_stats['first_seen'][:10]}
• Последняя активность: {user_stats['last_seen'][:10]}
• Всего действий: {user_stats.get('total_actions', 0)}

🎁 **Вишлисты:**
• Создано вишлистов: {user_stats.get('wishlists_count', 0)}
• Добавлено товаров: {user_stats.get('items_count', 0)}
• Забронировано товаров: {user_stats.get('reserved_items_count', 0)}

👀 **Популярность:**
• Всего просмотров ваших вишлистов: {user_stats.get('total_views', 0)}"""
        
        await message.answer(text)
    except Exception as e:
        logger.error(f"Ошибка показа личной статистики: {e}")
        await message.answer("❌ Ошибка при получении статистики")

@dp.callback_query(F.data.in_(["refresh_stats", "detailed_stats", "main_menu", "my_stats"]))
async def handle_common_callbacks(callback: CallbackQuery):
    """Обработка общих callback'ов"""
    if callback.data == "refresh_stats":
        if callback.from_user.id not in ADMIN_IDS:
            await callback.answer("⛔ Нет доступа")
            return
        await cmd_stats(callback.message)
    elif callback.data == "detailed_stats":
        if callback.from_user.id not in ADMIN_IDS:
            await callback.answer("⛔ Нет доступа")
            return
        await show_detailed_stats(callback)
    elif callback.data == "main_menu":
        await callback.message.edit_text("🎁 Главное меню\n\nВыберите действие:", 
                                       reply_markup=Keyboards.main_menu())
    elif callback.data == "my_stats":
        await my_stats(callback)
    await callback.answer()

async def show_detailed_stats(callback: CallbackQuery):
    """Показать детальную статистику"""
    try:
        stats = stats_manager.get_overall_stats()
        text = "📈 **ДЕТАЛЬНАЯ СТАТИСТИКА**\n\n"
        
        if stats['week_stats']:
            text += "📅 **Недельная статистика:**\n"
            for date, day_stats in stats['week_stats'].items():
                text += f"• {date}: 👤+{day_stats['new_users']} 🎁+{day_stats['new_wishlists']} 🎯{day_stats['reservations']}\n"
        
        if stats['top_users']:
            text += "\n🏆 **Топ-10 пользователей:**\n"
            for i, user in enumerate(stats['top_users'][:10], 1):
                username = user.get('username', f"user_{user['user_id']}")
                actions = user.get('total_actions', 0)
                wishlists = user.get('wishlists_created', 0)
                items = user.get('items_added', 0)
                reserved = user.get('items_reserved', 0)
                text += f"{i}. @{username}: {actions} действий ({wishlists}🎁 {items}📦 {reserved}🎯)\n"
        
        await callback.message.edit_text(text, reply_markup=Keyboards.back_to_menu())
    except Exception as e:
        logger.error(f"Ошибка детальной статистики: {e}")
        await callback.message.edit_text("❌ Ошибка", reply_markup=Keyboards.back_to_menu())

@dp.callback_query(F.data == "my_stats")
async def my_stats(callback: CallbackQuery):
    """Личная статистика с метрикой среднего количества товаров"""
    user_id = callback.from_user.id
    
    try:
        user_stats = stats_manager.get_user_stats(user_id)
        
        if not user_stats:
            await callback.message.edit_text("📊 У вас еще нет статистики.", reply_markup=Keyboards.back_to_menu())
            await callback.answer()
            return
        
        wishlists_count = user_stats.get('wishlists_count', 0)
        items_count = user_stats.get('items_count', 0)
        
        avg_items = items_count / wishlists_count if wishlists_count > 0 else 0
        
        text = f"""
📊 **ВАША СТАТИСТИКА**

👤 **Общее:**
• В боте с: {user_stats['first_seen'][:10]}
• Последняя активность: {user_stats['last_seen'][:10]}

🎁 **Вишлисты:**
• Создано вишлистов: {wishlists_count}
• Добавлено товаров: {items_count}
• Среднее на вишлист: {avg_items:.1f} товаров
• Забронировано: {user_stats.get('reserved_items_count', 0)}

👀 **Популярность:**
• Просмотров ваших вишлистов: {user_stats.get('total_views', 0)}
"""
        await callback.message.edit_text(text, reply_markup=Keyboards.back_to_menu())
        
    except Exception as e:
        logger.error(f"Ошибка статистики: {e}")
        await callback.message.edit_text("❌ Ошибка", reply_markup=Keyboards.back_to_menu())
    
    await callback.answer()

@dp.callback_query(F.data == "my_wishlist")
async def my_wishlist(callback: CallbackQuery):
    """Мой вишлист"""
    wishlist_id = supabase.get_user_wishlist_id(callback.from_user.id)
    
    if wishlist_id:
        items = supabase.get_wishlist_items(wishlist_id)
        text = f"🎁 Ваш вишлист\n\n📋 Товаров: {len(items) if items else 0}\n\nВыберите действие:" if items else "📝 Ваш вишлист пуст\n\nДобавьте первый товар!"
        await callback.message.edit_text(text, reply_markup=Keyboards.wishlist_actions(wishlist_id))
    else:
        await callback.message.edit_text("📝 У вас еще нет вишлиста\n\nСоздайте его, добавив первый товар!", 
                                       reply_markup=Keyboards.back_to_menu())
    await callback.answer()

@dp.callback_query(F.data == "my_items")
async def my_items(callback: CallbackQuery):
    """Мои товары"""
    user_id = callback.from_user.id
    wishlist_id = supabase.get_user_wishlist_id(user_id)
    
    if not wishlist_id:
        text = "📝 У вас еще нет товаров\n\nДобавьте первый товар!"
        await callback.message.edit_text(text, reply_markup=Keyboards.my_items_vertical())
        await callback.answer()
        return
    
    items = supabase.get_wishlist_items(wishlist_id)
    if not items:
        text = "📝 У вас пока нет товаров\n\nДобавьте первый товар!"
        await callback.message.edit_text(text, reply_markup=Keyboards.my_items_vertical())
        await callback.answer()
        return

    await show_my_item(callback, wishlist_id, 0)
    await callback.answer()

async def show_my_item(callback: CallbackQuery, wishlist_id: str, item_index: int):
    """Показывает товар пользователя с навигацией"""
    items = supabase.get_wishlist_items(wishlist_id)
    
    if not items or item_index >= len(items):
        await callback.message.edit_text("❌ Товар не найден", reply_markup=Keyboards.back_to_menu())
        return
    
    item = items[item_index]
    
    text = f"🎁 Мой товар\n\n"
    text += f"📦 {item_index + 1}/{len(items)}\n\n"
    text += f"📝 {item['name']}\n"
    text += f"💰 {item['price']}\n"
    
    priority_text = "⭐" * (item.get("priority") or 0) if item.get("priority") is not None else "Не указан"
    text += f"📊 Приоритет: {priority_text}\n"
    
    # Исправляем проверку брони
    is_reserved = item.get("reserved", False)
    if is_reserved:
        reserved_by = item.get('reserved_by', '')
        if reserved_by:
            text += f"✅ Забронировано {reserved_by}\n"
        else:
            text += f"✅ Забронировано кем-то\n"
    else:
        text += f"🆓 Свободно\n"
    
    builder = InlineKeyboardBuilder()
    
    if item_index > 0:
        builder.add(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"my_nav_{wishlist_id}_{item_index-1}"))
    
    if item_index < len(items) - 1:
        builder.add(InlineKeyboardButton(text="Вперед ➡️", callback_data=f"my_nav_{wishlist_id}_{item_index+1}"))
    
    builder.adjust(2)
    
    builder.add(InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"edit_{item['id']}"))
    builder.add(InlineKeyboardButton(text="🗑️ Удалить", callback_data=f"delete_{item['id']}"))
    
    builder.add(InlineKeyboardButton(text="📱 Меню", callback_data="main_menu"))
    
    await callback.message.edit_text(text, reply_markup=builder.as_markup())

@dp.callback_query(F.data.startswith("my_nav_"))
async def navigate_my_items(callback: CallbackQuery):
    """Навигация по моим товарам"""
    parts = callback.data.split("_")
    wishlist_id = parts[2]
    item_index = int(parts[3])
    
    await show_my_item(callback, wishlist_id, item_index)
    await callback.answer()

@dp.callback_query(F.data.startswith("view_wishlist_"))
async def view_wishlist(callback: CallbackQuery):
    """Просмотр вишлиста"""
    wishlist_id = callback.data.replace("view_wishlist_", "")
    await show_wishlist_item(callback, wishlist_id, 0)
    await callback.answer()

async def show_wishlist_item(callback: CallbackQuery, wishlist_id: str, item_index: int = 0):
    """Показывает товар из вишлиста с навигацией"""
    items = supabase.get_wishlist_items(wishlist_id)
    wishlist_info = supabase.get_wishlist_info(wishlist_id)
    
    if not items or item_index >= len(items) or not wishlist_info:
        await callback.message.edit_text("❌ Вишлист не найден", reply_markup=Keyboards.back_to_menu())
        return
    
    item = items[item_index]
    username = wishlist_info.get('username', 'Неизвестный пользователь')
    priority_text = "⭐" * item.get("priority", 0) if item.get("priority") else "Не указан"
    
    text = f"""🎁 Вишлист {username}

📦 {item_index + 1}/{len(items)}

📝 {item['name']}
💰 {item['price']}
📊 Приоритет: {priority_text}
"""

    is_reserved = item.get("reserved", False)
    if is_reserved:
        reserved_by = item.get('reserved_by', '')
        if reserved_by:
            text += f"✅ Забронировано {reserved_by}\n"
        else:
            text += f"✅ Забронировано кем-то\n"
    else:
        text += f"🆓 Свободно\n"
    
    builder = InlineKeyboardBuilder()
    
    if item_index > 0:
        builder.add(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"nav_{wishlist_id}_{item_index-1}"))
    
    if item_index < len(items) - 1:
        builder.add(InlineKeyboardButton(text="Вперед ➡️", callback_data=f"nav_{wishlist_id}_{item_index+1}"))
    
    builder.adjust(2)
    
    is_owner = str(callback.from_user.id) == wishlist_info.get('user_id', '')
    if not item.get("reserved") and not is_owner:
        builder.add(InlineKeyboardButton(text="🎁 Забронировать", callback_data=f"reserve_{item['id']}"))
    
        builder.add(InlineKeyboardButton(text="🎁 Мой вишлист", callback_data="my_wishlist"))
    
    await callback.message.edit_text(text, reply_markup=builder.as_markup())

@dp.callback_query(F.data.startswith("add_item"))
async def add_item_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления товара"""
    text = "📨 Отправьте ссылку на товар с:\n• Wildberries\n• OZON\n• Яндекс Маркет\n\nИли нажмите 'Назад' для отмены:"
    await callback.message.edit_text(text, reply_markup=Keyboards.back_to_menu())
    await state.set_state(AddItem.waiting_for_url)
    await callback.answer()

@dp.message(AddItem.waiting_for_url)
async def add_item_url(message: Message, state: FSMContext):
    """Обработка ссылки на товар"""
    user_id = message.from_user.id
    url = message.text.strip()
    
    try:
        await message.delete()
    except:
        pass
    
    if not url.startswith(('http://', 'https://')):
        if "ozon.ru" in url:
            url = 'https://' + url
        elif "wildberries.ru" in url:
            url = 'https://' + url
    
    # Проверяем поддерживаемые домены
    supported_domains = ["ozon.ru", "wildberries.ru", "market.yandex.ru", "yandex.ru"]
    if not any(domain in url for domain in supported_domains):
        await message.answer("❌ Неподдерживаемая ссылка.", reply_markup=Keyboards.back_to_menu())
        return
    
    await message.answer("🔍 Ищу информацию о товаре...")
    
    try:
        product_info = await parser.parse_product(url)
        
        if not product_info:
            product_info = {
                'name': 'Товар',
                'price': 'Цена не указана',
                'url': url,
                'image': ''
            }
        
        # Если парсер вернул "Ошибка парсинга", извлекаем название из URL
        if product_info['name'] in ['Ошибка парсинга', 'Товар', 'Товар OZON']:
            product_info['name'] = extract_name_from_url(url)
        
        # Далее существующий код...
        
        wishlist_id = supabase.get_user_wishlist_id(user_id)
        
        if not wishlist_id:
            wishlist_id = supabase.create_wishlist(
                user_id, 
                message.from_user.username or str(user_id),
                product_info
            )
            
            if not wishlist_id:
                await message.answer("❌ Ошибка при создании вишлиста", reply_markup=Keyboards.main_menu())
                await state.clear()
                return
        else:
            success = supabase.add_item(wishlist_id, product_info, user_id)
            if not success:
                await message.answer("❌ Ошибка при добавлении товара", reply_markup=Keyboards.main_menu())
                await state.clear()
                return
        
        items = supabase.get_wishlist_items(wishlist_id)
        if items:
            last_item = items[-1]
            
            text = f"""✅ Товар добавлен!

📝 **Название:** {product_info['name']}
💰 **Цена:** {product_info['price']}

Вы можете отредактировать информацию о товаре:"""
            
            builder = InlineKeyboardBuilder()
            builder.add(
                InlineKeyboardButton(text="✏️ Изменить название", callback_data=f"edit_name_{last_item['id']}"),
                InlineKeyboardButton(text="💰 Изменить цену", callback_data=f"edit_price_{last_item['id']}"),
                InlineKeyboardButton(text="⭐ Установить приоритет", callback_data=f"set_priority_{last_item['id']}"),
                InlineKeyboardButton(text="🎁 Мой вишлист", callback_data="my_wishlist"),
                InlineKeyboardButton(text="➕ Добавить еще", callback_data="add_item"),
                InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
            )
            builder.adjust(2, 2, 2)
            
            await message.answer(text, reply_markup=builder.as_markup())
        else:
            await message.answer("✅ Товар добавлен!", reply_markup=Keyboards.main_menu())
    
    except Exception as e:
        logger.error(f"Ошибка при добавлении товара: {e}")
        await message.answer("❌ Произошла ошибка при добавлении товара. Попробуйте еще раз.", 
                           reply_markup=Keyboards.main_menu())
    
    await state.clear()

@dp.callback_query(F.data.startswith("edit_price_"))
async def edit_item_price(callback: CallbackQuery, state: FSMContext):
    """Редактирование цены товара"""
    item_id = callback.data.replace("edit_price_", "")
    
    await state.update_data(edit_item_id=item_id)
    await state.set_state(EditItem.waiting_for_price)
    
    text = "💰 Введите новую цену для товара (например: 1999 ₽ или просто 1999):"
    await callback.message.edit_text(text, reply_markup=Keyboards.cancel_edit(item_id))
    await callback.answer()

@dp.message(EditItem.waiting_for_price)
async def save_item_price(message: Message, state: FSMContext):
    """Сохранение новой цены"""
    data = await state.get_data()
    item_id = data.get('edit_item_id')
    new_price = message.text.strip()
    
    if not item_id:
        await message.answer("❌ Ошибка", reply_markup=Keyboards.main_menu())
        await state.clear()
        return
    
    price_clean = re.sub(r'[^\d]', '', new_price)
    if price_clean:
        formatted_price = f"{price_clean} ₽"
    else:
        formatted_price = new_price
    
    success = supabase.update_item(item_id, {"price": formatted_price})
    
    if success:
        await message.answer(f"✅ Цена обновлена: {formatted_price}", reply_markup=Keyboards.main_menu())
    else:
        await message.answer("❌ Ошибка", reply_markup=Keyboards.main_menu())
    
    await state.clear()

@dp.callback_query(F.data.startswith("edit_name_"))
async def edit_item_name(callback: CallbackQuery, state: FSMContext):
    """Изменение названия товара"""
    item_id = callback.data.replace("edit_name_", "")
    
    await state.update_data(edit_item_id=item_id)
    await state.set_state(EditItem.waiting_for_name)
    
    text = "📝 Введите новое название товара:"
    await callback.message.edit_text(text, reply_markup=Keyboards.cancel_edit(item_id))
    await callback.answer()

@dp.message(EditItem.waiting_for_name)
async def save_item_name(message: Message, state: FSMContext):
    """Сохранение нового названия"""
    data = await state.get_data()
    item_id = data.get('edit_item_id')
    new_name = message.text.strip()
    
    if not item_id:
        await message.answer("❌ Ошибка: товар не найден", reply_markup=Keyboards.main_menu())
        await state.clear()
        return
    
    if not new_name or len(new_name) > 200:
        await message.answer("❌ Название должно быть от 1 до 200 символов", 
                           reply_markup=Keyboards.main_menu())
        await state.clear()
        return
    
    success = supabase.update_item(item_id, {"name": new_name})
    
    if success:
        await message.answer(f"✅ Название обновлено: {new_name}", 
                           reply_markup=Keyboards.main_menu())
    else:
        await message.answer("❌ Ошибка при обновлении названия", 
                           reply_markup=Keyboards.main_menu())
    
    await state.clear()

@dp.callback_query(F.data.startswith("set_priority_"))
async def set_priority(callback: CallbackQuery):
    """Установка приоритета"""
    item_id = callback.data.replace("set_priority_", "")
    
    text = "📊 Выберите приоритет для товара:\n\n1 ⭐ - низкий\n5 ⭐⭐⭐⭐⭐ - высокий"
    await callback.message.edit_text(text, reply_markup=Keyboards.priority_buttons(item_id))
    await callback.answer()

@dp.callback_query(F.data.startswith("priority_"))
async def save_priority(callback: CallbackQuery):
    """Сохранение приоритета"""
    parts = callback.data.split("_")
    item_id = parts[1]
    priority = int(parts[2])
    
    success = supabase.update_item(item_id, {"priority": priority})
    if success:
        item = supabase.get_item(item_id)
        if item:
            text = f"✅ Приоритет обновлен!\n\n📝 {item['name']}\n💰 {item['price']}\n📊 Приоритет: {'⭐' * priority}"
            
            builder = InlineKeyboardBuilder()
            builder.add(
                InlineKeyboardButton(text="🎁 Мой вишлист", callback_data="my_wishlist"),
                InlineKeyboardButton(text="➕ Добавить товар", callback_data="add_item")
            )
            
            await callback.message.edit_text(text, reply_markup=builder.as_markup())
        else:
            await callback.message.edit_text("✅ Приоритет обновлен!", reply_markup=Keyboards.back_to_menu())
    else:
        await callback.message.edit_text("❌ Ошибка при обновлении приоритета", reply_markup=Keyboards.back_to_menu())
    
    await callback.answer()

@dp.callback_query(F.data.startswith("reserve_"))
async def reserve_item_choice(callback: CallbackQuery):
    """Выбор способа бронирования"""
    item_id = callback.data.replace("reserve_", "")
    
    if item_id.startswith("public_") or item_id.startswith("anonymous_"):
        await process_reservation(callback)
        return
    
    item = supabase.get_item(item_id)
    if not item:
        await callback.message.edit_text("❌ Товар не найден", reply_markup=Keyboards.back_to_menu())
        await callback.answer()
        return
    
    if item.get('reserved'):
        await callback.message.edit_text(
            "❌ Этот подарок уже забронирован!\n\nПосмотрите другие свободные подарки из вишлиста.",
            reply_markup=Keyboards.back_to_menu()
        )
        await callback.answer()
        return
    
    text = f"🎁 Бронирование подарка\n\n📝 {item['name']}\n💰 {item['price']}\n\nВыберите способ бронирования:"
    await callback.message.edit_text(text, reply_markup=Keyboards.reserve_choice_buttons(item_id))
    await callback.answer()

async def process_reservation(callback: CallbackQuery):
    """Обработка бронирования"""
    data_parts = callback.data.split("_")
    reserve_type = data_parts[1]  # public или anonymous
    item_id = data_parts[2]
    
    item = supabase.get_item(item_id)
    if not item:
        await callback.message.edit_text("❌ Товар не найден", reply_markup=Keyboards.back_to_menu())
        await callback.answer()
        return
    
    is_reserved = item.get("reserved", False)
    if is_reserved:
        await callback.message.edit_text(
            "❌ Этот подарок уже забронирован!\n\nПосмотрите другие свободные подарки из вишлиста.",
            reply_markup=Keyboards.back_to_menu()
        )
        await callback.answer()
        return
    
    if reserve_type == "public":
        user_username = callback.from_user.username or f"user_{callback.from_user.id}"
        display_name = f"@{user_username}"
    else:  # anonymous
        display_name = "Анонимно"
    
    success = supabase.reserve_item(item_id, display_name)
    
    if success:
        stats_manager.track_item_reserved(callback.from_user.id)
        
        if reserve_type == "public":
            await notify_wishlist_owner(item_id, user_username if reserve_type == "public" else None)
        else:
            await notify_wishlist_owner(item_id, None)
        
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="📋 Посмотреть вишлист", callback_data=f"view_wishlist_{item['wishlist_id']}"),
            InlineKeyboardButton(text="🎁 Мой вишлист", callback_data="my_wishlist"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(1, 2)
        
        anonymous_text = " анонимно" if reserve_type == "anonymous" else ""
        text = f"""✅ Подарок забронирован{anonymous_text}!

🎁 **{item['name']}**
💰 {item['price']}

Не забудьте его купить и порадовать друга! 🎁"""
        
        await callback.message.edit_text(text, reply_markup=builder.as_markup())
    else:
        await callback.message.edit_text(
            "❌ Не удалось забронировать подарок\n\nПопробуйте еще раз или выберите другой подарок.", 
            reply_markup=Keyboards.back_to_menu()
        )
    
    await callback.answer()

@dp.callback_query(F.data.startswith("share_"))
async def share_wishlist(callback: CallbackQuery):
    """Поделиться вишлистом"""
    wishlist_id = callback.data.replace("share_", "")
    
    share_text = f"""
🔗 Поделитесь своим вишлистом!

Отправьте друзьям эту ссылку:
t.me/{(await bot.get_me()).username}?start=wishlist_{wishlist_id}

Друзья смогут просматривать ваш вишлист и бронировать подарки!
"""
    await callback.message.edit_text(share_text, reply_markup=Keyboards.back_to_menu())
    await callback.answer()

@dp.callback_query(F.data.startswith("edit_"))
async def edit_item(callback: CallbackQuery):
    """Редактирование товара"""
    item_id = callback.data.replace("edit_", "")
    
    item = supabase.get_item(item_id)
    if not item:
        await callback.message.edit_text("❌ Товар не найден", reply_markup=Keyboards.back_to_menu())
        await callback.answer()
        return
    
    text = f"✏️ Редактирование товара\n\n📝 {item['name']}\n💰 {item['price']}\n\nВыберите что изменить:"
    await callback.message.edit_text(text, reply_markup=Keyboards.edit_item_buttons(item_id))
    await callback.answer()

@dp.callback_query(F.data.startswith("delete_"))
async def delete_item(callback: CallbackQuery):
    """Подтверждение удаления товара"""
    item_id = callback.data.replace("delete_", "")
    
    item = supabase.get_item(item_id)
    if not item:
        await callback.message.edit_text("❌ Товар не найден", reply_markup=Keyboards.back_to_menu())
        await callback.answer()
        return
    
    text = f"🗑️ Вы уверены, что хотите удалить товар?\n\n📝 {item['name']}\n💰 {item['price']}"
    await callback.message.edit_text(text, reply_markup=Keyboards.confirm_delete(item_id))
    await callback.answer()

@dp.callback_query(F.data.startswith("confirm_delete_"))
async def confirm_delete_item(callback: CallbackQuery):
    """Подтвержденное удаление товара"""
    item_id = callback.data.replace("confirm_delete_", "")
    
    success = supabase.delete_item(item_id)
    
    if success:
        await callback.message.edit_text("✅ Товар удален!", reply_markup=Keyboards.main_menu())
    else:
        await callback.message.edit_text("❌ Ошибка при удалении товара", reply_markup=Keyboards.main_menu())
    
    await callback.answer()

@dp.message(F.text & ~F.text.startswith('/'))
async def handle_direct_url(message: Message, state: FSMContext):
    """Обработка прямых ссылок на товары"""
    url = message.text.strip()
    
    if any(domain in url for domain in SUPPORTED_DOMAINS):
        await add_item_url(message, state)
    else:
        await cmd_start(message)

async def view_shared_wishlist(message: Message, wishlist_id: str):
    """Просмотр общего вишлиста"""
    wishlist_info = supabase.get_wishlist_info(wishlist_id)
    
    if not wishlist_info:
        await message.answer("❌ Вишлист не найден", reply_markup=Keyboards.main_menu())
        return
    
    items = supabase.get_wishlist_items(wishlist_id)
    if not items:
        username = wishlist_info.get('username', 'Неизвестный пользователь')
        await message.answer(f"🎁 Вишлист {username}\n\n📝 Пока пусто...", reply_markup=Keyboards.main_menu())
        return
    
    await show_shared_wishlist_item(message, wishlist_id, 0)

async def show_shared_wishlist_item(message: Message, wishlist_id: str, item_index: int):
    """Показывает товар из общего вишлиста"""
    items = supabase.get_wishlist_items(wishlist_id)
    wishlist_info = supabase.get_wishlist_info(wishlist_id)
    
    if not items or item_index >= len(items) or not wishlist_info:
        await message.answer("❌ Товар не найден", reply_markup=Keyboards.main_menu())
        return
    
    item = items[item_index]
    username = wishlist_info.get('username', 'Неизвестный пользователь')
    priority_text = "⭐" * item.get("priority", 0) if item.get("priority") else "Не указан"
    
    text = f"""🎁 Вишлист {username}

📦 {item_index + 1}/{len(items)}

📝 {item['name']}
💰 {item['price']}
📊 Приоритет: {priority_text}
"""

    is_reserved = item.get("reserved", False)
    if is_reserved:
        reserved_by = item.get('reserved_by', '')
        if reserved_by:
            text += f"✅ Забронировано {reserved_by}\n"
        else:
            text += f"✅ Забронировано кем-то\n"
    else:
        text += f"🆓 Свободно\n"
    
    builder = InlineKeyboardBuilder()
    
    if item_index > 0:
        builder.add(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"shared_nav_{wishlist_id}_{item_index-1}"))
    
    if item_index < len(items) - 1:
        builder.add(InlineKeyboardButton(text="Вперед ➡️", callback_data=f"shared_nav_{wishlist_id}_{item_index+1}"))
    
    builder.adjust(2)
    
    if not item.get("reserved"):
        builder.add(InlineKeyboardButton(text="🎁 Забронировать", callback_data=f"reserve_{item['id']}"))
    
    builder.add(InlineKeyboardButton(text="📱 Меню", callback_data="main_menu"))
    
    await message.answer(text, reply_markup=builder.as_markup())

@dp.callback_query(F.data.startswith("shared_nav_"))
async def navigate_shared_wishlist(callback: CallbackQuery):
    """Навигация по общему вишлисту"""
    parts = callback.data.split("_")
    wishlist_id = parts[2]
    item_index = int(parts[3])
    
    await show_shared_wishlist_item(callback.message, wishlist_id, item_index)
    await callback.answer()

@dp.callback_query(F.data.startswith("nav_"))
async def navigate_wishlist(callback: CallbackQuery):
    """Навигация по вишлисту"""
    parts = callback.data.split("_")
    wishlist_id = parts[1]
    item_index = int(parts[2])
    
    await show_wishlist_item(callback, wishlist_id, item_index)
    await callback.answer()

@dp.callback_query(F.data.startswith("view_full_"))
async def view_full_wishlist(callback: CallbackQuery):
    """Просмотр полного списка товаров в вишлисте"""
    wishlist_id = callback.data.replace("view_full_", "")
    wishlist_info = supabase.get_wishlist_info(wishlist_id)
    
    if not wishlist_info:
        await callback.message.edit_text("❌ Вишлист не найден", reply_markup=Keyboards.back_to_menu())
        await callback.answer()
        return
    
    items = supabase.get_wishlist_items(wishlist_id)
    if not items:
        username = wishlist_info.get('username', 'Неизвестный пользователь')
        text = f"🎁 Вишлист {username}\n\n📝 Пока пусто..."
        await callback.message.edit_text(text, reply_markup=Keyboards.back_to_menu())
        await callback.answer()
        return
    
    username = wishlist_info.get('username', 'Неизвестный пользователь')
    text = f"🎁 Вишлист {username}\n\n📋 Всего товаров: {len(items)}\n\n"
    
    for i, item in enumerate(items, 1):
        priority_text = "⭐" * item.get("priority", 0) if item.get("priority") else "Не указан"
        status = "✅ Забронировано" if item.get("reserved") else "🆓 Свободно"
        
        text += f"{i}. {item['name']}\n"
        text += f"   💰 {item['price']}\n"
        text += f"   📊 {priority_text}\n"
        text += f"   📦 {status}\n"
        
        if i < len(items):
            text += "─" * 30 + "\n\n"
    
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="👀 Смотреть по одному", callback_data=f"view_wishlist_{wishlist_id}"))
    builder.add(InlineKeyboardButton(text="📱 Меню", callback_data="main_menu"))
    
    await callback.message.edit_text(text, reply_markup=builder.as_markup())
    await callback.answer()

@dp.callback_query(F.data.startswith("item_"))
async def back_to_item(callback: CallbackQuery):
    """Назад к товару"""
    item_id = callback.data.replace("item_", "")
    
    items = supabase.get_all_items()
    item = None
    for i in items:
        if i['id'] == item_id:
            item = i
            break
    
    if not item:
        await callback.message.edit_text("❌ Товар не найден", reply_markup=Keyboards.back_to_menu())
        await callback.answer()
        return
    
    wishlist_id = item['wishlist_id']
    wishlist_items = supabase.get_wishlist_items(wishlist_id)
    
    item_index = 0
    for idx, i in enumerate(wishlist_items):
        if i['id'] == item_id:
            item_index = idx
            break
    
    wishlist_info = supabase.get_wishlist_info(wishlist_id)
    is_owner = str(callback.from_user.id) == wishlist_info.get('user_id', '')
    
    if is_owner:
        await show_my_item(callback, wishlist_id, item_index)
    else:
        await show_wishlist_item(callback, wishlist_id, item_index)
    
    await callback.answer()

@dp.callback_query(F.data == "help")
async def show_help(callback: CallbackQuery):
    """Показать помощь"""
    help_text = """
🆘 Помощь по боту

🎁 **Как пользоваться:**
1. Добавьте товары кнопкой "➕ Добавить товар"
2. Установите приоритет от 1 до 5 звезд
3. Поделитесь вишлистом кнопкой "🔗 Поделиться"
4. Друзья бронируют подарки

🎁 **Как забронировать подарок:**
1. Попросите друга поделиться ссылкой на его вишлист
2. Перейдите по ссылке
3. Просматривайте товары с помощью кнопок навигации
4. Нажмите "🎁 Забронировать" под понравившимся подарком

📊 **Приоритеты:**
1 ⭐ - низкий приоритет
5 ⭐⭐⭐⭐⭐ - высокий приоритет

🛍️ **Поддерживаемые магазины:**
• Wildberries
• OZON
• Яндекс Маркет
"""
    await callback.message.edit_text(help_text, reply_markup=Keyboards.back_to_menu())
    await callback.answer()

async def main():
    logger.info("Бот запущен")
    try:
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Ошибка: {e}")
    finally:
        try:
            if hasattr(parser, 'ozon_parser') and parser.ozon_parser:
                await parser.ozon_parser.close()
            if hasattr(parser, 'yandex_parser') and parser.yandex_parser:
                await parser.yandex_parser.close()
        except:
            pass
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())