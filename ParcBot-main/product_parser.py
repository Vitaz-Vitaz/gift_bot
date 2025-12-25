# parser.py - исправляем метод parse_product для Ozon
import json
import requests
import logging
import re
import time
import asyncio
from yandex_market_parser import YandexMarketParser
from ozon_parser import OzonParser  # Используем Playwright парсе

class ProductParser:
    def __init__(self):
        self.session = requests.Session()
        self.logger = logging.getLogger(__name__)
        self.ozon_parser = OzonParser()  # Теперь с Playwright
        self.yandex_parser = YandexMarketParser()

    async def parse_product(self, url):
        """Основной метод парсинга"""
        try:
            self.logger.info(f"Парсим URL: {url}")
            
            if not url.startswith(('http://', 'https://')):
                if "ozon.ru" in url:
                    url = 'https://' + url
                elif "wildberries.ru" in url:
                    url = 'https://' + url
            
            if "wildberries.ru" in url:
                return await self._parse_wb_api_v2(url)
            elif "ozon.ru" in url:
                return await self.ozon_parser.parse_product(url)
            elif "market.yandex.ru" in url or "yandex.ru" in url:
                return await self.yandex_parser.parse_product(url)
            else:
                return self._create_fallback_item(url)
                
        except Exception as e:
            self.logger.error(f"Ошибка парсинга: {e}")
            return self._create_fallback_item(url)
    
    async def _parse_ozon_simple(self, url: str) -> dict:
        """Простой парсинг Ozon без браузера"""
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
                "Accept-Encoding": "gzip, deflate, br",
            }
            
            response = self.session.get(url, headers=headers, timeout=10)
            
            if response.status_code != 200:
                return self._create_ozon_fallback(url)
            
            html = response.text
            
            # Извлекаем название
            name = self._extract_ozon_name(html, url)
            
            # Извлекаем цену
            price = self._extract_ozon_price(html)
            
            formatted_price = f"{price} ₽" if price else "Цена не указана"
            
            return {
                'name': name[:150],
                'price': formatted_price,
                'image': "",
                'url': url
            }
            
        except Exception as e:
            self.logger.error(f"Ошибка парсинга Ozon: {e}")
            return self._create_ozon_fallback(url)
    
    def _extract_ozon_name(self, html: str, url: str) -> str:
        """Извлечение названия товара Ozon"""
        try:
            # Пробуем из title
            title_match = re.search(r'<title[^>]*>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
            if title_match:
                title = title_match.group(1).strip()
                # Очищаем
                if ' — ' in title:
                    title = title.split(' — ')[0]
                elif ' - ' in title:
                    title = title.split(' - ')[0]
                elif ' | ' in title:
                    title = title.split(' | ')[0]
                
                if title and 'ozon' not in title.lower():
                    return title
            
            # Пробуем h1
            h1_match = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.IGNORECASE | re.DOTALL)
            if h1_match:
                h1_text = h1_match.group(1).strip()
                h1_text = re.sub(r'<[^>]+>', '', h1_text)
                if h1_text and len(h1_text) > 3:
                    return h1_text
            
            # Пробуем из URL
            return self._extract_name_from_url(url, "OZON")
            
        except Exception as e:
            self.logger.warning(f"Ошибка извлечения названия Ozon: {e}")
            return self._extract_name_from_url(url, "OZON")
    
    def _extract_ozon_price(self, html: str):
        """Извлечение цены Ozon"""
        try:
            # Пробуем в JSON-LD
            json_ld_pattern = r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>'
            matches = re.findall(json_ld_pattern, html, re.DOTALL | re.IGNORECASE)
            
            for match in matches:
                try:
                    data = json.loads(match)
                    if isinstance(data, dict):
                        # Ищем цену
                        price = None
                        
                        # Пробуем разные пути
                        if 'offers' in data and isinstance(data['offers'], dict) and 'price' in data['offers']:
                            price = data['offers']['price']
                        elif 'price' in data:
                            price = data['price']
                        
                        if price:
                            if isinstance(price, (int, float)):
                                return int(price)
                            elif isinstance(price, str) and price.replace('.', '').isdigit():
                                return int(float(price))
                except:
                    continue
            
            # Пробуем в JavaScript данных
            js_patterns = [
                r'"price":\s*["]?(\d+\.?\d*)["]?',
                r'"finalPrice":\s*["]?(\d+\.?\d*)["]?',
                r'"currentPrice":\s*["]?(\d+\.?\d*)["]?',
            ]
            
            for pattern in js_patterns:
                matches = re.findall(pattern, html)
                for match in matches:
                    try:
                        price_val = float(match)
                        if price_val > 0:
                            return int(price_val)
                    except:
                        continue
            
            return None
            
        except Exception as e:
            self.logger.warning(f"Ошибка извлечения цены Ozon: {e}")
            return None
    
    def _extract_name_from_url(self, url: str, shop_name: str = "Товар") -> str:
        """Извлечение названия из URL"""
        try:
            # Извлекаем часть после /product/
            if '/product/' in url:
                parts = url.split('/product/')
                if len(parts) > 1:
                    product_part = parts[1].split('?')[0].split('/')[0]
                    if product_part and '-' in product_part:
                        # Преобразуем "729-raketka-dlya-nastolnogo-tennisa-1748743402"
                        # в "729 Raketka Dlya Nastolnogo Tennisa"
                        words = product_part.split('-')
                        # Фильтруем цифровые ID в конце
                        filtered_words = []
                        for word in words:
                            if not word.isdigit() or len(word) < 6:  # Игнорируем длинные цифровые ID
                                filtered_words.append(word.capitalize())
                        
                        if filtered_words:
                            return ' '.join(filtered_words)
            
            return f"Товар {shop_name}"
        except:
            return f"Товар {shop_name}"
    
    def _create_ozon_fallback(self, url: str) -> dict:
        """Fallback для Ozon"""
        name = self._extract_name_from_url(url, "OZON")
        return {
            'name': name,
            'price': "Цена не указана",
            'image': "",
            'url': url
        }
    
    # Остальные методы остаются без изменений...
    def _parse_wb_api_v2(self, url):
        # Существующий код...
        pass
    
    async def _parse_yandex_async(self, url):
        # Существующий код...
        pass
    
    def _create_fallback_item(self, url, shop_name="Товар"):
        # Существующий код...
        pass