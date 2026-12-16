"""Локальная проверка выгрузки заказов перед импортом."""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
import sys
from typing import TextIO

REQUIRED = ("order_id", "quantity", "unit_price")
DELIMITERS = {"comma": ",", "semicolon": ";", "tab": "\t"}
POSITIVE_INT = re.compile(r"[0-9]{1,9}")
PRICE = re.compile(r"[0-9]{1,9}(?:[.,][0-9]{1,2})?")
MESSAGES = {
    "empty_file": "нет строки с заголовками",
    "missing_column": "обязательный столбец отсутствует",
    "duplicate_header": "в заголовке повторяется имя столбца",
    "empty_header": "в заголовке есть столбец без имени",
    "wrong_width": "число полей не совпадает с заголовком",
    "missing_value": "обязательное поле пустое",
    "duplicate_id": "идентификатор заказа уже встречался",
    "invalid_quantity": "требуется целое число от 1 до 999999999",
    "invalid_price": "требуется неотрицательное число, до 2 знаков после разделителя",
    "malformed_csv": "нарушена структура CSV",
}


@dataclass(frozen=True)
class Issue:
    line: int
    code: str
    field: str | None = None


@dataclass
class Report:
    rows_checked: int = 0
    issue_count: int = 0
    issues: list[Issue] = field(default_factory=list)

    def add(self, line: int, code: str, column: str | None = None) -> None:
        self.issue_count += 1
        if len(self.issues) < 100:
            self.issues.append(Issue(line, code, column))


def check(stream: TextIO, delimiter: str = ",") -> Report:
    report = Report()
    reader = csv.reader(stream, delimiter=delimiter, strict=True)
    try:
        try:
            headers = [header.strip() for header in next(reader)]
        except StopIteration:
            report.add(1, "empty_file")
            return report
        if not headers or any(not name for name in headers):
            report.add(1, "empty_header")
        if len(headers) != len(set(headers)):
            report.add(1, "duplicate_header")
        for column in REQUIRED:
            if column not in headers:
                report.add(1, "missing_column", column)
        if report.issue_count:
            return report
        columns = {name: headers.index(name) for name in REQUIRED}
        seen_ids: set[str] = set()
        while True:
            start_line = reader.line_num + 1
            try:
                row = next(reader)
            except StopIteration:
                break
            if not row:
                continue
            report.rows_checked += 1
            if len(row) != len(headers):
                report.add(start_line, "wrong_width")
                continue
            values = {name: row[index].strip() for name, index in columns.items()}
            for name, value in values.items():
                if not value:
                    report.add(start_line, "missing_value", name)

            order_id = values["order_id"]
            if order_id:
                if order_id in seen_ids:
                    report.add(start_line, "duplicate_id", "order_id")
                seen_ids.add(order_id)
            quantity = values["quantity"]
            if quantity and (not POSITIVE_INT.fullmatch(quantity) or int(quantity) == 0):
                report.add(start_line, "invalid_quantity", "quantity")
            price = values["unit_price"]
            if price and not PRICE.fullmatch(price):
                report.add(start_line, "invalid_price", "unit_price")
    except csv.Error:
        report.add(max(reader.line_num, 1), "malformed_csv")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="CSV-файл в UTF-8")
    parser.add_argument("--delimiter", choices=DELIMITERS, default="comma")
    parser.add_argument("--json", action="store_true", help="машиночитаемый отчёт вместо текста")
    args = parser.parse_args(argv)
    try:
        with args.input.open(encoding="utf-8-sig", newline="") as stream:
            report = check(stream, DELIMITERS[args.delimiter])
    except (OSError, UnicodeError):
        print("Не удалось прочитать файл. Проверьте путь, права доступа и кодировку UTF-8.", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({**asdict(report), "truncated": report.issue_count > len(report.issues)}, ensure_ascii=True))
    else:
        print(f"Строк проверено: {report.rows_checked}. Ошибок: {report.issue_count}.")
        for issue in report.issues:
            column = f" ({issue.field})" if issue.field else ""
            print(f"Строка {issue.line}{column}: {MESSAGES[issue.code]}.")
        remaining = report.issue_count - len(report.issues)
        if remaining:
            print(f"Не показано ошибок: {remaining}.")
    return 1 if report.issue_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
