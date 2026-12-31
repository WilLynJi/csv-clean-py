"""csv-clean-py 单元测试（标准库 unittest，零依赖）。"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from csv_clean import clean_csv, main, normalize_date  # noqa: E402

SAMPLE = (
    "order_id, name ,postcode,order_date\n"
    "A1001,  Li Wei ,010001,2026/12/01\n"
    "A1002,Zhang Min,200001,01-12-2026\n"
    "A1001,Li Wei,010001,2026-12-01\n"
    "\n"
    "A1003,Wang Fang,051000,2026.12.03\n"
    "A1004,Chen Jie,310001,05/12/2026\n"
)


class TestCleanCsv(unittest.TestCase):
    def test_sample_reconciles(self):
        r = clean_csv(SAMPLE)
        self.assertEqual((r.input_rows, r.output_rows), (6, 4))
        self.assertEqual((r.duplicates_removed, r.empty_removed), (1, 1))
        self.assertEqual(r.input_rows,
                         r.output_rows + r.duplicates_removed + r.empty_removed)
        self.assertIn("输入 6 行，输出 4 行", r.changelog)

    def test_leading_zero_kept(self):
        r = clean_csv(SAMPLE)
        self.assertIn("010001", r.output)
        self.assertIn("051000", r.output)

    def test_header_trimmed(self):
        self.assertTrue(clean_csv(SAMPLE).output.startswith("order_id,name,"))

    def test_bom_stripped(self):
        r = clean_csv("\ufeffid,name\n1,Li\n")
        self.assertTrue(r.output.startswith("id,name"))

    def test_empty_input(self):
        r = clean_csv("")
        self.assertEqual((r.output, r.input_rows, r.output_rows), ("", 0, 0))

    def test_leading_blank_lines_ignored(self):
        r = clean_csv("\n\nid,name\n1,Li\n")
        self.assertEqual((r.input_rows, r.output_rows, r.empty_removed), (1, 1, 0))

    def test_dedup_by_named_key(self):
        text = "id,email\n1,a@x.com\n2,a@x.com\n3,b@x.com\n"
        r = clean_csv(text, key="email")
        self.assertEqual((r.output_rows, r.duplicates_removed), (2, 1))

    def test_dedup_by_column_number(self):
        text = "id,email\n1,a@x.com\n2,a@x.com\n"
        self.assertEqual(clean_csv(text, key="2").output_rows, 1)

    def test_bad_key_raises_friendly(self):
        with self.assertRaises(ValueError):
            clean_csv("id,name\n1,Li\n", key="nope")

    def test_quoted_fields_roundtrip(self):
        text = 'id,note\n1,"hello, world"\n2,"say ""hi"""\n'
        r = clean_csv(text)
        self.assertIn('"hello, world"', r.output)
        self.assertIn('"say ""hi"""', r.output)

    def test_first_column_empty_dedup_whole_row(self):
        text = "id,name\n,Li\n,Li\n,Wang\n"
        r = clean_csv(text)
        self.assertEqual((r.output_rows, r.duplicates_removed), (2, 1))

    def test_trailing_comma_and_quoted_spaces(self):
        r = clean_csv('id,note,\n1,"a" ,\n2, "b" ,x\n')
        self.assertEqual(r.output, "id,note,\n1,a,\n2,b,x\n")


class TestNormalizeDate(unittest.TestCase):
    def test_five_formats(self):
        for raw in ("2026/12/01", "2026.12.01", "2026-12-01",
                    "01-12-2026", "01/12/2026"):
            self.assertEqual(normalize_date(raw), "2026-12-01", raw)

    def test_ambiguity_day_first(self):
        # 首段非 4 位按日/月/年，绝不按月/日/年猜
        self.assertEqual(normalize_date("05/12/2026"), "2026-12-05")

    def test_invalid_dates_kept(self):
        for raw in ("2026-13-01", "2026-02-30", "not-a-date", "010001"):
            self.assertEqual(normalize_date(raw), raw)

    def test_mixed_separators_not_dates(self):
        # 分隔符须前后一致；DD.MM.YYYY 不在五种格式内，一律原样保留
        for raw in ("2026/12-01", "01/12-2026", "01.12.2026"):
            self.assertEqual(normalize_date(raw), raw)


class TestCli(unittest.TestCase):
    def test_cli_file_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "in.csv", Path(tmp) / "out.csv"
            src.write_text(SAMPLE, encoding="utf-8")
            self.assertEqual(main([str(src), "-o", str(dst)]), 0)
            self.assertIn("2026-12-05", dst.read_text(encoding="utf-8"))

    def test_cli_missing_file_friendly(self):
        self.assertEqual(main(["/nonexistent/nope.csv"]), 2)

    def test_cli_bad_key_friendly(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.csv"
            src.write_text("id,name\n1,Li\n", encoding="utf-8")
            self.assertEqual(main([str(src), "--key", "nope"]), 2)

    def test_module_runnable(self):
        root = Path(__file__).resolve().parent.parent
        proc = subprocess.run(
            [sys.executable, str(root / "csv_clean.py"), "--version"],
            capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("csv-clean-py", proc.stdout)


if __name__ == "__main__":
    unittest.main()
