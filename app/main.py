#!/usr/bin/env python3
import argparse
import csv
import sys
from collections import defaultdict
from typing import Dict, Iterable, List, Tuple, Callable

Brand = str
Rating = float
Agg = Dict[Brand, List[Rating]]
ReportItems = List[Tuple[Brand, float]]

# ===================== IO & агрегирование =====================

def _read_csv_file(path: str) -> Iterable[Tuple[Brand, Rating]]:
    """Читает CSV с колонками 'brand' и 'rating'. Пропускает пустые/невалидные rating."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        need = {"brand", "rating"}
        if not reader.fieldnames or not need.issubset({h.strip().lower() for h in reader.fieldnames}):
            raise ValueError(f"CSV {path} должен содержать заголовки 'brand' и 'rating'")
        for row in reader:
            brand = (row.get("brand") or "").strip()
            rating_raw = (row.get("rating") or "").strip()
            if not brand:
                continue
            try:
                rating = float(rating_raw)
            except ValueError:
                continue
            yield brand, rating


def aggregate(paths: Iterable[str]) -> Agg:
    acc: Agg = defaultdict(list)
    for p in paths:
        for b, r in _read_csv_file(p):
            acc[b].append(r)
    return acc

# ===================== Рендер таблицы =====================

def _box_table(rows: List[Tuple[str, str, str]]) -> str:
    """Рамочная таблица (+---+)"""
    headers = ("", "brand", "rating")
    col_w = [
        max(len(headers[0]), *(len(r[0]) for r in rows)) if rows else len(headers[0]),
        max(len(headers[1]), *(len(r[1]) for r in rows)) if rows else len(headers[1]),
        max(len(headers[2]), *(len(r[2]) for r in rows)) if rows else len(headers[2]),
    ]

    def hline() -> str:
        return "+" + "+".join("-" * (w + 2) for w in col_w) + "+"

    def fmt_row(vals: Tuple[str, str, str]) -> str:
        return "| " + " | ".join(f"{v:<{col_w[i]}}" for i, v in enumerate(vals)) + " |"

    out = [hline(), fmt_row(headers), hline()]
    out.extend(fmt_row(r) for r in rows)
    out.append(hline())
    return "\n".join(out)


def render_table(items: ReportItems) -> str:
    rows = [(str(i), b, f"{v:.2f}") for i, (b, v) in enumerate(items, 1)]
    return _box_table(rows)

# ===================== Репорты =====================

def report_average_rating(acc: Agg, *, order: str) -> ReportItems:
    """Средняя оценка брендов."""
    avg = {b: (sum(rs) / len(rs)) for b, rs in acc.items() if rs}
    reverse = (order == "desc")
    return sorted(avg.items(), key=lambda kv: kv[1], reverse=reverse)

# ===================== Глобальный реестр =====================

REPORTS: Dict[str, Callable[..., ReportItems]] = {
    "average-rating": report_average_rating,
    # Вот сюда добавляем новые функции для обработки отчётов в формате "название отчёта, передаваемое в терминал" : "ссылка на соответствующий метод"
}

# ===================== Парсер аргументов =====================

def _usage_hint() -> str:
    return (
        "Использование:\n"
        "  --files <csv> [<csv> ...]  Список CSV-файлов\n"
        "  --report average-rating    Тип отчёта\n"
        "  [--order desc|asc]         Порядок сортировки (по умолчанию: desc)\n"
        "\n"
        "Пример:\n"
        "  python main.py --files data1.csv data2.csv --report average-rating --order asc\n"
    )

def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Анализ рейтингов брендов по CSV (табличный вывод)",
        add_help=True,
        exit_on_error=False,
    )
    parser.add_argument("--files", nargs="+", required=True, help="Список CSV-файлов")
    parser.add_argument("--report", required=True, choices=sorted(REPORTS.keys()),
                        help="Тип отчёта (например: average-rating)")
    parser.add_argument("--order", choices=["desc", "asc"], default="desc",
                        help="Порядок сортировки")

    ns, tail = parser.parse_known_args(argv)

    if tail:
        raise argparse.ArgumentError(None, f"Неизвестные аргументы: {' '.join(tail)}")

    if not ns.files:
        raise argparse.ArgumentError(None, "Нужно указать хотя бы один файл через --files")

    return ns


# ===================== main =====================

def main(argv: List[str] | None = None) -> int:
    try:
        args = parse_args(argv or sys.argv[1:])
    except (argparse.ArgumentError, argparse.ArgumentTypeError) as e:
        sys.stderr.write(f"Ошибка аргументов: {e}\n{_usage_hint()}")
        return 3
    except SystemExit:
        sys.stderr.write(_usage_hint())
        return 3

    try:
        acc = aggregate(args.files)

        report_fn = REPORTS.get(args.report)
        if report_fn is None:
            raise ValueError(f"Неизвестный отчёт: {args.report}")

        items = report_fn(acc, order=args.order)
        out = render_table(items)

        sys.stdout.write(out + ("\n" if not out.endswith("\n") else ""))
        return 0

    except FileNotFoundError as e:
        sys.stderr.write(f"Файл не найден: {e}\n")
        return 2
    except ValueError as e:
        sys.stderr.write(f"Ошибка формата: {e}\n")
        return 3
    except Exception as e:
        sys.stderr.write(f"Неожиданная ошибка: {e}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
