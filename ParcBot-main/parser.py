# parser.py - основной парсер, который использует готовый Ozon парсер
import json
import requests
import logging
import re
import time
import asyncio
from yandex_market_parser import YandexMarketParser

# Импортируем готовый Ozon парсер
from ozon_telegram_parser import OzonTelegramParser

logger = logging.getLogger(__name__)

class ProductParser:
    def __init__(self):
        self.session = requests.Session()
        self.logger = logging.getLogger(__name__)
        self.ozon_parser = OzonTelegramParser()  # Используем готовый парсер
        self.yandex_parser = YandexMarketParser()
    
    async def parse_product(self, url):
        """Основной метод парсинга"""
        try:
            self.logger.info(f"Парсим URL: {url}")
            
            # Исправляем URL если он не полный
            if "ozon.ru" in url and not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            if "wildberries.ru" in url:
                return self._parse_wb_api_v2(url)
            elif "ozon.ru" in url:
                return await self._parse_ozon_with_parser(url)
            elif "market.yandex.ru" in url or "yandex.ru" in url:
                return await self._parse_yandex_async(url)
            else:
                return self._create_fallback_item(url)
                
        except Exception as e:
            self.logger.error(f"Ошибка парсинга: {e}")
            return self._create_fallback_item(url)
    
    async def _parse_ozon_with_parser(self, url: str) -> dict:
        """Парсинг Ozon с использованием готового парсера"""
        try:
            # Используем готовый парсер для поиска товаров
            search_query = self._extract_search_query_from_url(url)
            
            if search_query:
                # Ищем товары по запросу
                df, stats = await self.ozon_parser.search_products(
                    query=search_query,
                    pages=1,
                    max_products=5
                )
                
                if df is not None and len(df) > 0:
                    # Берем первый товар из результатов
                    first_product = df.iloc[0]
                    
                    name = first_product['Название'][:150] if pd.notna(first_product['Название']) else "Товар OZON"
                    price = first_product['Цена'] if pd.notna(first_product['Цена']) else "Цена не указана"
                    product_url = first_product['Ссылка'] if pd.notna(first_product['Ссылка']) else url
                    
                    return {
                        'name': name,
                        'price': price,
                        'image': "",
                        'url': product_url
                    }
            
            # Если не нашли через поиск, парсим прямую ссылку
            return await self._parse_ozon_direct(url)
            
        except Exception as e:
            self.logger.error(f"Ошибка парсинга Ozon: {e}")
            return self._create_ozon_fallback(url)
    
    async def _parse_ozon_direct(self, url: str) -> dict:
        """Прямой парсинг товара Ozon"""
        try:
            # Используем готовый парсер для прямого парсинга
            product_data = await self.ozon_parser.parse_product(url)
            
            if product_data and 'Название' in product_data:
                name = product_data['Название'][:150] if product_data['Название'] != "Ошибка парсинга" else "Товар OZON"
                price = product_data['Цена'] if product_data['Цена'] else "Цена не указана"
                
                return {
                    'name': name,
                    'price': price,
                    'image': "",
                    'url': url
                }
            else:
                return self._create_ozon_fallback(url)
                
        except Exception as e:
            self.logger.error(f"Ошибка прямого парсинга Ozon: {e}")
            return self._create_ozon_fallback(url)
    
    def _extract_search_query_from_url(self, url: str) -> str:
        """Извлечение поискового запроса из URL Ozon"""
        try:
            # Пример URL: https://www.ozon.ru/product/smartfon-apple-iphone-15-128-gb-chernyy-1193769479/
            if '/product/' in url:
                # Извлекаем часть после /product/
                parts = url.split('/product/')[1].split('/')[0]
                if parts:
                    # Разделяем по дефисам
                    words = parts.split('-')
                    # Фильтруем цифровые ID
                    filtered = []
                    for word in words:
                        if not word.isdigit() or len(word) < 6:
                            filtered.append(word)
                    
                    if filtered:
                        # Берем первые 3-4 слова
                        search_query = ' '.join(filtered[:4])
                        return search_query
            
            return None
        except:
            return None
    
    def _create_ozon_fallback(self, url: str) -> dict:
        """Fallback для Ozon"""
        name = self._extract_name_from_url(url, "OZON")
        return {
            'name': name,
            'price': "Цена не указана",
            'image': "",
            'url': url
        }
    
    def _extract_name_from_url(self, url: str, shop_name: str = "Товар") -> str:
        """Извлечение названия из URL"""
        try:
            if '/product/' in url:
                parts = url.split('/product/')
                if len(parts) > 1:
                    product_part = parts[1].split('?')[0].split('/')[0]
                    if product_part and '-' in product_part:
                        words = product_part.split('-')
                        filtered_words = []
                        for word in words:
                            if not word.isdigit() or len(word) < 6:
                                filtered_words.append(word.capitalize())
                        
                        if filtered_words:
                            return ' '.join(filtered_words)
            
            return f"Товар {shop_name}"
        except:
            return f"Товар {shop_name}"
    
    # Методы для Wildberries и Яндекс Маркет остаются без изменений
    def _parse_wb_api_v2(self, url):
        """Парсинг Wildberries через API v2"""
        try:
            # Существующий код для Wildberries
            nm_id = None
            match = re.search(r'/(\d+)/', url)
            if match:
                nm_id = match.group(1)
            
            if not nm_id:
                return self._create_fallback_item(url, "Wildberries")
            
            api_url = f"https://card.wb.ru/cards/detail?nm={nm_id}"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
            }
            
            response = self.session.get(api_url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get('data', {}).get('products'):
                    product = data['data']['products'][0]
                    
                    name = product.get('name', '')
                    price = product.get('salePriceU')
                    
                    if price:
                        formatted_price = f"{int(price/100)} ₽"
                    else:
                        formatted_price = "Цена не указана"
                    
                    image_url = ""
                    if product.get('colors'):
                        first_color = product['colors'][0]
                        if first_color.get('previewImage'):
                            image_url = first_color['previewImage']
                    
                    return {
                        'name': name[:150] if name else "Товар Wildberries",
                        'price': formatted_price,
                        'image': image_url,
                        'url': url
                    }
            
            return self._create_fallback_item(url, "Wildberries")
            
        except Exception as e:
            self.logger.error(f"Ошибка парсинга WB: {e}")
            return self._create_fallback_item(url, "Wildberries")
    
    async def _parse_yandex_async(self, url):
        """Асинхронный парсинг Яндекс Маркета"""
        try:
            result = await self.yandex_parser.parse_product(url)
            if result:
                return result
            else:
                return self._create_fallback_item(url, "Яндекс Маркет")
        except Exception as e:
            self.logger.error(f"Ошибка парсинга Яндекс: {e}")
            return self._create_fallback_item(url, "Яндекс Маркет")
    
    def _create_fallback_item(self, url, shop_name="Товар"):
        """Создание резервного объекта товара"""
        return {
            'name': f"Товар {shop_name}",
            'price': "Цена не указана",
            'image': "",
            'url': url
        }
    
    async def close(self):
        """Закрытие сессий"""
        try:
            if hasattr(self.ozon_parser, 'close'):
                await self.ozon_parser.close()
            if hasattr(self.yandex_parser, 'close'):
                await self.yandex_parser.close()
        except:
            pass