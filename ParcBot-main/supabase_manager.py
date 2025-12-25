import supabase
from config import SUPABASE_URL, SUPABASE_KEY
import logging
from datetime import datetime
from stats_manager import StatsManager

class SupabaseManager:
    def __init__(self):
        self.client = supabase.create_client(SUPABASE_URL, SUPABASE_KEY)
        self.logger = logging.getLogger(__name__)
        self.stats_manager = StatsManager()
    
    def get_user_wishlist_id(self, user_id):
        """Получить ID вишлиста пользователя"""
        try:
            response = self.client.table('wishlists').select('id').eq('user_id', str(user_id)).execute()
            if response.data:
                return response.data[0]['id']
            return None
        except Exception as e:
            self.logger.error(f"Ошибка получения вишлиста пользователя: {e}")
            return None
    def get_item(self, item_id):
        """Получить товар по ID"""
        try:
            response = self.client.table('wishlist_items').select('*').eq('id', item_id).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            self.logger.error(f"Ошибка получения товара: {e}")
            return None
    def get_all_items(self):
        """Получить все товары (для поиска по ID)"""
        try:
            response = self.client.table('wishlist_items').select('*').execute()
            return response.data
        except Exception as e:
            self.logger.error(f"Ошибка получения всех товаров: {e}")
            return []

    def create_wishlist(self, user_id, username, first_item):
        """Создает новый вишлист и возвращает ID"""
        try:
            wishlist_data = {
                "user_id": str(user_id),
                "username": username,
                "created_at": datetime.now().isoformat()
            }
            
            result = self.client.table("wishlists").insert(wishlist_data).execute()
            
            if not result.data:
                self.logger.error("Пустой ответ при создании вишлиста")
                return None
                
            wishlist_id = result.data[0]["id"]
            
            # Трекинг создания вишлиста
            self.stats_manager.track_wishlist_creation(user_id)
            
            # Добавляем первый товар
            success = self.add_item(wishlist_id, first_item, user_id)
            
            if success:
                self.logger.info(f"Создан вишлист {wishlist_id} для пользователя {user_id}")
                return wishlist_id
            else:
                # Если не удалось добавить товар, удаляем вишлист
                self.client.table("wishlists").delete().eq("id", wishlist_id).execute()
                return None
            
        except Exception as e:
            self.logger.error(f"Ошибка создания вишлиста: {e}")
            return None
    
    # supabase_manager.py - УБЕДИТЕСЬ ЧТО ссылка сохраняется
    def add_item(self, wishlist_id, item_data, user_id=None):
        """Добавляет товар в вишлист"""
        try:
            item = {
                "wishlist_id": wishlist_id,
                "url": item_data.get("url", ""),  # ← ВАЖНО: всегда сохраняем URL
                "name": item_data.get("name", "Неизвестный товар"),
                "price": item_data.get("price", "Цена не указана"),
                "image_url": item_data.get("image", ""),
                "priority": 0,
                "reserved": False,
                "reserved_by": None,
                "added_at": datetime.now().isoformat()
            }
            
            result = self.client.table("wishlist_items").insert(item).execute()
            
            if result.data:
                self.logger.info(f"Добавлен товар: {item['name']} (URL: {item['url'][:50]}...)")
                
                if user_id:
                    self.stats_manager.track_item_added(user_id)
                
                return True
            return False
            
        except Exception as e:
            self.logger.error(f"Ошибка добавления товара: {e}")
            return False
    
    def get_wishlist_items(self, wishlist_id):
        """Получает все товары вишлиста"""
        try:
            result = self.client.table("wishlist_items") \
                .select("*") \
                .eq("wishlist_id", wishlist_id) \
                .order("added_at") \
                .execute()
            
            return result.data if result.data else []
        except Exception as e:
            self.logger.error(f"Ошибка получения товаров: {e}")
            return []
    
    def get_wishlist_info(self, wishlist_id):
        """Получает информацию о вишлисте"""
        try:
            result = self.client.table("wishlists") \
                .select("*") \
                .eq("id", wishlist_id) \
                .execute()
            
            return result.data[0] if result.data else None
        except Exception as e:
            self.logger.error(f"Ошибка получения информации о вишлисте: {e}")
            return None
    
    def reserve_item(self, item_id, reserved_by):
        """Бронирует товар"""
        try:
            update_result = self.client.table("wishlist_items") \
                .update({
                    "reserved": True,
                    "reserved_by": reserved_by,
                    "reserved_at": datetime.now().isoformat()
                }) \
                .eq("id", item_id) \
                .execute()
            
            self.logger.info(f"Забронирован товар {item_id} пользователем {reserved_by}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка бронирования товара: {e}")
            return False
    
    def unreserve_item(self, item_id):
        """Снимает бронь с товара"""
        try:
            update_result = self.client.table("wishlist_items") \
                .update({
                    "reserved": False,
                    "reserved_by": None,
                    "reserved_at": None
                }) \
                .eq("id", item_id) \
                .execute()
            
            self.logger.info(f"Снята бронь с товара {item_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка снятия брони: {e}")
            return False
    
    def update_item(self, item_id, update_data):
        """Обновляет информацию о товаре"""
        try:
            update_result = self.client.table("wishlist_items") \
                .update(update_data) \
                .eq("id", item_id) \
                .execute()
            
            self.logger.info(f"Обновлен товар {item_id}: {update_data}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка обновления товара: {e}")
            return False
    
    def get_all_items(self):
        """Получить все товары (для поиска по ID)"""
        try:
            response = self.client.table('wishlist_items').select('*').execute()
            return response.data
        except Exception as e:
            self.logger.error(f"Error getting all items: {e}")
            return []
    
    def delete_item(self, item_id):
        """Удалить товар"""
        try:
            response = self.client.table('wishlist_items').delete().eq('id', item_id).execute()
            return bool(response.data)
        except Exception as e:
            self.logger.error(f"Error deleting item: {e}")
            return False