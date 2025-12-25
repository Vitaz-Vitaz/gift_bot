import json
import logging
import re
import asyncio
from urllib.parse import urlparse, quote
import aiohttp
import random
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)

class OzonParser:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.playwright = None
        self.browser = None
        self.page = None
        
        # User-Agent для ротации
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15",
            "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36"
        ]
    
    async def parse_product(self, url: str) -> dict:
        """Парсинг товара Ozon с использованием Playwright"""
        try:
            self.logger.info(f"Парсинг Ozon с Playwright: {url}")
            
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            # Используем Playwright для парсинга
            result = await self._parse_with_playwright(url)
            if result and result['name'] != "Товар OZON":
                return result
            
            # Fallback: старый метод
            return await self._parse_without_playwright(url)
                
        except Exception as e:
            self.logger.error(f"Общая ошибка парсинга: {e}")
            name = self._extract_name_from_url(url)
            return {
                'name': name[:100],
                'price': "Цена не указана",
                'image': "",
                'url': url
            }
    
    async def _parse_with_playwright(self, url: str) -> dict:
        """Парсинг с использованием Playwright"""
        try:
            await self._setup_browser()
            await self.page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await self._human_delay(2, 3)
            
            # Ждем заголовок
            try:
                await self.page.wait_for_selector("h1", timeout=10000)
            except:
                self.logger.warning(f"Заголовок не найден: {url}")
            
            # Получаем контент страницы
            content = await self.page.content()
            
            # Извлекаем название
            title_elem = await self.page.query_selector("h1")
            title = await title_elem.text_content() if title_elem else "Неизвестно"
            
            # Извлекаем цену
            price = await self._parse_price_playwright(content)
            formatted_price = f"{price} ₽" if price is not None else "Цена не указана"
            
            # Очищаем название
            clean_title = self._clean_product_name(title)
            
            self.logger.info(f"Playwright результат: {clean_title[:30]}... | Цена: {formatted_price}")
            
            return {
                'name': clean_title[:150],
                'price': formatted_price,
                'image': "",
                'url': url
            }
            
        except Exception as e:
            self.logger.warning(f"Ошибка Playwright парсинга: {e}")
            return None
        finally:
            await self._close_browser()
    
    async def _setup_browser(self):
        """Настройка браузера Playwright"""
        if not self.playwright:
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--disable-dev-shm-usage",
                    "--no-sandbox",
                    "--disable-web-security",
                    "--disable-features=VizDisplayCompositor"
                ],
                slow_mo=50
            )
            
            self.context = await self.browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent=random.choice(self.user_agents),
                java_script_enabled=True,
                ignore_https_errors=True
            )
            
            await self.context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
                Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            """)
            
            self.page = await self.context.new_page()
            self.page.set_default_timeout(15000)
            self.page.set_default_navigation_timeout(20000)
    
    async def _close_browser(self):
        """Закрытие браузера Playwright"""
        try:
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
        except:
            pass
    
    async def _human_delay(self, min_sec=1, max_sec=3):
        """Искусственная задержка для имитации человека"""
        await asyncio.sleep(random.uniform(min_sec, max_sec))
    
    async def _parse_price_playwright(self, content: str):
        """Извлечение цены из контента страницы"""
        try:
            # Пробуем найти цену через JSON
            json_patterns = [
                r'window\.__INITIAL_STATE__\s*=\s*({.*?});',
                r'<script[^>]*data-widget[^>]*>([^<]*)</script>',
            ]
            
            for pattern in json_patterns:
                matches = re.findall(pattern, content, re.DOTALL)
                for match in matches:
                    try:
                        if isinstance(match, str) and match.startswith('{'):
                            data = json.loads(match)
                            
                            def find_price(obj):
                                if isinstance(obj, dict):
                                    for key, value in obj.items():
                                        if key in ['price', 'currentPrice', 'finalPrice', 'amount'] and value:
                                            if isinstance(value, (int, float)):
                                                return int(value)
                                            elif isinstance(value, str) and value.isdigit():
                                                return int(value)
                                        if isinstance(value, (dict, list)):
                                            result = find_price(value)
                                            if result:
                                                return result
                                elif isinstance(obj, list):
                                    for item in obj:
                                        result = find_price(item)
                                        if result:
                                            return result
                                return None
                            
                            found_price = find_price(data)
                            if found_price:
                                return found_price
                    except:
                        continue
            
            # Пробуем найти через CSS селекторы
            price_selectors = [
                "[data-widget='webPrice']",
                "[data-widget='price']",
                ".price",
                "[class*='price']",
                ".c3118",
                ".yo3",
            ]
            
            for selector in price_selectors:
                try:
                    price_elem = await self.page.query_selector(selector)
                    if price_elem:
                        price_text = await price_elem.text_content()
                        if price_text:
                            price_match = re.search(r'(\d[\d\s]*)\s*[₽ррубRUB]', 
                                                   price_text.replace(',', '').replace('\xa0', ''))
                            if price_match:
                                price_str = price_match.group(1).replace(' ', '').replace('\u2009', '')
                                if price_str.isdigit():
                                    return int(price_str)
                except:
                    continue
            
            return None
            
        except Exception as e:
            self.logger.warning(f"Ошибка парсинга цены: {e}")
            return None
    
    def _clean_product_name(self, name: str) -> str:
        """Очистка названия товара"""
        if not name:
            return "Товар OZON"
        
        # Убираем лишние части
        separators = [' — ', ' - ', ' | ', ' • ', ' :: ', ' / ', ' ~ ']
        for sep in separators:
            if sep in name:
                parts = name.split(sep)
                for part in parts:
                    clean_part = part.strip()
                    if clean_part and 'ozon' not in clean_part.lower() and len(clean_part) > 5:
                        return clean_part
        
        # Убираем "OZON" из названия
        if 'ozon' in name.lower():
            name = re.sub(r'\s*ozon\s*', ' ', name, flags=re.IGNORECASE)
        
        return name.strip()
    
    async def _parse_without_playwright(self, url: str) -> dict:
        """Парсинг без Playwright (fallback)"""
        try:
            headers = {
                "User-Agent": random.choice(self.user_agents),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
                "Accept-Encoding": "gzip, deflate, br",
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=10) as response:
                    if response.status == 200:
                        html = await response.text()
                        
                        # Извлекаем название
                        name = self._extract_name_from_html(html, url)
                        
                        # Извлекаем цену
                        price = self._extract_price_from_html(html)
                        
                        formatted_price = f"{price} ₽" if price else "Цена не указана"
                        
                        return {
                            'name': name[:150],
                            'price': formatted_price,
                            'image': "",
                            'url': url
                        }
            
            return self._create_fallback_item(url)
            
        except Exception as e:
            self.logger.warning(f"Ошибка fallback парсинга: {e}")
            return self._create_fallback_item(url)
    
    def _extract_name_from_html(self, html: str, url: str) -> str:
        """Извлечение названия из HTML"""
        try:
            # 1. Из title
            title_match = re.search(r'<title[^>]*>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
            if title_match:
                title = title_match.group(1).strip()
                for sep in [' — ', ' - ', ' | ', ' • ']:
                    if sep in title:
                        parts = title.split(sep)
                        for part in parts:
                            clean_part = part.strip()
                            if clean_part and 'ozon' not in clean_part.lower() and len(clean_part) > 5:
                                return clean_part
                return title
            
            # 2. Из h1
            h1_match = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.IGNORECASE | re.DOTALL)
            if h1_match:
                h1_text = h1_match.group(1).strip()
                h1_text = re.sub(r'<[^>]+>', '', h1_text)
                if h1_text and len(h1_text) > 3:
                    return h1_text
            
            # 3. Из meta og:title
            meta_match = re.search(r'<meta[^>]*property="og:title"[^>]*content="([^"]+)"', html, re.IGNORECASE)
            if meta_match:
                meta_title = meta_match.group(1).strip()
                if meta_title and len(meta_title) > 3:
                    return meta_title
            
            # 4. Из URL как fallback
            return self._extract_name_from_url(url)
            
        except Exception as e:
            self.logger.warning(f"Ошибка извлечения названия: {e}")
            return self._extract_name_from_url(url)
    
    def _extract_price_from_html(self, html: str):
        """Извлечение цены из HTML"""
        try:
            price = None
            
            # 1. JSON-LD (структурированные данные)
            json_ld_pattern = r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>'
            json_ld_matches = re.findall(json_ld_pattern, html, re.DOTALL | re.IGNORECASE)
            
            for match in json_ld_matches:
                try:
                    data = json.loads(match)
                    
                    # Ищем цену в разных местах JSON
                    def find_price(obj):
                        if isinstance(obj, dict):
                            for key, value in obj.items():
                                if key in ['price', 'currentPrice', 'finalPrice', 'amount', 'productPrice'] and value:
                                    if isinstance(value, (int, float)):
                                        return int(value)
                                    elif isinstance(value, str) and value.replace('.', '').replace(',', '').isdigit():
                                        return int(float(value.replace(',', '.')))
                                
                                if isinstance(value, (dict, list)):
                                    result = find_price(value)
                                    if result:
                                        return result
                        
                        elif isinstance(obj, list):
                            for item in obj:
                                result = find_price(item)
                                if result:
                                    return result
                        
                        return None
                    
                    found_price = find_price(data)
                    if found_price:
                        price = found_price
                        break
                except:
                    continue
            
            # 2. JavaScript данные
            if not price:
                js_patterns = [
                    r'"price":\s*["]?(\d+\.?\d*)["]?',
                    r'"finalPrice":\s*["]?(\d+\.?\d*)["]?',
                    r'"currentPrice":\s*["]?(\d+\.?\d*)["]?',
                    r'"productPrice":\s*["]?(\d+\.?\d*)["]?',
                    r'"amount":\s*["]?(\d+\.?\d*)["]?',
                ]
                
                for pattern in js_patterns:
                    matches = re.findall(pattern, html)
                    for match in matches:
                        try:
                            price_val = float(match.replace(',', '.'))
                            if price_val > 0:
                                price = int(price_val)
                                break
                        except:
                            continue
            
            # 3. HTML текст (видимая цена на странице)
            if not price:
                html_patterns = [
                    r'(\d[\d\s]*)\s*[₽рубRUB]',
                    r'class="[^"]*price[^"]*"[^>]*>([^<]+)<',
                    r'data-test-id="price"[^>]*>([^<]+)<',
                    r'itemprop="price"[^>]*>([^<]+)<',
                    r'content="(\d+)"[^>]*itemprop="price"',
                    r'data-price="(\d+)"',
                ]
                
                for pattern in html_patterns:
                    matches = re.findall(pattern, html, re.IGNORECASE)
                    for match in matches:
                        try:
                            clean_match = re.sub(r'[^\d]', '', str(match).strip())
                            if clean_match and clean_match.isdigit():
                                price_val = int(clean_match)
                                if price_val > 0:
                                    price = price_val
                                    break
                        except:
                            continue
            
            return price
            
        except Exception as e:
            self.logger.warning(f"Ошибка извлечения цены: {e}")
            return None
    
    def _extract_name_from_url(self, url: str) -> str:
        """Извлечение названия из URL"""
        try:
            parsed = urlparse(url)
            path = parsed.path
            
            if '/product/' in path:
                product_part = path.split('/product/')[1].split('/')[0]
                if product_part:
                    parts = product_part.split('-')
                    # Фильтруем ID и короткие слова
                    filtered = []
                    for part in parts:
                        # Пропускаем длинные цифровые ID
                        if not (part.isdigit() and len(part) > 6):
                            # Пропускаем короткие слова
                            if len(part) > 2 or part.isdigit():
                                filtered.append(part.capitalize())
                    
                    if filtered:
                        name = ' '.join(filtered[:5])
                        return name
            
            return "Товар OZON"
        except:
            return "Товар OZON"
    
    def _create_fallback_item(self, url: str) -> dict:
        """Создание резервного объекта товара"""
        name = self._extract_name_from_url(url)
        return {
            'name': name[:100],
            'price': "Цена не указана",
            'image': "",
            'url': url
        }
    
    async def close(self):
        """Закрытие сессии"""
        try:
            await self._close_browser()
        except:
            pass