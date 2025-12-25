import logging
from datetime import datetime, timedelta
from config import SUPABASE_URL, SUPABASE_KEY
import supabase

logger = logging.getLogger(__name__)

class StatsManager:
    def __init__(self):
        self.client = supabase.create_client(SUPABASE_URL, SUPABASE_KEY)
    
    async def track_user_action(self, user_id: str, username: str = None, action_type: str = "visit"):
        """Отслеживание действия пользователя"""
        try:
            # Проверяем, есть ли уже статистика пользователя
            response = self.client.table('user_stats').select('*').eq('user_id', str(user_id)).execute()
            
            if response.data:
                # Обновляем существующую запись
                self.client.table('user_stats').update({
                    'last_seen': datetime.now().isoformat(),
                    'total_actions': response.data[0]['total_actions'] + 1,
                    'username': username or response.data[0].get('username', '')
                }).eq('user_id', str(user_id)).execute()
            else:
                # Создаем новую запись
                self.client.table('user_stats').insert({
                    'user_id': str(user_id),
                    'username': username,
                    'first_seen': datetime.now().isoformat(),
                    'last_seen': datetime.now().isoformat(),
                    'total_actions': 1
                }).execute()
            
            # Логируем событие
            self.log_event(user_id, action_type, {'username': username})
            
            return True
        except Exception as e:
            logger.error(f"Ошибка отслеживания действия пользователя: {e}")
            return False
    
    def track_wishlist_view(self, wishlist_id: str, viewer_user_id: str = None, viewer_username: str = None):
        """Отслеживание просмотра вишлиста"""
        try:
            self.client.table('wishlist_views').insert({
                'wishlist_id': wishlist_id,
                'viewer_user_id': str(viewer_user_id) if viewer_user_id else None,
                'viewer_username': viewer_username,
                'viewed_at': datetime.now().isoformat()
            }).execute()
            
            # Логируем событие просмотра
            if viewer_user_id:
                self.log_event(viewer_user_id, 'view_wishlist', {'wishlist_id': wishlist_id})
            
            return True
        except Exception as e:
            logger.error(f"Ошибка отслеживания просмотра вишлиста: {e}")
            return False
    
    def track_wishlist_creation(self, user_id: str):
        """Отслеживание создания вишлиста"""
        try:
            self.client.table('user_stats').update({
                'wishlists_created': self._increment_field('wishlists_created', user_id)
            }).eq('user_id', str(user_id)).execute()
            
            self.log_event(user_id, 'create_wishlist')
            return True
        except Exception as e:
            logger.error(f"Ошибка отслеживания создания вишлиста: {e}")
            return False
    
    def track_item_added(self, user_id: str):
        """Отслеживание добавления товара"""
        try:
            self.client.table('user_stats').update({
                'items_added': self._increment_field('items_added', user_id)
            }).eq('user_id', str(user_id)).execute()
            
            self.log_event(user_id, 'add_item')
            return True
        except Exception as e:
            logger.error(f"Ошибка отслеживания добавления товара: {e}")
            return False
    
    def track_item_reserved(self, user_id: str):
        """Отслеживание бронирования товара"""
        try:
            self.client.table('user_stats').update({
                'items_reserved': self._increment_field('items_reserved', user_id)
            }).eq('user_id', str(user_id)).execute()
            
            self.log_event(user_id, 'reserve_item')
            return True
        except Exception as e:
            logger.error(f"Ошибка отслеживания бронирования товара: {e}")
            return False
    
    def _increment_field(self, field_name: str, user_id: str):
        """Получает текущее значение поля и инкрементирует его"""
        response = self.client.table('user_stats').select(field_name).eq('user_id', str(user_id)).execute()
        
        if response.data:
            current_value = response.data[0].get(field_name, 0)
            return current_value + 1
        return 1
    
    def log_event(self, user_id: str, event_type: str, event_data: dict = None):
        """Логирование события"""
        try:
            self.client.table('user_events').insert({
                'user_id': str(user_id),
                'event_type': event_type,
                'event_data': event_data or {},
                'created_at': datetime.now().isoformat()
            }).execute()
        except Exception as e:
            logger.error(f"Ошибка логирования события: {e}")
    
    def get_overall_stats(self):
        """Получить общую статистику"""
        try:
            # Общее количество пользователей
            users_response = self.client.table('user_stats').select('*').execute()
            total_users = len(users_response.data) if users_response.data else 0
            
            # Активные пользователи за последние 30 дней
            thirty_days_ago = (datetime.now() - timedelta(days=30)).isoformat()
            active_users_response = self.client.table('user_stats') \
                .select('*') \
                .gte('last_seen', thirty_days_ago) \
                .execute()
            active_users = len(active_users_response.data) if active_users_response.data else 0
            
            # Общее количество вишлистов
            wishlists_response = self.client.table('wishlists').select('*').execute()
            total_wishlists = len(wishlists_response.data) if wishlists_response.data else 0
            
            # Общее количество товаров
            items_response = self.client.table('wishlist_items').select('*').execute()
            total_items = len(items_response.data) if items_response.data else 0
            
            # Забронированные товары
            reserved_items_response = self.client.table('wishlist_items') \
                .select('*') \
                .eq('reserved', True) \
                .execute()
            reserved_items = len(reserved_items_response.data) if reserved_items_response.data else 0
            
            # Просмотры вишлистов
            views_response = self.client.table('wishlist_views').select('*').execute()
            total_views = len(views_response.data) if views_response.data else 0
            
            # Уникальные просмотры вишлистов
            unique_views_response = self.client.table('wishlist_views') \
                .select('wishlist_id') \
                .execute()
            
            unique_wishlists = set()
            if unique_views_response.data:
                for view in unique_views_response.data:
                    unique_wishlists.add(view['wishlist_id'])
            unique_views = len(unique_wishlists)
            
            # Статистика по дням (последние 7 дней)
            week_stats = self._get_week_stats()
            
            return {
                'total_users': total_users,
                'active_users': active_users,
                'total_wishlists': total_wishlists,
                'total_items': total_items,
                'reserved_items': reserved_items,
                'reservation_rate': (reserved_items / total_items * 100) if total_items > 0 else 0,
                'total_views': total_views,
                'unique_wishlist_views': unique_views,
                'week_stats': week_stats,
                'top_users': self._get_top_users(limit=10),
                'most_viewed_wishlists': self._get_most_viewed_wishlists(limit=10)
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения общей статистики: {e}")
            return {}
    
    def _get_week_stats(self):
        """Статистика за последние 7 дней"""
        try:
            week_stats = {}
            for i in range(7):
                date = (datetime.now() - timedelta(days=i)).date()
                date_str = date.isoformat()
                
                # Начало и конец дня
                start_of_day = f'{date_str}T00:00:00'
                end_of_day = f'{date_str}T23:59:59'
                
                # Новые пользователи за день
                new_users_response = self.client.table('user_stats') \
                    .select('*') \
                    .gte('first_seen', start_of_day) \
                    .lt('first_seen', end_of_day) \
                    .execute()
                new_users = len(new_users_response.data) if new_users_response.data else 0
                
                # Новые вишлисты за день
                new_wishlists_response = self.client.table('wishlists') \
                    .select('*') \
                    .gte('created_at', start_of_day) \
                    .lt('created_at', end_of_day) \
                    .execute()
                new_wishlists = len(new_wishlists_response.data) if new_wishlists_response.data else 0
                
                # Бронирования за день
                reserved_items_response = self.client.table('wishlist_items') \
                    .select('*') \
                    .eq('reserved', True) \
                    .gte('reserved_at', start_of_day) \
                    .lt('reserved_at', end_of_day) \
                    .execute()
                reservations = len(reserved_items_response.data) if reserved_items_response.data else 0
                
                week_stats[date_str] = {
                    'new_users': new_users,
                    'new_wishlists': new_wishlists,
                    'reservations': reservations
                }
            
            return week_stats
        except Exception as e:
            logger.error(f"Ошибка получения недельной статистики: {e}")
            return {}
    
    def _get_top_users(self, limit=10):
        """Топ пользователей по активности"""
        try:
            response = self.client.table('user_stats') \
                .select('*') \
                .order('total_actions', desc=True) \
                .limit(limit) \
                .execute()
            
            return response.data if response.data else []
        except Exception as e:
            logger.error(f"Ошибка получения топ пользователей: {e}")
            return []
    
    def _get_most_viewed_wishlists(self, limit=10):
        """Самые просматриваемые вишлисты"""
        try:
            # Получаем все просмотры
            views_response = self.client.table('wishlist_views').select('*').execute()
            
            if not views_response.data:
                return []
            
            # Считаем просмотры по вишлистам
            view_counts = {}
            for view in views_response.data:
                wishlist_id = view['wishlist_id']
                view_counts[wishlist_id] = view_counts.get(wishlist_id, 0) + 1
            
            # Сортируем по количеству просмотров
            sorted_wishlists = sorted(view_counts.items(), key=lambda x: x[1], reverse=True)[:limit]
            
            # Получаем информацию о вишлистах
            wishlist_ids = [wishlist_id for wishlist_id, _ in sorted_wishlists]
            wishlists_response = self.client.table('wishlists') \
                .select('*') \
                .in_('id', wishlist_ids) \
                .execute()
            
            if not wishlists_response.data:
                return []
            
            # Сопоставляем данные
            wishlist_dict = {w['id']: w for w in wishlists_response.data}
            result = []
            
            for wishlist_id, views in sorted_wishlists:
                if wishlist_id in wishlist_dict:
                    wishlist = wishlist_dict[wishlist_id]
                    result.append({
                        'id': wishlist['id'],
                        'user_id': wishlist['user_id'],
                        'username': wishlist.get('username', ''),
                        'created_at': wishlist['created_at'],
                        'views': views
                    })
            
            return result
            
        except Exception as e:
            logger.error(f"Ошибка получения самых просматриваемых вишлистов: {e}")
            return []
    
    def get_user_stats(self, user_id: str):
        """Получить статистику конкретного пользователя"""
        try:
            user_response = self.client.table('user_stats') \
                .select('*') \
                .eq('user_id', str(user_id)) \
                .execute()
            
            if not user_response.data:
                return None
            
            user_data = user_response.data[0]
            
            wishlists_response = self.client.table('wishlists') \
                .select('*') \
                .eq('user_id', str(user_id)) \
                .execute()
            
            wishlist_ids = [w['id'] for w in wishlists_response.data] if wishlists_response.data else []
            
            if wishlist_ids:
                items_response = self.client.table('wishlist_items') \
                    .select('*') \
                    .in_('wishlist_id', wishlist_ids) \
                    .execute()
                
                # Вычисляем среднее количество товаров
                wishlists_count = len(wishlist_ids)
                items_count = len(items_response.data) if items_response.data else 0
                avg_items_per_wishlist = items_count / wishlists_count if wishlists_count > 0 else 0
                
                user_data.update({
                    'wishlists_count': wishlists_count,
                    'items_count': items_count,
                    'avg_items_per_wishlist': round(avg_items_per_wishlist, 1),
                    # ... остальные поля
                })
            
            return user_data
            
        except Exception as e:
            self.logger.error(f"Ошибка получения статистики пользователя: {e}")
            return None