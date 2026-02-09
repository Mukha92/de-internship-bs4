"""Pipeline проекта."""

import asyncio
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from src.analytics.book_analytics import BookAnalytics
from src.config import ParserConfig
from src.parsers.book_parser import BookParser
from src.storage.report_uploader import ReportUploader
from src.storage.s3_client import S3Client

# Загружаем переменные окружения
load_dotenv()

logger = logging.getLogger("pipeline")


class Pipeline:
    """Класс для управления процессом парсинга, аналитики и загрузки."""

    def __init__(self) -> None:
        """Инициализация pipeline."""
        self._setup_logging()
        self.config = ParserConfig()
        self.parser = BookParser(self.config)
        self.analytics = BookAnalytics()

    def _setup_logging(self) -> None:
        """Настройка логирования."""
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)

        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        file_handler = logging.FileHandler(log_dir / "pipeline.log", encoding="utf-8")
        file_handler.setFormatter(formatter)

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)

        logger.setLevel(logging.INFO)
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

    async def _upload_report(self) -> bool:
        """Загрузка отчета в S3."""
        logger.info("=" * 80)
        logger.info("ШАГ 3: Загрузка отчета в S3")

        access_key = os.getenv("S3_ACCESS_KEY")
        secret_key = os.getenv("S3_SECRET_KEY")
        endpoint = os.getenv("S3_ENDPOINT")
        bucket = "de-internship-books"

        if not all([access_key, secret_key, endpoint]):
            logger.error("Не настроены переменные окружения S3")
            return False

        s3_client = S3Client(
            key_id=access_key,
            secret=secret_key,
            endpoint=endpoint,
            container=bucket,
        )

        uploader = ReportUploader(s3_client, bucket)
        return await uploader.run("reports/analytics/analytics_report.txt")

    async def run(self) -> None:
        """Запуск полного цикла pipeline."""
        start_time = time.time()
        logger.info("=" * 80)
        logger.info(f"ЗАПУСК PIPELINE {datetime.now()}")

        # Шаг 1: Парсинг
        logger.info("=" * 80)
        logger.info("ШАГ 1: Парсинг")
        try:
            await self.parser.run()
        except Exception as e:
            logger.error(f"Ошибка парсинга: {e}")
            return

        # Шаг 2: Аналитика
        logger.info("=" * 80)
        logger.info("ШАГ 2: Аналитика")
        try:
            self.analytics.run()
        except Exception as e:
            logger.error(f"Ошибка аналитики: {e}")
            return

        # Шаг 3: Загрузка
        if not await self._upload_report():
            logger.error("Ошибка загрузки отчета")
            return

        duration = time.time() - start_time
        logger.info("=" * 80)
        logger.info(f"PIPELINE ЗАВЕРШЕН за {duration:.2f} сек")


def main() -> None:
    try:
        pipeline = Pipeline()
        asyncio.run(pipeline.run())
    except KeyboardInterrupt:
        print("Прервано пользователем")
    except Exception as e:
        print(f"Критическая ошибка: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
