"""
Асинхронный клиент для работы с объектным хранилищем S3

Реализует абстрактный интерфейс StorageClient.
Поддерживает Selectel S3 и другие S3-совместимые хранилища.
"""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

# Асинхронная версия boto3
from aiobotocore.session import get_session

# Ошибки при обращении к API
from botocore.exceptions import ClientError

# Настройка логгера модуля
logger = logging.getLogger(__name__)


class S3Client:
    """
    Асинхронный клиент для работы с объектным хранилищем S3

    Attributes:
        _auth (dict): Параметры аутентификации
        _bucket (str): Название бакета (контейнера)
        _session: Сессия aiobotocore
    """

    def __init__(self, *, key_id: str, secret: str, endpoint: str, container: str):
        """
        Инициализация клиента объектного хранилища

        Args:
            key_id (str): Access Key ID
            secret (str): Secret Access Key
            endpoint (str): URL эндпоинта S3
            container (str): Название бакета (контейнера)
        """
        self._auth = {
            "aws_access_key_id": key_id,
            "aws_secret_access_key": secret,
            "endpoint_url": endpoint,
            "verify": False,
        }
        self._bucket = container
        self._session = get_session()

    @asynccontextmanager
    async def _connect(self) -> AsyncGenerator[Any, None]:
        """
        Асинхронный контекстный менеджер для подключения к S3

        Автоматически закрывает соединение после выхода из контекста
        """
        async with self._session.create_client("s3", **self._auth) as connection:
            yield connection

    # =========================================================================
    # Реализация интерфейса StorageClient
    # =========================================================================

    async def upload(self, local_path: str, remote_path: str) -> str:
        """
        Загрузка файла в хранилище (интерфейс StorageClient)

        Args:
            local_path: Путь к локальному файлу
            remote_path: Путь в хранилище (ключ)

        Returns:
            str: Путь к загруженному файлу в хранилище
        """
        file_ref = Path(local_path)

        try:
            async with self._connect() as remote:
                with file_ref.open("rb") as binary_data:
                    await remote.put_object(
                        Bucket=self._bucket, Key=remote_path, Body=binary_data.read()
                    )
            logger.info(
                f"Файл '{local_path}' загружен как '{remote_path}' в бакет '{self._bucket}'"
            )
            return remote_path

        except FileNotFoundError:
            logger.error(f"Локальный файл '{local_path}' не найден")
            raise
        except ClientError as e:
            logger.error(f"Ошибка S3 при загрузке файла: {e.response['Error']['Message']}")
            raise

    async def download(self, remote_path: str, local_path: str) -> str:
        """
        Скачивание файла из хранилища (интерфейс StorageClient)

        Args:
            remote_path: Путь в хранилище (ключ)
            local_path: Путь для сохранения локально

        Returns:
            str: Путь к скачанному файлу
        """
        try:
            async with self._connect() as remote:
                response = await remote.get_object(Bucket=self._bucket, Key=remote_path)

                body = await response["Body"].read()

                with open(local_path, "wb") as out:
                    out.write(body)

                response["Body"].close()

            logger.info(f"Файл '{remote_path}' скачан в '{local_path}'")
            return local_path

        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "NoSuchKey":
                logger.error(f"Файл '{remote_path}' не найден в бакете '{self._bucket}'")
            elif error_code == "NoSuchBucket":
                logger.error(f"Бакет '{self._bucket}' не найден")
            elif error_code == "AccessDenied":
                logger.error(f"Доступ к бакету '{self._bucket}' запрещен")
            else:
                logger.error(f"Ошибка S3 при скачивании: {e.response['Error']['Message']}")
            raise

    async def delete(self, remote_path: str) -> bool:
        """
        Удаление файла из хранилища (интерфейс StorageClient)

        Args:
            remote_path: Путь к файлу в хранилище (ключ)

        Returns:
            bool: True если успешно удалено
        """
        try:
            async with self._connect() as remote:
                await remote.delete_object(Bucket=self._bucket, Key=remote_path)
            logger.info(f"Файл '{remote_path}' удален из бакета '{self._bucket}'")
            return True

        except ClientError as e:
            logger.error(f"Ошибка S3 при удалении: {e.response['Error']['Message']}")
            raise

    async def exists(self, remote_path: str) -> bool:
        """
        Проверка существования файла (интерфейс StorageClient)

        Args:
            remote_path: Путь к файлу в хранилище (ключ)

        Returns:
            bool: True если файл существует
        """
        try:
            async with self._connect() as remote:
                await remote.head_object(Bucket=self._bucket, Key=remote_path)
                return True
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "404" or error_code == "NoSuchKey":
                return False
            else:
                logger.error(f"Ошибка при проверке файла: {e.response['Error']['Message']}")
                raise

    async def list_files(self, prefix: str = "") -> list[str]:
        """
        Получение списка файлов (интерфейс StorageClient)

        Args:
            prefix: Префикс для фильтрации (например, 'folder/')

        Returns:
            list[str]: Список путей к файлам
        """
        try:
            async with self._connect() as remote:
                response = await remote.list_objects_v2(Bucket=self._bucket, Prefix=prefix)

                if "Contents" in response:
                    files = [obj["Key"] for obj in response["Contents"]]
                    if prefix:
                        logger.info(
                            f"В бакете '{self._bucket}' с префиксом '{prefix}' найдено {len(files)} файлов"
                        )
                    else:
                        logger.info(f"В бакете '{self._bucket}' найдено {len(files)} файлов")
                    return files
                else:
                    if prefix:
                        logger.info(
                            f"В бакете '{self._bucket}' файлов с префиксом '{prefix}' не найдено"
                        )
                    else:
                        logger.info(f"Бакет '{self._bucket}' пуст")
                    return []

        except ClientError as e:
            logger.error(f"Ошибка S3 при получении списка: {e.response['Error']['Message']}")
            raise

    # =========================================================================
    # Альтернативные методы (для обратной совместимости)
    # =========================================================================

    async def send_file(self, local_source: str) -> None:
        """Загрузка файла (обратная совместимость)"""
        file_ref = Path(local_source)
        await self.upload(local_source, file_ref.name)

    async def fetch_file(self, remote_name: str, local_target: str) -> None:
        """Скачивание файла (обратная совместимость)"""
        await self.download(remote_name, local_target)

    async def remove_file(self, remote_name: str) -> None:
        """Удаление файла (обратная совместимость)"""
        await self.delete(remote_name)

    async def file_exists(self, remote_name: str) -> bool:
        """Проверка существования (обратная совместимость)"""
        return await self.exists(remote_name)


__all__ = ["S3Client"]
