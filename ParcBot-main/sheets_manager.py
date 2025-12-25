import gspread
from google.oauth2.service_account import Credentials
import logging

class SheetsManager:
    def __init__(self, creds_file):
        self.scope = [
            'https://spreadsheets.google.com/feeds',
            'https://www.googleapis.com/auth/drive'
        ]
        self.creds = Credentials.from_service_account_file(creds_file, scopes=self.scope)
        self.client = gspread.authorize(self.creds)
        self.logger = logging.getLogger(__name__)

    def create_wishlist(self, user_id, username, first_item):
        """Создает новую таблицу вишлиста"""
        try:
            title = f"Вишлист {username}" if username else f"Вишлист пользователя {user_id}"
            
            spreadsheet = self.client.create(title)
            worksheet = spreadsheet.sheet1
            
            headers = ['Ссылка', 'Название', 'Цена', 'Фото', 'Приоритет', 'Забронировано']
            worksheet.update('A1:F1', [headers])
            
            # Форматируем заголовки
            worksheet.format('A1:F1', {
                "textFormat": {"bold": True},
                "backgroundColor": {"red": 0.9, "green": 0.9, "blue": 0.9}
            })
            

            self.add_item(spreadsheet, first_item)
            

            spreadsheet.share(None, perm_type='anyone', role='writer')
            
            self.logger.info(f"Создан вишлист для пользователя {user_id}")
            return spreadsheet.url
            
        except Exception as e:
            self.logger.error(f"Ошибка создания таблицы: {e}")
            return None

    def add_item(self, spreadsheet_url, item_data):
        """Добавляет товар в существующую таблицу"""
        try:
            spreadsheet = self.client.open_by_url(spreadsheet_url)
            worksheet = spreadsheet.sheet1
            

            new_row = [
                item_data['url'],
                item_data['name'],
                f"{item_data['price']} ₽",
                f'=IMAGE("{item_data["image"]}")',
                '',  
                'нет'  
            ]
            
            worksheet.append_row(new_row)
            self.logger.info(f"Добавлен товар в таблицу: {item_data['name']}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка добавления товара: {e}")
            return False

    def update_priority(self, spreadsheet_url, priority):
        """Обновляет приоритет последнего товара"""
        try:
            spreadsheet = self.client.open_by_url(spreadsheet_url)
            worksheet = spreadsheet.sheet1
            

            all_values = worksheet.get_all_values()
            last_row = len(all_values)
            
            worksheet.update_cell(last_row, 5, priority)
            self.logger.info(f"Обновлен приоритет: {priority}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка обновления приоритета: {e}")
            return False