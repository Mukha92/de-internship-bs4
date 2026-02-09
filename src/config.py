"""Конфигурация парсера."""

from dataclasses import dataclass, field


@dataclass
class ParserConfig:
    """Конфигурация парсера."""

    BASE_URL: str = "https://books.toscrape.com"

    # Заголовки запроса
    HEADERS: dict = field(
        default_factory=lambda: {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ru;q=0.8",
        }
    )

    # Задержка между запросами (в секундах)
    REQUEST_DELAY: float = 1.0

    # Количество повторных попыток
    MAX_RETRIES: int = 3

    # Тайм-аут запроса (в секундах)
    TIMEOUT: int = 20

    # Статус-коды для повторной попытки
    RETRY_STATUSES: list[int] = field(default_factory=lambda: [500, 502, 503, 504])
