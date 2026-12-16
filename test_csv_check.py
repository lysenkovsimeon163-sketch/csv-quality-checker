import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

from csv_check import check


HEADER = "order_id,quantity,unit_price\n"
ROOT = Path(__file__).resolve().parent


class CsvTests(unittest.TestCase):
    def codes(self, value, delimiter=","):
        return [(issue.line, issue.code, issue.field) for issue in check(io.StringIO(value), delimiter).issues]

    def test_valid(self):
        report = check(io.StringIO(HEADER + 'A-1,2,"1,50"\nA-2,1,0\n'))
        self.assertEqual((report.rows_checked, report.issue_count), (2, 0))

    def test_empty_file(self):
        self.assertEqual(self.codes(""), [(1, "empty_file", None)])

    def test_missing_column(self):
        self.assertEqual(self.codes("order_id,unit_price\nA,5"), [(1, "missing_column", "quantity")])

    def test_bad_header(self):
        self.assertEqual(self.codes("order_id,quantity,unit_price,order_id,\n"),
                         [(1, "empty_header", None), (1, "duplicate_header", None)])

    def test_missing_type_and_duplicate(self):
        self.assertEqual(self.codes(HEADER + "A,,1\n A ,0,-2\n"),
                         [(2, "missing_value", "quantity"), (3, "duplicate_id", "order_id"),
                          (3, "invalid_quantity", "quantity"), (3, "invalid_price", "unit_price")])

    def test_wrong_width_with_physical_line_number(self):
        self.assertEqual(self.codes(HEADER + '\n"A\nB",1,2\nA,3\n'), [(5, "wrong_width", None)])

    def test_malformed_csv(self):
        self.assertEqual(self.codes(HEADER + '"unfinished'), [(2, "malformed_csv", None)])

    def test_semicolon(self):
        self.assertEqual(self.codes("order_id;quantity;unit_price\nA;2;1,50\n", ";"), [])

    def test_examples_cli_json_and_privacy(self):
        run = subprocess.run(
            [sys.executable, str(ROOT / "csv_check.py"), str(ROOT / "example_orders.csv"), "--json"],
            capture_output=True, check=False,
        )
        self.assertEqual(run.returncode, 1)
        result = json.loads(run.stdout)
        self.assertEqual((result["rows_checked"], result["issue_count"]), (4, 4))
        self.assertNotIn(b"DEMO-01", run.stdout)

    def test_missing_file_exit_2(self):
        run = subprocess.run([sys.executable, str(ROOT / "csv_check.py"), "__missing_demo__.csv"],
                             capture_output=True, check=False)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, b"")

    def test_report_contains_at_most_100_issues(self):
        report = check(io.StringIO(HEADER + "a\n" * 123))
        self.assertEqual((report.issue_count, len(report.issues)), (123, 100))

    def test_formula_text_is_not_read_as_code_or_exported(self):
        self.assertEqual(self.codes(HEADER + 'A,1,"=SUM(1,2)"\n'), [(2, "invalid_price", "unit_price")])


if __name__ == "__main__":
    unittest.main()
