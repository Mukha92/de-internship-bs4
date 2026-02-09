"""Аналитика книг."""

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


class BookAnalytics:
    """Класс для аналитики данных о книгах."""

    def __init__(self) -> None:
        """Инициализация аналитики."""
        self.input_file = Path("data/csv/all_books_async.csv")
        self.output_file = Path("reports/analytics/analytics_report.txt")
        self._setup_logging()

    def _setup_logging(self) -> None:
        """Настройка логирования."""
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)

        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        file_handler = logging.FileHandler(log_dir / "book_analytics.log", encoding="utf-8")
        file_handler.setFormatter(formatter)

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)

        logger.setLevel(logging.INFO)
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

    def _clean_price(self, price_str: str) -> float:
        """Очистка цены."""
        return float(price_str.replace("£", "").strip())

    def _clean_availability(self, availability_str: str) -> int:
        """Извлечение количества книг."""
        try:
            return int(availability_str.split("(")[1].split()[0])
        except (IndexError, ValueError):
            return 0

    def _load_data(self) -> pd.DataFrame:
        """Загрузка данных."""
        if not self.input_file.exists():
            raise FileNotFoundError(f"Файл {self.input_file} не найден")

        logger.info(f"Загрузка данных из {self.input_file}")
        return pd.read_csv(self.input_file)

    def _get_correlation_interpretation(self, corr: float) -> str:
        """Интерпретация коэффициента корреляции."""
        abs_corr = abs(corr)
        if abs_corr < 0.2:
            strength = "очень слабая"
        elif abs_corr < 0.4:
            strength = "слабая"
        elif abs_corr < 0.6:
            strength = "средняя"
        elif abs_corr < 0.8:
            strength = "сильная"
        else:
            strength = "очень сильная"

        direction = "положительная" if corr > 0 else "отрицательная"
        return f"{direction} {strength} корреляция"

    def _analyze_data(self, df: pd.DataFrame) -> dict[str, Any]:
        """Анализ данных."""
        logger.info("Анализ данных...")
        df["price_numeric"] = df["price"].apply(self._clean_price)
        df["availability_count"] = df["availability"].apply(self._clean_availability)

        results = {
            "total_books": len(df),
            "categories": sorted(df["category"].unique().tolist()),
            "category_counts": df["category"].value_counts().to_dict(),
            "price_stats": {
                "min": df["price_numeric"].min(),
                "max": df["price_numeric"].max(),
                "mean": df["price_numeric"].mean(),
                "median": df["price_numeric"].median(),
                "std": df["price_numeric"].std(),
            },
            "rating_stats": {
                "min": df["rating"].min(),
                "max": df["rating"].max(),
                "mean": df["rating"].mean(),
                "median": df["rating"].median(),
                "distribution": df["rating"].value_counts().sort_index().to_dict(),
            },
            "price_range_distribution": pd.cut(
                df["price_numeric"],
                bins=[0, 20, 40, 60, float("inf")],
                labels=["£0-20", "£20-40", "£40-60", "£60+"],
            )
            .value_counts()
            .sort_index()
            .to_dict(),
            "price_rating_correlation": df["price_numeric"].corr(df["rating"]),
        }

        # Категории
        cat_stats = {}
        for cat in df["category"].unique():
            sub_df = df[df["category"] == cat]
            cat_stats[cat] = {
                "count": len(sub_df),
                "avg_price": sub_df["price_numeric"].mean(),
                "avg_rating": sub_df["rating"].mean(),
                "min_price": sub_df["price_numeric"].min(),
                "max_price": sub_df["price_numeric"].max(),
            }
        results["category_stats"] = cat_stats

        # Топ списки
        results["most_expensive"] = df.nlargest(5, "price_numeric").to_dict("records")
        results["cheapest"] = df.nsmallest(5, "price_numeric").to_dict("records")
        # Для рейтинга сортируем сначала по рейтингу (убыв), потом по цене (убыв) как вторичный ключ
        results["highest_rated"] = (
            df.sort_values(by=["rating", "price_numeric"], ascending=[False, False])
            .head(5)
            .to_dict("records")
        )

        return results

    def _generate_report(self, results: dict[str, Any]) -> None:
        """Генерация отчета."""
        self.output_file.parent.mkdir(parents=True, exist_ok=True)

        with open(self.output_file, "w", encoding="utf-8") as f:
            # Заголовок
            f.write("=" * 100 + "\n")
            f.write("АНАЛИТИЧЕСКИЙ ОТЧЕТ ПО КНИГАМ\n")
            f.write(f"Дата создания: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Источник данных: {self.input_file.name}\n")
            f.write("=" * 100 + "\n\n")

            # 1. Общая статистика
            f.write("1. ОБЩАЯ СТАТИСТИКА\n")
            f.write("-" * 100 + "\n")
            f.write(f"Всего книг: {results['total_books']}\n")
            f.write(f"Категории: {', '.join(results['categories'])}\n\n")
            f.write("Распределение по категориям:\n")
            for cat, count in results["category_counts"].items():
                percent = (count / results["total_books"]) * 100
                f.write(f"  - {cat.upper()}: {count} книг ({percent:.1f}%)\n")
            f.write("\n")

            # 2. Статистика по ценам
            f.write("2. СТАТИСТИКА ПО ЦЕНАМ\n")
            f.write("-" * 100 + "\n")
            ps = results["price_stats"]
            f.write(f"Минимальная цена: £{ps['min']:.2f}\n")
            f.write(f"Максимальная цена: £{ps['max']:.2f}\n")
            f.write(f"Средняя цена: £{ps['mean']:.2f}\n")
            f.write(f"Медианная цена: £{ps['median']:.2f}\n")
            f.write(f"Стандартное отклонение: £{ps['std']:.2f}\n\n")

            f.write("Распределение по ценовым диапазонам:\n")
            for ra, count in results["price_range_distribution"].items():
                f.write(f"  - {ra}: {count} книг\n")
            f.write("\n")

            # 3. Статистика по рейтингам
            f.write("3. СТАТИСТИКА ПО РЕЙТИНГАМ\n")
            f.write("-" * 100 + "\n")
            rs = results["rating_stats"]
            f.write(f"Минимальный рейтинг: {rs['min']} ★\n")
            f.write(f"Максимальный рейтинг: {rs['max']} ★\n")
            f.write(f"Средний рейтинг: {rs['mean']:.2f} ★\n")
            f.write(f"Медианный рейтинг: {rs['median']:.1f} ★\n\n")

            f.write("Распределение по рейтингам:\n")
            for rating, count in rs["distribution"].items():
                percent = (count / results["total_books"]) * 100
                stars = "★" * int(rating) + "☆" * (5 - int(rating))
                f.write(f"  - {stars} ({rating}/5): {count} книг ({percent:.1f}%)\n")
            f.write("\n")

            # 4. Корреляция
            f.write("4. КОРРЕЛЯЦИЯ ЦЕНЫ И РЕЙТИНГА\n")
            f.write("-" * 100 + "\n")
            corr = results["price_rating_correlation"]
            f.write(f"Коэффициент корреляции: {corr:.4f}\n")
            f.write(f"Интерпретация: {self._get_correlation_interpretation(corr)}\n")
            f.write(
                "Это означает, что "
                + (
                    "более дорогие книги, как правило, имеют более высокий рейтинг."
                    if corr > 0
                    else "более дешёвые книги имеют более высокий рейтинг."
                )
                + "\n\n"
            )

            # 5. Детальная статистика по категориям
            f.write("5. ДЕТАЛЬНАЯ СТАТИСТИКА ПО КАТЕГОРИЯМ\n")
            f.write("-" * 100 + "\n\n")
            for cat, stats in results["category_stats"].items():
                f.write(f"{cat.upper()}:\n")
                f.write(f"  Количество книг: {stats['count']}\n")
                f.write(f"  Средняя цена: £{stats['avg_price']:.2f}\n")
                f.write(f"  Средний рейтинг: {stats['avg_rating']:.2f} ★\n")
                f.write(
                    f"  Диапазон цен: £{stats['min_price']:.2f} - £{stats['max_price']:.2f}\n\n"
                )

            # 6. Топ-5 Самых дорогих
            f.write("6. ТОП-5 САМЫХ ДОРОГИХ КНИГ\n")
            f.write("-" * 100 + "\n")
            for i, book in enumerate(results["most_expensive"], 1):
                stars = "★" * int(book["rating"]) + "☆" * (5 - int(book["rating"]))
                f.write(f"{i}. {book['title']}\n")
                f.write(f"   Цена: {book['price']}\n")
                f.write(f"   Категория: {book['category'].upper()}\n")
                f.write(f"   Рейтинг: {stars} ({book['rating']}/5)\n\n")

            # 7. Топ-5 Самых дешевых
            f.write("7. ТОП-5 САМЫХ ДЕШЕВЫХ КНИГ\n")
            f.write("-" * 100 + "\n")
            for i, book in enumerate(results["cheapest"], 1):
                stars = "★" * int(book["rating"]) + "☆" * (5 - int(book["rating"]))
                f.write(f"{i}. {book['title']}\n")
                f.write(f"   Цена: {book['price']}\n")
                f.write(f"   Категория: {book['category'].upper()}\n")
                f.write(f"   Рейтинг: {stars} ({book['rating']}/5)\n\n")

            # 8. Топ-5 С наивысшим рейтингом
            f.write("8. ТОП-5 КНИГ С НАИВЫСШИМ РЕЙТИНГОМ\n")
            f.write("-" * 100 + "\n")
            for i, book in enumerate(results["highest_rated"], 1):
                stars = "★" * int(book["rating"]) + "☆" * (5 - int(book["rating"]))
                f.write(f"{i}. {book['title']}\n")
                f.write(f"   Цена: {book['price']}\n")
                f.write(f"   Категория: {book['category'].upper()}\n")
                f.write(f"   Рейтинг: {stars} ({book['rating']}/5)\n\n")

            # Заключение
            f.write("=" * 100 + "\n")
            f.write("ЗАКЛЮЧЕНИЕ\n")
            f.write("=" * 100 + "\n")
            f.write(
                f"Проанализировано {results['total_books']} книг из {len(results['categories'])} категорий.\n"
            )
            f.write(
                f"Средняя цена книги составляет £{results['price_stats']['mean']:.2f}, средний рейтинг - {results['rating_stats']['mean']:.2f} звезд.\n"
            )
            top_cat = list(results["category_counts"].keys())[0]
            f.write(
                f"Самая представленная категория - {top_cat.upper()} ({results['category_counts'][top_cat]} книг).\n\n"
            )
            f.write("=" * 100 + "\n")

        logger.info(f"Отчет сохранен: {self.output_file}")

    def run(self) -> None:
        """Запуск аналитики."""
        try:
            df = self._load_data()
            results = self._analyze_data(df)
            self._generate_report(results)
            logger.info("Аналитика завершена успешно")
        except Exception as e:
            logger.exception(f"Ошибка аналитики: {e}")
            raise


if __name__ == "__main__":
    analytics = BookAnalytics()
    analytics.run()
