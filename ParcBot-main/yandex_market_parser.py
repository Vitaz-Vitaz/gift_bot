import aiohttp
import logging
import re
import json
import asyncio
from urllib.parse import urlparse, unquote
from bs4 import BeautifulSoup

class YandexMarketParser:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.session = None

    async def get_session(self):
        if not self.session:
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(timeout=timeout)
        return self.session

    async def parse_product(self, url):
        """Парсинг товара с Яндекс Маркет"""
        try:
            self.logger.info(f"Парсим Яндекс Маркет URL: {url}")
            

            normalized_url = self._normalize_url(url)
            

            product_info = await self._parse_via_api(normalized_url, url)
            if product_info and product_info.get('name') != 'Товар Яндекс Маркет':
                return product_info
            

            product_info = await self._parse_direct(normalized_url, url)
            if product_info:
                return product_info
            

            return await self._create_fallback_item(url)
            
        except Exception as e:
            self.logger.error(f"Ошибка парсинга Яндекс Маркет: {e}")
            return await self._create_fallback_item(url)

    def _normalize_url(self, url):
        """Нормализует URL Яндекс Маркет"""
        parsed = urlparse(url)
        clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        
        if 'product' in clean_url:
            clean_url += '?show-uid=1'
            
        return clean_url

    async def _parse_via_api(self, normalized_url, original_url):
        """Парсинг через внутреннее API Яндекс Маркет"""
        try:
            session = await self.get_session()
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
                'Accept-Encoding': 'gzip, deflate, br',
                'Referer': 'https://market.yandex.ru/',
                'Origin': 'https://market.yandex.ru',
                'Sec-Fetch-Dest': 'empty',
                'Sec-Fetch-Mode': 'cors',
                'Sec-Fetch-Site': 'same-origin',
            }
            
            async with session.get(normalized_url, headers=headers) as response:
                if response.status == 200:
                    html = await response.text()
                    
                    with open("yandex_market_debug.html", "w", encoding="utf-8") as f:
                        f.write(html)
                    
                    product_info = self._extract_from_json_ld(html, original_url)
                    if product_info:
                        return product_info
                    
                    product_info = self._extract_from_initial_state(html, original_url)
                    if product_info:
                        return product_info
                    
                    product_info = self._extract_from_apiary_data(html, original_url)
                    if product_info:
                        return product_info
                    
                    product_info = self._extract_from_microdata(html, original_url)
                    if product_info:
                        return product_info
            
            return None
            
        except Exception as e:
            self.logger.error(f"Ошибка API парсинга Яндекс Маркет: {e}")
            return None

    def _extract_from_json_ld(self, html, url):
        """Извлечение данных из JSON-LD микроразметки"""
        try:
            json_ld_pattern = r'<script type="application/ld\+json">(.*?)</script>'
            matches = re.findall(json_ld_pattern, html, re.DOTALL)
            
            for match in matches:
                try:
                    data = json.loads(match)
                    if data.get('@type') in ['Product', 'Offer']:
                        name = data.get('name') or data.get('productName')
                        price = data.get('price') or data.get('offers', {}).get('price')
                        
                        if name:
                            return {
                                'name': name[:150],
                                'price': f"{price} ₽" if price else "Цена не указана",
                                'image': data.get('image') or '',
                                'url': url
                            }
                except json.JSONDecodeError:
                    continue
            return None
        except Exception as e:
            self.logger.error(f"Ошибка извлечения JSON-LD: {e}")
            return None

    def _extract_from_initial_state(self, html, url):
        """Извлечение данных из window.__INITIAL_STATE__"""
        try:
            pattern = r'window\.__INITIAL_STATE__\s*=\s*({.*?});'
            match = re.search(pattern, html, re.DOTALL)
            
            if match:
                data = json.loads(match.group(1))
                
                def find_product_data(obj, path=""):
                    if isinstance(obj, dict):
                        for key, value in obj.items():
                            if key in ['product', 'item', 'offer', 'goods', 'productInfo'] and isinstance(value, dict):
                                product_data = value
                                name = product_data.get('name') or product_data.get('title') or product_data.get('productName')
                                price_data = product_data.get('price') or product_data.get('priceInfo') or {}
                                
                                if name:
                                    price = "Цена не указана"
                                    if isinstance(price_data, dict):
                                        price_value = price_data.get('value') or price_data.get('current') or price_data.get('amount')
                                        if price_value:
                                            price = f"{price_value} ₽"
                                    elif isinstance(price_data, (int, float)):
                                        price = f"{price_data} ₽"
                                    
                                    image = product_data.get('image') or product_data.get('imageUrl') or product_data.get('picture') or ""
                                    
                                    return {
                                        'name': name[:150],
                                        'price': price,
                                        'image': image,
                                        'url': url
                                    }
                            
                            result = find_product_data(value, f"{path}.{key}")
                            if result:
                                return result
                    
                    elif isinstance(obj, list):
                        for item in obj:
                            result = find_product_data(item, path)
                            if result:
                                return result
                    return None
                
                return find_product_data(data)
            
            return None
        except Exception as e:
            self.logger.error(f"Ошибка извлечения из INITIAL_STATE: {e}")
            return None

    def _extract_from_apiary_data(self, html, url):
        """Извлечение данных из data-apiary-widget-data"""
        try:
            pattern = r'data-apiary-widget-data="([^"]+)"'
            matches = re.findall(pattern, html)
            
            for match in matches:
                try:
                    decoded = match.replace('&quot;', '"').replace('&#x27;', "'")
                    data = json.loads(decoded)
                    
                    product_info = self._find_product_in_data(data, url)
                    if product_info:
                        return product_info
                        
                except json.JSONDecodeError:
                    continue
            return None
        except Exception as e:
            self.logger.error(f"Ошибка извлечения из apiary data: {e}")
            return None

    def _extract_from_microdata(self, html, url):
        """Извлечение данных из микроразметки с помощью BeautifulSoup"""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # Ищем название в заголовке
            title = soup.find('title')
            name = None
            if title and title.text:
                name = title.text.strip()
                if ' - Яндекс Маркет' in name:
                    name = name.split(' - Яндекс Маркет')[0]
            
            # Ищем цену
            price = None
            price_selectors = [
                '[data-autotest-currency="RUB"]',
                '[data-auto="price-value"]',
                '.price',
                '[class*="price"]',
                '[data-zone-name="price"]'
            ]
            
            for selector in price_selectors:
                price_elem = soup.select_one(selector)
                if price_elem and price_elem.text:
                    price_text = price_elem.text.strip()
                    price_match = re.search(r'(\d[\d\s]*)', price_text.replace(' ', ''))
                    if price_match:
                        price = f"{price_match.group(1)} ₽"
                        break
            
            # Ищем изображение
            image = ""
            img_selectors = [
                '[data-auto="product-image"] img',
                '.product-image img',
                'img[alt*="товар"]',
                'img[src*="avatars.mds.yandex.net"]'
            ]
            
            for selector in img_selectors:
                img_elem = soup.select_one(selector)
                if img_elem and img_elem.get('src'):
                    image = img_elem['src']
                    if image.startswith('//'):
                        image = 'https:' + image
                    break
            
            if name and name != 'Яндекс Маркет':
                return {
                    'name': name[:150],
                    'price': price or "Цена не указана",
                    'image': image,
                    'url': url
                }
            
            return None
            
        except Exception as e:
            self.logger.error(f"Ошибка микроразметки: {e}")
            return None

    def _find_product_in_data(self, obj, url):
        """Рекурсивный поиск данных о товаре в JSON"""
        if isinstance(obj, dict):
            name = obj.get('name') or obj.get('title') or obj.get('productName')
            if name:
                price_data = obj.get('price') or obj.get('priceInfo') or {}
                price = "Цена не указана"
                
                if isinstance(price_data, dict):
                    price_value = price_data.get('value') or price_data.get('current') or price_data.get('amount')
                    if price_value:
                        price = f"{price_value} ₽"
                elif isinstance(price_data, (int, float)):
                    price = f"{price_data} ₽"
                
                image = obj.get('image') or obj.get('imageUrl') or obj.get('picture') or ""
                
                return {
                    'name': name[:150],
                    'price': price,
                    'image': image,
                    'url': url
                }
            
            for value in obj.values():
                if isinstance(value, (dict, list)):
                    result = self._find_product_in_data(value, url)
                    if result:
                        return result
        
        elif isinstance(obj, list):
            for item in obj:
                result = self._find_product_in_data(item, url)
                if result:
                    return result
        
        return None

    async def _parse_direct(self, normalized_url, original_url):
        """Прямой парсинг HTML страницы"""
        try:
            session = await self.get_session()
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
                'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
            }
            
            async with session.get(normalized_url, headers=headers) as response:
                if response.status == 200:
                    html = await response.text()
                    
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    title = soup.find('title')
                    name = "Товар Яндекс Маркет"
                    if title and title.text:
                        name = title.text.strip()
                        if ' - Яндекс Маркет' in name:
                            name = name.split(' - Яндекс Маркет')[0]
                    
                    price = "Цена не указана"
                    price_selectors = [
                        '[data-autotest-currency="RUB"]',
                        '[data-auto="price-value"]',
                        '.price',
                        '[data-zone-name="price"]',
                        '[class*="price"]'
                    ]
                    
                    for selector in price_selectors:
                        price_elem = soup.select_one(selector)
                        if price_elem and price_elem.text:
                            price_text = price_elem.text.strip()
                            price_match = re.search(r'(\d[\d\s]*)', price_text.replace(' ', ''))
                            if price_match:
                                price = f"{price_match.group(1)} ₽"
                                break
                    
                    return {
                        'name': name[:150],
                        'price': price,
                        'image': "",
                        'url': original_url
                    }
            
            return None
            
        except Exception as e:
            self.logger.error(f"Ошибка прямого парсинга: {e}")
            return None

    async def _create_fallback_item(self, url):
        """Создание резервного объекта товара"""
        try:
            parsed = urlparse(url)
            path_parts = parsed.path.split('/')
            
            name = "Товар Яндекс Маркет"
            for part in path_parts:
                if part and not part.isdigit() and len(part) > 3:
                    name = part.replace('-', ' ').title()
                    break
            
            return {
                'name': name[:100],
                'price': "Цена не указана",
                'image': "",
                'url': url
            }
        except:
            return {
                'name': "Товар Яндекс Маркет",
                'price': "Цена не указана",
                'image': "",
                'url': url
            }

    async def close(self):
        """Закрытие сессии"""
        if self.session:
            await self.session.close()