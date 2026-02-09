"""Загрузчик отчетов в хранилище."""

import logging
from datetime import datetime
from pathlib import Path

# Используем абсолютный импорт, так как PYTHONPATH должен быть настроен на корень проекта
from src.storage.s3_client import S3Client

logger = logging.getLogger(__name__)


class ReportUploader:
    """Класс для загрузки отчетов в S3."""

    def __init__(self, s3_client: S3Client, bucket_name: str) -> None:
        """Инициализация загрузчика."""
        self.s3_client = s3_client
        self.bucket = bucket_name
        self._setup_logging()

    def _setup_logging(self) -> None:
        """Настройка логирования."""
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)

        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        file_handler = logging.FileHandler(log_dir / "uploader.log", encoding="utf-8")
        file_handler.setFormatter(formatter)

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)

        # Проверяем, не добавлены ли уже хендлеры (чтобы не дублировать при пересоздании)
        if not logger.handlers:
            logger.setLevel(logging.INFO)
            logger.addHandler(file_handler)
            logger.addHandler(console_handler)

    async def run(self, file_path: str | Path) -> bool:
        """Загрузка файла."""
        path = Path(file_path)
        if not path.exists():
            logger.error(f"Файл не найден: {path}")
            return False

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        remote_path = f"reports/analytics_report_{timestamp}.txt"

        try:
            logger.info(f"Загрузка {path} в {self.bucket}/{remote_path}...")
            await self.s3_client.upload(str(path), remote_path)
            logger.info("Загрузка успешна")
            return True
        except Exception as e:
            logger.exception(f"Ошибка загрузки: {e}")
            return False
