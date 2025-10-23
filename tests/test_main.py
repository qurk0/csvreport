# tests/test_cli.py
import argparse
import textwrap
from pathlib import Path

import pytest

import app.main as cli


def write_csv(path: Path, content: str) -> None:
    """Пишем CSV без ведущей пустой строки, чтобы DictReader корректно схватил заголовок."""
    txt = textwrap.dedent(content).lstrip("\n")
    path.write_text(txt, encoding="utf-8")


def test_read_csv_and_aggregate(tmp_path: Path):
    f1 = tmp_path / "a.csv"
    f2 = tmp_path / "b.csv"
    write_csv(
        f1,
        """
        brand,rating
        Alfa,4.0
        Beta,3.5
        Alfa,5
        ,2.0
        Gamma,not_a_number
        """,
    )
    write_csv(
        f2,
        """
        brand,rating
        Beta,4
        Alfa,1.5
        """,
    )

    acc = cli.aggregate([str(f1), str(f2)])

    # Фильтрация мусора и агрегация по брендам
    assert set(acc.keys()) == {"Alfa", "Beta"}
    assert acc["Alfa"] == [4.0, 5.0, 1.5]
    assert acc["Beta"] == [3.5, 4.0]


def test_report_average_rating_desc_and_asc(tmp_path: Path):
    f = tmp_path / "data.csv"
    write_csv(
        f,
        """
        brand,rating
        A,4
        B,3
        C,5
        B,5
        """,
    )
    acc = cli.aggregate([str(f)])

    # По убыванию
    items_desc = cli.report_average_rating(acc, order="desc")
    values_desc = [v for _, v in items_desc]
    assert values_desc == sorted(values_desc, reverse=True)

    # По возрастанию
    items_asc = cli.report_average_rating(acc, order="asc")
    values_asc = [v for _, v in items_asc]
    assert values_asc == sorted(values_asc)


def test_box_table_formatting_basic():
    tbl = cli._box_table([("1", "Alfa", "4.20"), ("2", "Beta", "3.50")])
    lines = tbl.splitlines()

    # Рамка сверху/снизу
    assert lines[0].startswith("+") and lines[0].endswith("+")
    assert lines[-1] == lines[0]

    # Заголовок
    assert "| " in lines[1]
    assert "brand" in lines[1]
    assert "rating" in lines[1]

    # Кол-во столбцов стабильно (3 разделителя " | ")
    assert lines[1].count(" | ") == 2


def test_render_table_formats_values():
    items = [("A", 3.14159), ("B", 2.5)]
    out = cli.render_table(items)
    # Значения округляются до 2 знаков
    assert "3.14" in out
    assert "2.50" in out


def test_parse_args_valid(tmp_path: Path):
    f = tmp_path / "ok.csv"
    write_csv(
        f,
        """
        brand,rating
        X,5
        """,
    )
    args = cli.parse_args(["--files", str(f), "--report", "average-rating", "--order", "asc"])
    assert args.files == [str(f)]
    assert args.report == "average-rating"
    assert args.order == "asc"


def test_parse_args_unknown_tail_raises():
    # parse_args использует parse_known_args и сам бросает ArgumentError при "хвосте"
    with pytest.raises(argparse.ArgumentError):
        cli.parse_args(["--files", "x.csv", "--report", "average-rating", "--wat"])


def test_parse_args_missing_required_exits():
    # Отсутствует --files -> argparse делает sys.exit(2)
    with pytest.raises(SystemExit) as e:
        cli.parse_args(["--report", "average-rating"])
    assert e.value.code == 2



def test_main_success_prints_table_and_returns_zero(tmp_path: Path, capsys):
    f = tmp_path / "brands.csv"
    write_csv(
        f,
        """
        brand,rating
        A,4
        B,2
        A,6
        """,
    )
    code = cli.main(["--files", str(f), "--report", "average-rating", "--order", "desc"])
    out = capsys.readouterr()
    assert code == 0
    assert "brand" in out.out and "rating" in out.out
    assert out.err == ""


def test_main_file_not_found_returns_2_and_stderr(capsys):
    code = cli.main(["--files", "no_such.csv", "--report", "average-rating"])
    out = capsys.readouterr()
    assert code == 2
    assert "Файл не найден" in out.err


def test_main_invalid_header_returns_3(tmp_path: Path, capsys):
    # Формально ты сказал «файлы валидны», но код умеет обрабатывать некорректный хедер — зафиксируем контракт.
    f = tmp_path / "bad.csv"
    write_csv(
        f,
        """
        not_brand,not_rating
        Z,1
        """,
    )
    code = cli.main(["--files", str(f), "--report", "average-rating"])
    out = capsys.readouterr()
    assert code == 3
    assert "Ошибка формата" in out.err


def test_main_unknown_flag_returns_3_and_usage(capsys):
    code = cli.main(["--files", "x.csv", "--report", "average-rating", "--zzz"])
    out = capsys.readouterr()
    assert code == 3
    assert "Неизвестные аргументы" in out.err
    assert "Использование" in out.err
