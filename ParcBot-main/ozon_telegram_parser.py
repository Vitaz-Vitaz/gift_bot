# ozon_telegram_parser.py - улучшенный парсер с обходом защиты Ozon
import asyncio
import logging
import pandas as pd
import json
import re
import random
from urllib.parse import quote, urlparse
from playwright.async_api import async_playwright, TimeoutError
import tempfile
import os
from datetime import datetime

logger = logging.getLogger("ozon_telegram_parser")

class OzonTelegramParser:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None
        self.context = None
        self.logger = logging.getLogger("ozon_telegram_parser")
        self.is_headless = True  # True для продакшена, False для отладки
    
    async def human_delay(self, min_sec=1, max_sec=3):
        await asyncio.sleep(random.uniform(min_sec, max_sec))
    
    async def setup_browser(self):
        """Настройка браузера Playwright с улучшенным обходом защиты"""
        try:
            self.playwright = await async_playwright().start()
            
            # Опции для обхода защиты
            launch_options = {
                "headless": self.is_headless,
                "args": [
                    "--disable-blink-features=AutomationControlled",
                    "--disable-dev-shm-usage",
                    "--no-sandbox",
                    "--disable-web-security",
                    "--disable-features=IsolateOrigins,site-per-process",
                    "--disable-features=VizDisplayCompositor",
                    "--disable-browser-side-navigation",
                    "--disable-gpu",
                    "--disable-software-rasterizer",
                    "--disable-features=AudioServiceOutOfProcess",
                    "--disable-features=MediaRouter",
                    "--disable-background-networking",
                    "--disable-default-apps",
                    "--disable-extensions",
                    "--disable-sync",
                    "--disable-translate",
                    "--disable-background-timer-throttling",
                    "--disable-renderer-backgrounding",
                    "--disable-backgrounding-occluded-windows",
                    "--disable-breakpad",
                    "--disable-client-side-phishing-detection",
                    "--disable-component-update",
                    "--disable-domain-reliability",
                    "--disable-features=Translate",
                    "--disable-hang-monitor",
                    "--disable-ipc-flooding-protection",
                    "--disable-popup-blocking",
                    "--disable-prompt-on-repost",
                    "--disable-features=ImprovedCookieControls",
                    "--disable-features=LazyFrameLoading",
                    "--disable-features=GlobalMediaControls",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--mute-audio",
                    "--window-size=1920,1080",
                    "--lang=ru-RU,ru",
                ],
                "slow_mo": random.randint(100, 300),  # Случайные задержки
                "ignore_default_args": [
                    "--enable-automation",
                    "--disable-background-networking",
                ]
            }
            
            self.browser = await self.playwright.chromium.launch(**launch_options)
            
            # Случайный User-Agent
            user_agents = [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/120.0.0.0 Mobile/15E148 Safari/604.1",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/120.0",
            ]
            
            self.context = await self.browser.new_context(
                viewport={"width": random.randint(1200, 1920), "height": random.randint(800, 1080)},
                user_agent=random.choice(user_agents),
                locale="ru-RU",
                timezone_id="Europe/Moscow",
                geolocation={"latitude": 55.7558, "longitude": 37.6173},  # Москва
                permissions=["geolocation"],
                java_script_enabled=True,
                ignore_https_errors=True,
                color_scheme="light",
                device_scale_factor=random.choice([1, 2]),
                has_touch=random.choice([True, False]),
                is_mobile=random.choice([True, False]),
                extra_http_headers={
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
                    "Accept-Encoding": "gzip, deflate, br",
                    "Cache-Control": "no-cache",
                    "Pragma": "no-cache",
                    "Sec-CH-UA": '"Google Chrome";v="120", "Chromium";v="120", "Not?A_Brand";v="99"',
                    "Sec-CH-UA-Mobile": "?0",
                    "Sec-CH-UA-Platform": '"Windows"',
                    "Sec-Fetch-Dest": "document",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "none",
                    "Sec-Fetch-User": "?1",
                    "Upgrade-Insecure-Requests": "1",
                    "DNT": "1",
                }
            )
            
            # Добавляем скрипты для обхода защиты
            await self.context.add_init_script("""
                // Убираем WebDriver
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
                
                // Указываем плагины
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5]
                });
                
                // Изменяем languages
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['ru-RU', 'ru', 'en-US', 'en']
                });
                
                // Изменяем platform
                const originalPlatform = navigator.platform;
                Object.defineProperty(navigator, 'platform', {
                    get: () => originalPlatform,
                    configurable: true
                });
                
                // Скрываем автоматизацию
                window.chrome = {
                    runtime: {},
                    loadTimes: function() {},
                    csi: function() {},
                    app: {}
                };
                
                // Убираем следы автоматизации
                if (window.outerHeight === 0 && window.outerWidth === 0) {
                    window.outerHeight = 800;
                    window.outerWidth = 1200;
                }
                
                // Переопределяем permissions
                const originalQuery = window.navigator.permissions.query;
                window.navigator.permissions.query = (parameters) => (
                    parameters.name === 'notifications' ?
                        Promise.resolve({ state: Notification.permission }) :
                        originalQuery(parameters)
                );
            """)
            
            # Добавляем cookies
            await self.context.add_cookies([
                {
                    "name": "abt",
                    "value": "1",
                    "domain": ".ozon.ru",
                    "path": "/"
                },
                {
                    "name": "ozonruid",
                    "value": str(random.randint(1000000000000, 9999999999999)),
                    "domain": ".ozon.ru",
                    "path": "/"
                },
                {
                    "name": "sessionid",
                    "value": str(random.randint(1000000000000, 9999999999999)),
                    "domain": ".ozon.ru",
                    "path": "/"
                }
            ])
            
            self.page = await self.context.new_page()
            
            # Настройка таймаутов
            self.page.set_default_timeout(30000)
            self.page.set_default_navigation_timeout(60000)
            
            # Подписываемся на события
            self.page.on("request", lambda request: self.logger.debug(f"Запрос: {request.method} {request.url}"))
            self.page.on("response", lambda response: self.logger.debug(f"Ответ: {response.status} {response.url}"))
            
            # Сначала заходим на главную страницу Ozon
            await self.page.goto("https://ozon.ru", wait_until="networkidle", timeout=30000)
            await self.human_delay(3, 5)
            
            # Прокликиваем некоторые элементы для имитации поведения человека
            try:
                # Прокручиваем немного
                await self.page.evaluate("window.scrollBy(0, 300)")
                await self.human_delay(1, 2)
                
                # Ищем и кликаем на случайный элемент
                click_selectors = [
                    "button[data-widget='searchBarDesktop']",
                    "a[href*='/category/']",
                    ".main-nav a",
                    "div[data-widget='header'] a"
                ]
                
                for selector in click_selectors:
                    elements = await self.page.query_selector_all(selector)
                    if elements:
                        await random.choice(elements).click()
                        await self.human_delay(2, 4)
                        break
            except:
                pass
            
            self.logger.info("Браузер успешно настроен")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка настройки браузера: {e}")
            await self.close_browser()
            return False
    
    async def close_browser(self):
        """Закрытие браузера"""
        try:
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            self.browser = None
            self.playwright = None
            self.page = None
            self.context = None
        except Exception as e:
            self.logger.warning(f"Ошибка при закрытии браузера: {e}")
    
    async def search_products(self, query, pages=1, max_products=5):
        """Поиск товаров по запросу"""
        try:
            if not await self.setup_browser():
                return None, "Не удалось настроить браузер"
            
            links = await self.fetch_product_links(query, pages)
            
            if not links:
                return None, "Товары не найдены"
            
            results = []
            max_products = min(max_products, len(links))
            
            for i, url in enumerate(links[:max_products], 1):
                self.logger.info(f"[{i}/{max_products}] Парсим товар")
                product = await self.parse_product(url)
                results.append(product)
                
                if i < max_products:
                    await self.human_delay(2, 4)
            
            df = pd.DataFrame(results)
            
            # Статистика
            total = len(df)
            with_prices = df['Цена'].notna().sum()
            
            stats_message = (
                f"📊 Найдено товаров: {total}\n"
                f"💰 С ценами: {with_prices}\n"
                f"🔍 Запрос: '{query}'"
            )
            
            return df, stats_message
            
        except Exception as e:
            self.logger.error(f"Ошибка поиска: {e}")
            return None, f"Ошибка при поиске: {str(e)}"
        finally:
            await self.close_browser()
    
    async def fetch_product_links(self, query, pages=1):
        """Получение ссылок на товары по запросу"""
        try:
            encoded_query = quote(query)
            search_url = f"https://www.ozon.ru/search/?text={encoded_query}&from_global=true"
            
            self.logger.info(f"Поиск: {query}")
            
            # Заходим на страницу поиска
            await self.page.goto(search_url, wait_until="networkidle", timeout=30000)
            await self.human_delay(3, 5)
            
            # Проверяем, не заблокировал ли нас Ozon
            content = await self.page.content()
            if "доступ ограничен" in content.lower() or "captcha" in content.lower():
                self.logger.warning("Обнаружена блокировка Ozon")
                return []
            
            # Проверка перенаправления
            current_url = self.page.url
            if "category" in current_url and "text" not in current_url:
                self.logger.warning("Перенаправление на категорию")
                search_url = f"https://www.ozon.ru/search/?text={encoded_query}"
                await self.page.goto(search_url, wait_until="networkidle", timeout=30000)
                await self.human_delay(2, 4)
            
            # Имитация поведения человека
            await self._simulate_human_behavior()
            
            links = set()
            
            for p in range(1, pages + 1):
                self.logger.info(f"Страница {p}/{pages}")
                
                try:
                    # Прокручиваем для загрузки товаров
                    await self._scroll_page_randomly()
                    
                    # Ждем товары с большим таймаутом
                    try:
                        await self.page.wait_for_selector("[data-widget='searchResults']", timeout=15000)
                    except:
                        # Пробуем другие селекторы
                        search_selectors = [
                            ".widget-search-result-container",
                            ".search-container",
                            ".tile-root",
                            "div[data-widget*='search']",
                            ".a0c6",
                            ".a0y6"
                        ]
                        
                        found = False
                        for selector in search_selectors:
                            try:
                                await self.page.wait_for_selector(selector, timeout=5000)
                                found = True
                                break
                            except:
                                continue
                        
                        if not found:
                            self.logger.warning("Не удалось найти результаты поиска")
                            continue
                    
                    # Собираем ссылки с товарами
                    product_selectors = [
                        "a[href*='/product/']",
                        ".tile-root a[href*='/product/']",
                        "[data-widget*='searchResults'] a[href*='/product/']",
                        "div[data-widget='searchResultsV2'] a[href*='/product/']",
                        ".a0y6 a[href*='/product/']",
                        ".a0c6 a[href*='/product/']"
                    ]
                    
                    all_links = []
                    for selector in product_selectors:
                        elements = await self.page.query_selector_all(selector)
                        for element in elements:
                            try:
                                href = await element.get_attribute("href")
                                if href and "/product/" in href:
                                    full_url = "https://www.ozon.ru" + href.split("?")[0] if href.startswith("/") else href
                                    if "product" in full_url.lower() and len(full_url) > 30:
                                        all_links.append(full_url)
                            except:
                                continue
                    
                    # Удаляем дубликаты
                    seen = set()
                    for link in all_links:
                        if link not in seen:
                            seen.add(link)
                            links.add(link)
                    
                    self.logger.info(f"Найдено ссылок на странице {p}: {len(seen)}")
                    
                    # Переход на следующую страницу
                    if p < pages and len(seen) > 0:
                        next_selectors = [
                            "a[aria-label*='Следующая']",
                            "a[aria-label*='Далее']",
                            "a[data-widget*='paginator-next']",
                            "[data-widget='paginator'] a:last-child",
                            ".paginator .next",
                            "a:has-text('Далее')",
                            "a:has-text('Следующая')",
                            "button:has-text('Далее')",
                            "button:has-text('Следующая')",
                        ]
                        
                        next_btn = None
                        for selector in next_selectors:
                            try:
                                next_btn = await self.page.query_selector(selector)
                                if next_btn:
                                    break
                            except:
                                continue
                        
                        if next_btn:
                            await next_btn.scroll_into_view_if_needed()
                            await self.human_delay(1, 2)
                            
                            # Кликаем через JS для обхода защиты
                            await self.page.evaluate("""(element) => {
                                element.click();
                            }""", next_btn)
                            
                            await self.human_delay(4, 6)
                        else:
                            self.logger.warning("Кнопка 'Далее' не найдена")
                            break
                    
                except Exception as e:
                    self.logger.warning(f"Ошибка на странице {p}: {e}")
                    continue
            
            filtered_links = list(links)
            self.logger.info(f"Всего уникальных товаров: {len(filtered_links)}")
            return filtered_links
            
        except Exception as e:
            self.logger.error(f"Ошибка поиска товаров: {e}")
            return []
    
    async def parse_product(self, url):
        """Парсинг конкретного товара"""
        try:
            if not self.page or self.page.is_closed():
                if not await self.setup_browser():
                    return {
                        "Название": "Ошибка парсинга",
                        "Цена": None,
                        "Ссылка": url
                    }
            
            self.logger.info(f"Парсим товар: {url}")
            
            # Заходим на страницу товара
            await self.page.goto(url, wait_until="networkidle", timeout=40000)
            await self.human_delay(4, 6)
            
            # Проверяем на блокировку
            content = await self.page.content()
            page_title = await self.page.title()
            
            if "доступ ограничен" in content.lower() or "captcha" in content.lower():
                self.logger.warning(f"Товар заблокирован: {url}")
                
                # Извлекаем название из URL как fallback
                name = self._extract_name_from_url(url)
                return {
                    "Название": name,
                    "Цена": None,
                    "Ссылка": url
                }
            
            # Имитация поведения человека
            await self._simulate_human_behavior()
            
            # Извлекаем название
            title = "Неизвестно"
            title_selectors = [
                "h1",
                "[data-widget='webProductHeading']",
                ".product-page__title",
                ".title",
                ".a0s6",
                ".a0s8",
                "div[data-widget='webProductHeading'] h1",
                "div[class*='title'] h1",
                "div[class*='heading']",
            ]
            
            for selector in title_selectors:
                try:
                    title_elem = await self.page.query_selector(selector)
                    if title_elem:
                        title_text = await title_elem.text_content()
                        if title_text and len(title_text.strip()) > 3:
                            title = title_text.strip()
                            break
                except:
                    continue
            
            # Извлекаем цену
            price = await self._parse_price_from_page()
            formatted_price = f"{price} ₽" if price is not None else None
            
            # Логируем результат
            self.logger.info(f"Результат: {title[:50]}... | Цена: {formatted_price}")
            
            return {
                "Название": title[:200],
                "Цена": formatted_price,
                "Ссылка": url
            }
            
        except Exception as e:
            self.logger.warning(f"Ошибка парсинга {url}: {e}")
            
            # Fallback: извлекаем название из URL
            name = self._extract_name_from_url(url)
            return {
                "Название": name,
                "Цена": None,
                "Ссылка": url
            }
    
    async def _parse_price_from_page(self):
        """Извлечение цены со страницы"""
        try:
            content = await self.page.content()
            
            # 1. Пробуем JSON данные
            json_patterns = [
                r'window\.__INITIAL_STATE__\s*=\s*({.*?});',
                r'"price":\s*(\d+)',
                r'"finalPrice":\s*(\d+)',
                r'"currentPrice":\s*(\d+)',
                r'"priceBlock":\s*({.*?})',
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
                                        if key in ['price', 'currentPrice', 'finalPrice', 'amount', 'productPrice'] and value:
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
            
            # 2. Ищем через CSS селекторы
            price_selectors = [
                "[data-widget='webPrice']",
                "[data-widget='price']",
                ".price",
                "[class*='price']",
                ".c3118",
                ".yo3",
                ".a0s0",
                ".a0s1",
                "span[data-widget='price']",
                "div[data-widget='price']",
                ".product-page__price",
                ".price-block__price",
            ]
            
            for selector in price_selectors:
                try:
                    price_elements = await self.page.query_selector_all(selector)
                    for elem in price_elements:
                        try:
                            price_text = await elem.text_content()
                            if price_text:
                                # Ищем число с возможными разделителями
                                price_match = re.search(r'(\d[\d\s]*)\s*[₽ррубRUB]', 
                                                       price_text.replace(',', '').replace('\xa0', ''))
                                if price_match:
                                    price_str = price_match.group(1).replace(' ', '').replace('\u2009', '')
                                    if price_str.isdigit():
                                        return int(price_str)
                        except:
                            continue
                except:
                    continue
            
            # 3. Ищем в тексте страницы
            text_patterns = [
                r'(\d[\d\s]*)\s*[₽ррубRUB]',
                r'price[":\s]+(\d+)',
                r'цена[":\s]+(\d+)',
            ]
            
            for pattern in text_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                for match in matches:
                    try:
                        clean_match = re.sub(r'[^\d]', '', str(match).strip())
                        if clean_match and clean_match.isdigit() and len(clean_match) > 2:
                            price_val = int(clean_match)
                            if 10 < price_val < 10000000:  # Реалистичный диапазон цен
                                return price_val
                    except:
                        continue
            
            return None
            
        except Exception as e:
            self.logger.warning(f"Ошибка извлечения цены: {e}")
            return None
    
    async def _simulate_human_behavior(self):
        """Имитация поведения человека"""
        try:
            # Случайная прокрутка
            scroll_amounts = [200, 400, 600, 800]
            for _ in range(random.randint(2, 5)):
                await self.page.evaluate(f"window.scrollBy(0, {random.choice(scroll_amounts)})")
                await self.human_delay(0.5, 1.5)
            
            # Случайное движение мыши
            await self.page.mouse.move(
                random.randint(100, 500),
                random.randint(100, 500)
            )
            
            # Случайный клик на пустом месте
            if random.random() > 0.7:
                await self.page.mouse.click(
                    random.randint(100, 500),
                    random.randint(100, 500)
                )
                await self.human_delay(0.5, 1)
            
        except:
            pass
    
    async def _scroll_page_randomly(self):
        """Случайная прокрутка страницы"""
        try:
            # Получаем высоту страницы
            page_height = await self.page.evaluate("document.body.scrollHeight")
            
            # Прокручиваем несколько раз
            for _ in range(random.randint(3, 7)):
                scroll_to = random.randint(100, min(2000, page_height))
                await self.page.evaluate(f"window.scrollTo(0, {scroll_to})")
                await self.human_delay(0.3, 1.0)
            
            # Возвращаемся немного назад
            await self.page.evaluate("window.scrollBy(0, -200)")
            await self.human_delay(0.5, 1.5)
            
        except:
            pass
    
    def _extract_name_from_url(self, url):
        """Извлечение названия из URL"""
        try:
            parsed = urlparse(url)
            path = parsed.path
            
            if '/product/' in path:
                # Извлекаем часть после /product/
                product_part = path.split('/product/')[1].split('/')[0]
                if product_part:
                    # Разделяем по дефисам
                    parts = product_part.split('-')
                    
                    # Фильтруем
                    filtered = []
                    for part in parts:
                        # Пропускаем длинные цифровые ID
                        if not (part.isdigit() and len(part) > 6):
                            # Пропускаем слишком короткие слова (кроме цифр)
                            if len(part) > 2 or part.isdigit():
                                filtered.append(part.capitalize())
                    
                    if filtered:
                        # Берем первые 4-5 слов
                        name = ' '.join(filtered[:5])
                        return name
            
            # Fallback: берем последнюю часть пути
            last_part = path.split('/')[-1]
            if last_part and last_part != 'product':
                cleaned = re.sub(r'[^a-zA-Zа-яА-Я0-9]+', ' ', last_part)
                if cleaned.strip():
                    return cleaned.strip().capitalize()
            
            return "Товар OZON"
            
        except:
            return "Товар OZON"
    
    async def close(self):
        """Закрытие парсера"""
        await self.close_browser()