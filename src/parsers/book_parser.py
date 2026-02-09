"""Асинхронный парсер книг."""

import asyncio
import csv
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import aiofiles
import aiohttp
from bs4 import BeautifulSoup

from src.config import ParserConfig

logger = logging.getLogger(__name__)


class BookParser:
    """Класс для асинхронного парсинга книг."""

    BASE_URL = "https://books.toscrape.com"

    def __init__(self, config: ParserConfig) -> None:
        """Инициализация парсера."""
        self.config = config
        self.categories: list[tuple[str, str]] = []
        self.semaphore = asyncio.Semaphore(10)
        self.output_csv = Path("data/csv/all_books_async.csv")
        self.output_txt = Path("data/txt/all_books_async.txt")
        self._setup_logging()

    def _setup_logging(self) -> None:
        """Настройка логирования."""
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)

        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        file_handler = logging.FileHandler(log_dir / "book_parser.log", encoding="utf-8")
        file_handler.setFormatter(formatter)

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)

        logger.setLevel(logging.INFO)
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

    def _safe_print(self, text: str) -> None:
        """Безопасный вывод в консоль."""
        try:
            text = text.replace("£", "GBP ")
            print(text)
        except UnicodeEncodeError:
            print(text.encode("cp1251", errors="replace").decode("cp1251"))

    async def _get_categories(self, session: aiohttp.ClientSession) -> list[tuple[str, str]]:
        """Получение списка всех категорий с главной страницы."""
        categories = []
        try:
            logger.info("Получение списка категорий...")
            async with session.get(
                self.config.BASE_URL, timeout=aiohttp.ClientTimeout(total=self.config.TIMEOUT)
            ) as response:
                response.raise_for_status()
                html = await response.text()
                soup = BeautifulSoup(html, "lxml")

                # Ищем блок с категориями
                side_categories = soup.find("div", class_="side_categories")
                if not side_categories:
                    logger.error("Не найден блок категорий")
                    return []

                # Пропускаем первый элемент 'Books', так как это корневая категория
                links = side_categories.find("ul").find("li").find("ul").find_all("a")

                for link in links:
                    href = link["href"]
                    # href пример: "catalogue/category/books/travel_2/index.html"
                    # Извлекаем "travel_2"
                    category_part = href.split("/")[-2]
                    # Разделяем на имя и id: "travel" и "2"
                    cat_name, cat_id = category_part.rsplit("_", 1)
                    categories.append((cat_name, cat_id))

                logger.info(f"Найдено категорий: {len(categories)}")
                return categories

        except Exception as e:
            logger.error(f"Ошибка получения категорий: {e}")
            return []

    def _get_rating(self, rating_class: list[str]) -> int:
        """Преобразование класса рейтинга в число."""
        ratings = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
        for key, value in ratings.items():
            if key in rating_class:
                return value
        return 0

    async def _parse_book(
        self,
        session: aiohttp.ClientSession,
        book_url: str,
    ) -> dict[str, Any] | None:
        """Парсинг страницы книги."""
        async with self.semaphore:
            for attempt in range(self.config.MAX_RETRIES):
                try:
                    async with session.get(
                        book_url, timeout=aiohttp.ClientTimeout(total=self.config.TIMEOUT)
                    ) as response:
                        if response.status != 200:
                            if response.status in self.config.RETRY_STATUSES:
                                logger.warning(
                                    f"Статус {response.status} для {book_url} (попытка {attempt + 1})"
                                )
                                raise aiohttp.ClientResponseError(
                                    response.request_info,
                                    response.history,
                                    status=response.status,
                                    message="Retry",
                                    headers=response.headers,
                                )
                            response.raise_for_status()

                        html = await response.text()
                        soup = BeautifulSoup(html, "lxml")

                        title = soup.find("h1").text.strip()
                        price = soup.find("p", class_="price_color").text.strip()
                        availability = soup.find("p", class_="instock availability").text.strip()

                        rating_tag = soup.find("p", class_="star-rating")
                        rating = self._get_rating(rating_tag["class"]) if rating_tag else 0

                        return {
                            "title": title,
                            "price": price,
                            "availability": availability,
                            "rating": rating,
                            "url": book_url,
                        }
                except Exception as e:
                    logger.warning(
                        f"Ошибка парсинга {book_url} (попытка {attempt + 1}/{self.config.MAX_RETRIES}): {e}"
                    )
                    if attempt < self.config.MAX_RETRIES - 1:
                        await asyncio.sleep(self.config.REQUEST_DELAY)

            return None

    async def _parse_category(
        self,
        session: aiohttp.ClientSession,
        category_name: str,
        category_id: str,
    ) -> list[dict[str, Any]]:
        """Парсинг категории."""
        category_url = f"{self.config.BASE_URL}/catalogue/category/books/{category_name.lower()}_{category_id}/index.html"
        books_data = []
        page = 1

        self._safe_print(f"\nНачинаем парсинг категории {category_name.upper()}...")

        while True:
            url = (
                category_url
                if page == 1
                else f"{self.config.BASE_URL}/catalogue/category/books/{category_name.lower()}_{category_id}/page-{page}.html"
            )

            try:
                # Пауза между запросами страниц
                await asyncio.sleep(self.config.REQUEST_DELAY)

                async with session.get(
                    url, timeout=aiohttp.ClientTimeout(total=self.config.TIMEOUT)
                ) as response:
                    if response.status == 404:
                        break

                    html = await response.text()
                    soup = BeautifulSoup(html, "lxml")
                    books = soup.find_all("article", class_="product_pod")

                    if not books:
                        break

                    tasks = []
                    for book in books:
                        link = book.find("h3").find("a")["href"]
                        book_url = (
                            f"{self.config.BASE_URL}/catalogue/{link.replace('../../../', '')}"
                        )
                        tasks.append(self._parse_book(session, book_url))

                    results = await asyncio.gather(*tasks)

                    for res in results:
                        if res:
                            res["category"] = category_name
                            books_data.append(res)
                            self._safe_print(f"  + {res['title'][:50]}... - {res['price']}")

                    page += 1

            except Exception as e:
                logger.error(f"Ошибка страницы {page}: {e}")
                break

        return books_data

    async def _save_data(self, books_data: list[dict[str, Any]]) -> None:
        """Сохранение данных."""
        if not books_data:
            return

        # Save CSV
        self.output_csv.parent.mkdir(parents=True, exist_ok=True)
        with open(self.output_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f, fieldnames=["category", "title", "price", "availability", "rating", "url"]
            )
            writer.writeheader()
            writer.writerows(books_data)

        # Save TXT
        self.output_txt.parent.mkdir(parents=True, exist_ok=True)

        # Группировка по категориям
        categories = sorted(list({book["category"] for book in books_data}))

        async with aiofiles.open(self.output_txt, "w", encoding="utf-8") as f:
            # Заголовок
            await f.write("=" * 80 + "\n")
            cat_list_str = ", ".join([c.upper() for c in categories])
            await f.write(f"КНИГИ ИЗ КАТЕГОРИЙ {cat_list_str} (АСИНХРОННЫЙ ПАРСИНГ)\n")
            await f.write("=" * 80 + "\n\n\n")

            for category in categories:
                cat_books = [b for b in books_data if b["category"] == category]

                await f.write("=" * 80 + "\n")
                await f.write(f"КАТЕГОРИЯ: {category.upper()}\n")
                await f.write(f"Всего книг: {len(cat_books)}\n")
                await f.write("=" * 80 + "\n\n")

                for i, book in enumerate(cat_books, 1):
                    stars = "★" * book["rating"] + "☆" * (5 - book["rating"])

                    await f.write(f"{i}. {book['title']}\n")
                    await f.write(f"   Цена: {book['price']}\n")
                    await f.write(f"   Доступность: {book['availability']}\n")
                    await f.write(f"   Рейтинг: {stars} ({book['rating']}/5)\n")
                    await f.write(f"   URL: {book['url']}\n")
                    await f.write("-" * 80 + "\n\n")

                await f.write("\n")

        logger.info(f"Данные сохранены: {self.output_csv}, {self.output_txt}")

    async def run(self) -> None:
        """Запуск парсера."""
        start_time = time.time()
        all_books = []

        async with aiohttp.ClientSession(headers=self.config.HEADERS) as session:
            # Получаем список категорий
            self.categories = await self._get_categories(session)
            if not self.categories:
                logger.error("Нет категорий для парсинга. Завершение.")
                return

            for cat_name, cat_id in self.categories:
                books = await self._parse_category(session, cat_name, cat_id)
                all_books.extend(books)

        await self._save_data(all_books)

        duration = time.time() - start_time
        logger.info(f"Парсинг завершен за {duration:.2f} сек. Всего книг: {len(all_books)}")
        self._safe_print(f"\nПарсинг завершен! Всего книг: {len(all_books)}")


if __name__ == "__main__":
    config = ParserConfig()
    parser = BookParser(config)
    asyncio.run(parser.run())
