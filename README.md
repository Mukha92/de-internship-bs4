# 📚 Book ETL Pipeline

Система автоматизированного сбора, анализа и сохранения информации о книгах с сайта [books.toscrape.com](https://books.toscrape.com).

## 📂 Структура проекта

```
de-internship-bs4/
├── src/
│   ├── analytics/
│   │   └── book_analytics.py    # Класс BookAnalytics: анализ и отчеты
│   ├── parsers/
│   │   └── book_parser.py       # Класс BookParser: сбор данных
│   ├── storage/
│   │   ├── report_uploader.py   # Класс ReportUploader: логика загрузки
│   │   └── s3_client.py         # Класс S3Client: обертка над S3 API
│   └── pipeline.py              # Класс Pipeline: оркестратор
├── data/                        # Сохраненные данные (CSV, TXT)
├── reports/                     # Сгенерированные отчеты
├── logs/                        # Логи работы
├── .env                         # Конфигурация (не в Git)
├── .gitignore
├── requirements.txt
└── README.md
```

## 🚀 Функционал

- **Асинхронный парсинг**: Быстрый сбор данных о книгах (заголовок, цена, рейтинг, наличие) по **всем доступным категориям** на сайте.
- **Аналитика данных**: Обработка собранных данных с использованием `pandas`.
- **Отчетность**: Генерация детальных текстовых отчетов и CSV-выгрузок.
- **Облачное хранение**: Автоматическая загрузка отчетов в S3-совместимое хранилище (например, Selectel S3).
- **Гибкая конфигурация**: Настройка заголовков, задержек, повторных попыток и тайм-аутов через файл конфигурации.
- **Модульная архитектура**: Разделение ответственности между компонентами (Parser, Analytics, Storage, Pipeline).
- **Подробное логирование**: Детализированное логирование всех этапов процесса для мониторинга и отладки.
- **Обработка ошибок**: Механизмы повторных попыток и обработки сетевых ошибок.

## 🛠️ Технологический стек

### Языки и фреймворки
- **Python 3.12+**
- **Асинхронное программирование:** `asyncio`, `aiohttp`, `aiofiles`
- **Парсинг HTML:** `beautifulsoup4`, `lxml`
- **Анализ данных:** `pandas`
- **Облачное хранение:** `aiobotocore` 
- **Конфигурация:** `python-dotenv`

### Зависимости
```
aiohttp>=3.9.0
aiofiles>=23.2.0
beautifulsoup4>=4.12.0
lxml>=4.9.0
pandas>=2.0.0
python-dotenv>=1.0.0
aiobotocore>=2.13.0
```

## 🏗️ Архитектура Pipeline

Процесс обработки данных организован в виде пайплайна, состоящего из трех последовательных этапов.

```mermaid
graph TD
    subgraph "Stage 1: Parsing"
        A[Start Pipeline] -->|Run BookParser| B(BookParser)
        B -->|Fetch HTML| C{books.toscrape.com}
        C -->|Raw Data| B
        B -->|Save CSV/TXT| D[(Local Data)]
        D -->|data/csv/all_books_async.csv| E
    end

    subgraph "Stage 2: Analytics"
        E[BookAnalytics] -->|Read CSV| D
        E -->|Analyze Data| E
        E -->|Generate Report| F[Analytics Report]
        F -->|reports/analytics/report.txt| G
    end

    subgraph "Stage 3: Storage"
        G[Pipeline] -->|Init Upload| H(ReportUploader)
        H -->|Use S3Client| I[S3 Storage]
        F -.->|Upload| I
    end

    I --> J[End Pipeline]

    style A fill:#f9f,stroke:#333,stroke-width:2px
    style J fill:#f9f,stroke:#333,stroke-width:2px
    style D fill:#eee,stroke:#333,stroke-width:2px
    style I fill:#cdf,stroke:#333,stroke-width:2px
```

## 🧩 Компоненты системы

### 1. Parser (Парсер)
- **Файл:** `src/parsers/book_parser.py`
- **Класс:** `BookParser`
- **Функция:** Асинхронный сбор данных о книгах с сайта books.toscrape.com
- **Особенности:**
  - Асинхронная обработка с использованием `aiohttp`
  - Поддержка парсинга всех категорий книг
  - Обработка пагинации внутри категорий
  - Механизмы повторных попыток и задержек между запросами
  - Сохранение данных в форматах CSV и TXT

### 2. Analytics (Аналитика)
- **Файл:** `src/analytics/book_analytics.py`
- **Класс:** `BookAnalytics`
- **Функция:** Анализ собранных данных и генерация отчетов
- **Особенности:**
  - Использование `pandas` для анализа данных
  - Расчет статистики по ценам, рейтингам и категориям
  - Вычисление корреляции между ценой и рейтингом
  - Генерация подробных текстовых отчетов

### 3. Storage (Хранение)
- **Файлы:** `src/storage/s3_client.py`, `src/storage/report_uploader.py`
- **Классы:** `S3Client`, `ReportUploader`
- **Функция:** Загрузка отчетов в облачное S3-совместимое хранилище (ссылка на пример отчета: https://9477dea4-7b9c-48a1-a76b-bc6e5d80aa89.selstorage.ru/analytics_report_20260209_151320.txt)
- **Особенности:**
  - Асинхронная работа с S3 через `aiobotocore`
  - Поддержка загрузки, скачивания, удаления файлов
  - Интеграция с Selectel S3

### 4. Pipeline (Пайплайн)
- **Файл:** `src/pipeline.py`
- **Класс:** `Pipeline`
- **Функция:** Оркестрация всего процесса (парсинг → аналитика → загрузка)
- **Особенности:**
  - Последовательное выполнение этапов
  - Обработка ошибок на каждом этапе
  - Детальное логирование процесса



## ⚙️ Установка и настройка

1. **Клонируйте репозиторий:**
   ```bash
   git clone <repository-url>
   cd de-internship-bs4
   ```

2. **Создайте и активируйте виртуальное окружение:**
   ```bash
   # Windows
   python -m venv venv
   venv\Scripts\activate

   # Linux/macOS
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Установите зависимости:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Настройте переменные окружения:**

   Создайте файл `.env` в корне проекта и добавьте учетные данные S3:

   | Переменная | Описание |
   |------------|----------|
   | `S3_ACCESS_KEY` | Ключ доступа к S3 |
   | `S3_SECRET_KEY` | Секретный ключ доступа к S3 |
   | `S3_ENDPOINT` | URL эндпоинта S3 |
   | `S3_BUCKET` | Название бакета (дефолтное значение: "de-internship-books") |

5. **Настройка парсера:**

   Поведение парсера можно изменить в файле `src/config.py`:

   | Параметр | Значение по умолчанию | Описание |
   |----------|----------------------|----------|
   | `BASE_URL` | `"https://books.toscrape.com"` | Адрес сайта для парсинга |
   | `HEADERS` | `{"User-Agent": ...}` | Заголовки для имитации реального браузера |
   | `REQUEST_DELAY` | `1.0` | Задержка между запросами (в секундах) |
   | `MAX_RETRIES` | `3` | Количество попыток при ошибках |
   | `TIMEOUT` | `20` | Время ожидания ответа (в секундах) |
   | `RETRY_STATUSES` | `[500, 502, 503, 504]` | HTTP статусы для повторных попыток |

## ▶️ Запуск

### Запуск всего пайплайна
Выполняет последовательно парсинг, аналитику и загрузку отчета в облако.
```bash
python -m src.pipeline
```

### Запуск отдельных модулей
Для отладки или частичного выполнения задач:

**Только парсинг:**
```bash
python src/parsers/book_parser.py
```

**Только аналитика:**
```bash
python src/analytics/book_analytics.py
```

## 📊 Формат данных

### CSV (`data/csv/all_books_async.csv`)
Содержит сырые данные о книгах:
- `category` - Категория книги
- `title` - Название
- `price` - Цена (строкой)
- `availability` - Доступность (строкой)
- `rating` - Рейтинг (0-5)
- `url` - Ссылка на страницу книги

### Отчет (`reports/analytics/analytics_report.txt`)
Содержит сводную статистику:
- Распределение по категориям
- Статистика по ценам
- Статистика по рейтингам
- Корреляция цены и рейтинга
- Детальная статистика по категориям
- Топ-5 самых дорогих книг
- Топ-5 самых дешевых книг
- Топ-5 книг с наивысшим рейтингом


