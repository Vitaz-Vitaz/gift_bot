# keyboards.py - ПОЛНЫЙ КЛАСС С ВСЕМИ НЕОБХОДИМЫМИ МЕТОДАМИ
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

class Keyboards:
    @staticmethod
    def main_menu():
        """Главное меню - сначала большая кнопка добавления"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="➕ ДОБАВИТЬ ТОВАР", callback_data="add_item"),
            InlineKeyboardButton(text="🎁 Мой вишлист", callback_data="my_wishlist"),
            InlineKeyboardButton(text="🔗 Поделиться", callback_data="share"),
            InlineKeyboardButton(text="❓ Помощь", callback_data="help"),
            InlineKeyboardButton(text="📊 Статистика", callback_data="my_stats")
        )
        builder.adjust(1, 1, 2, 1)  # Первая кнопка отдельно, остальные по 2
        return builder.as_markup()

    @staticmethod
    def start_menu():
        """Меню при старте - только большая кнопка добавления"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="➕ ДОБАВИТЬ ТОВАР", callback_data="add_item"),
            InlineKeyboardButton(text="📱 МЕНЮ", callback_data="main_menu")
        )
        builder.adjust(1)  # Все кнопки вертикально
        return builder.as_markup()

    @staticmethod
    def my_items_vertical():
        """Мои товары - вертикальные кнопки"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="➕ Добавить товар", callback_data="add_item"),
            InlineKeyboardButton(text="🎁 Мой вишлист", callback_data="my_wishlist"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(1)  # Вертикально
        return builder.as_markup()

    @staticmethod
    def wishlist_actions(wishlist_id):
        """Действия с вишлистом"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="👀 Просмотреть", callback_data=f"view_wishlist_{wishlist_id}"),
            InlineKeyboardButton(text="📋 Мои товары", callback_data="my_items"),
            InlineKeyboardButton(text="🔗 Поделиться", callback_data=f"share_{wishlist_id}"),
            InlineKeyboardButton(text="➕ Добавить товар", callback_data="add_item"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(1, 2, 1, 1)  # Вертикально с группировкой
        return builder.as_markup()

    @staticmethod
    def edit_item_buttons(item_id):
        """Кнопки редактирования товара"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="✏️ Название", callback_data=f"edit_name_{item_id}"),
            InlineKeyboardButton(text="💰 Цена", callback_data=f"edit_price_{item_id}"),
            InlineKeyboardButton(text="📊 Приоритет", callback_data=f"edit_priority_{item_id}"),
            InlineKeyboardButton(text="🎁 Бронь", callback_data=f"toggle_reserve_{item_id}"),
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"item_{item_id}"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(1, 2, 1, 2)  # Вертикально с группировкой
        return builder.as_markup()

    @staticmethod
    def edit_item_menu(item_id):
        """Меню редактирования товара"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="✏️ Название", callback_data=f"edit_name_{item_id}"),
            InlineKeyboardButton(text="💰 Цена", callback_data=f"edit_price_{item_id}"),
            InlineKeyboardButton(text="📊 Приоритет", callback_data=f"edit_priority_{item_id}"),
            InlineKeyboardButton(text="🎁 Бронь", callback_data=f"toggle_reserve_{item_id}"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(1)  # Все вертикально
        return builder.as_markup()

    @staticmethod
    def priority_buttons(item_id):
        """Кнопки для выбора приоритета"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="1 ⭐", callback_data=f"priority_{item_id}_1"),
            InlineKeyboardButton(text="2 ⭐⭐", callback_data=f"priority_{item_id}_2"),
            InlineKeyboardButton(text="3 ⭐⭐⭐", callback_data=f"priority_{item_id}_3"),
            InlineKeyboardButton(text="4 ⭐⭐⭐⭐", callback_data=f"priority_{item_id}_4"),
            InlineKeyboardButton(text="5 ⭐⭐⭐⭐⭐", callback_data=f"priority_{item_id}_5"),
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"item_{item_id}"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(3, 3, 1, 1)  # Приоритеты по 3 в ряд
        return builder.as_markup()

    @staticmethod
    def reserve_choice_buttons(item_id):
        """Кнопки выбора способа бронирования"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="🙋 Публично", callback_data=f"reserve_public_{item_id}"),
            InlineKeyboardButton(text="🕶️ Анонимно", callback_data=f"reserve_anonymous_{item_id}"),
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"item_{item_id}"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(2, 1, 1)  # Две кнопки брони в ряд
        return builder.as_markup()

    @staticmethod
    def confirm_delete(item_id):
        """Кнопки подтверждения удаления"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"confirm_delete_{item_id}"),
            InlineKeyboardButton(text="❌ Нет, отмена", callback_data=f"item_{item_id}"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(2, 1)  # Да/Нет в ряд
        return builder.as_markup()

    @staticmethod
    def cancel_edit(item_id):
        """Кнопка отмены редактирования"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="❌ Отмена", callback_data=f"item_{item_id}"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(1, 1)  # Вертикально
        return builder.as_markup()

    @staticmethod
    def after_add_buttons(item_id):
        """Кнопки после добавления товара"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="💰 Редактировать цену", callback_data=f"edit_price_{item_id}"),
            InlineKeyboardButton(text="⭐ Установить приоритет", callback_data=f"set_priority_{item_id}"),
            InlineKeyboardButton(text="🎁 Мой вишлист", callback_data="my_wishlist"),
            InlineKeyboardButton(text="➕ Добавить еще", callback_data="add_item"),
            InlineKeyboardButton(text="📱 Меню", callback_data="main_menu")
        )
        builder.adjust(1, 2, 2)  # Вертикально с группировкой
        return builder.as_markup()

    @staticmethod
    def shared_wishlist_buttons(wishlist_id, item_index, total_items, item_id, is_reserved=False):
        """Кнопки для общего вишлиста с переименованием"""
        builder = InlineKeyboardBuilder()
        
        # Кнопки навигации
        if item_index > 0:
            builder.add(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"shared_nav_{wishlist_id}_{item_index-1}"))
        
        if item_index < total_items - 1:
            builder.add(InlineKeyboardButton(text="Вперед ➡️", callback_data=f"shared_nav_{wishlist_id}_{item_index+1}"))
        
        builder.adjust(2)
        
        # Кнопка бронирования
        if not is_reserved:
            builder.add(InlineKeyboardButton(text="🎁 Забронировать", callback_data=f"reserve_{item_id}"))
        
        # Переименовали "Создать свой" в "Меню"
        builder.add(InlineKeyboardButton(text="📱 Меню", callback_data="main_menu"))
        
        return builder.as_markup()

    @staticmethod
    def back_to_main():
        """Кнопка назад в главное меню (старое название)"""
        builder = InlineKeyboardBuilder()
        builder.add(InlineKeyboardButton(text="📱 Меню", callback_data="main_menu"))
        return builder.as_markup()

    @staticmethod
    def back_to_menu():
        """Кнопка назад в меню"""
        builder = InlineKeyboardBuilder()
        builder.add(InlineKeyboardButton(text="📱 Меню", callback_data="main_menu"))
        return builder.as_markup()

    @staticmethod
    def help_menu():
        """Меню помощи"""
        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text="📱 Главное меню", callback_data="main_menu"),
            InlineKeyboardButton(text="❓ Частые вопросы", callback_data="faq"),
            InlineKeyboardButton(text="🛍️ Поддержка магазинов", callback_data="supported_shops")
        )
        builder.adjust(1, 2)  # Главная кнопка отдельно
        return builder.as_markup()