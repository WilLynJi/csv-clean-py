#!/usr/bin/env python3
"""csv-clean-py：小而确定的 CSV 数据清洗工具（零依赖，仅标准库）。

给它一份从表格/系统导出的乱 CSV，它输出清洗后的 CSV 和一份中文
变更日志：删了多少重复行、多少空行，进出各多少行，可直接对账。

清洗规则（写死、可复现）：
- 剥离 UTF-8 BOM（Excel 导出常见），不污染表头首字段；
- 第一行非空行是表头，保留并 trim，不参与去重；表头前空行忽略不计数；
- 全空数据行删除并计数；每个字段去首尾空格/制表符；
- 去重：默认首列非空按首列、首列为空按整行；也可用 --key 指定列名或列号；
  保留第一次出现的行；
- 日期统一：YYYY/MM/DD、YYYY.MM.DD、YYYY-MM-DD、DD-MM-YYYY、DD/MM/YYYY
  转 YYYY-MM-DD。歧义规则：首段 4 位数字按年-月-日，否则按日/月/年，
  绝不按月/日/年猜；无效日期原样保留；
- 字段全程按字符串处理，邮编 010001 等前导零不丢；
- 变更日志恒有 输入 = 输出 + 删除重复 + 删除空行。
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

__version__ = "0.1.0"

# 严格五种日期格式：年优先 YYYY/MM/DD、YYYY.MM.DD、YYYY-MM-DD，
# 日优先 DD-MM-YYYY、DD/MM/YYYY；分隔符须前后一致，混合分隔符不认
_DATE_RE = re.compile(
    r"^(?:(?P<y1>\d{4})(?P<s1>[/.\-])(?P<m1>\d{1,2})(?P=s1)(?P<d1>\d{1,2})"
    r"|(?P<d2>\d{1,2})(?P<s2>[/\-])(?P<m2>\d{1,2})(?P=s2)(?P<y2>\d{4}))$"
)


def normalize_date(field: str) -> str:
    """把五种常见日期格式统一为 YYYY-MM-DD；非日期/无效日期原样返回。"""
    match = _DATE_RE.match(field)
    if not match:
        return field
    if match.group("y1"):
        year, month, day = (int(match.group(k)) for k in ("y1", "m1", "d1"))
    else:
        year, month, day = (int(match.group(k)) for k in ("y2", "m2", "d2"))
    try:
        return date(year, month, day).isoformat()
    except ValueError:  # 如 13 月、2 月 30 日：不乱改，原样保留
        return field


@dataclass
class CleanResult:
    """清洗结果：输出文本 + 对账数字 + 中文变更日志。"""

    output: str
    input_rows: int
    output_rows: int
    duplicates_removed: int
    empty_removed: int
    changelog: str


def _is_empty(row: list[str]) -> bool:
    return all(field == "" for field in row)


def _resolve_key(key: str | None, header: list[str]) -> int | None:
    """把 --key（列名或 1 起列号）解析为 0 起下标；None 表示默认规则。"""
    if key is None:
        return None
    if key in header:
        return header.index(key)
    if key.isdigit() and 1 <= int(key) <= len(header):
        return int(key) - 1
    raise ValueError(
        f"去重列 {key!r} 不存在。可用列名：{', '.join(header)}；"
        f"或用 1-{len(header)} 的列号。"
    )


def clean_csv(text: str, key: str | None = None) -> CleanResult:
    """清洗 CSV 文本。key 指定去重列（列名或 1 起列号字符串）。"""
    if text.startswith("\ufeff"):
        text = text[1:]
    # skipinitialspace：容忍逗号/引号前的空白（如 2, "b" ,x）
    rows = list(csv.reader(io.StringIO(text), skipinitialspace=True))

    # 找表头：第一行非空行；表头前空行忽略且不计数
    idx = 0
    while idx < len(rows) and _is_empty([f.strip() for f in rows[idx]]):
        idx += 1
    if idx >= len(rows):
        return CleanResult("", 0, 0, 0, 0, _changelog(0, 0, 0, 0))

    header = [f.strip() for f in rows[idx]]
    key_idx = _resolve_key(key, header)

    seen: set = set()
    kept: list[list[str]] = []
    input_rows = duplicates = empty = 0
    for raw in rows[idx + 1:]:
        input_rows += 1
        row = [normalize_date(f.strip()) for f in raw]
        if _is_empty(row):
            empty += 1
            continue
        if key_idx is not None:
            dedup_key = ("col", row[key_idx]) if key_idx < len(row) else ("row", tuple(row))
        elif row and row[0] != "":
            dedup_key = ("first", row[0])
        else:
            dedup_key = ("row", tuple(row))
        if dedup_key in seen:
            duplicates += 1
            continue
        seen.add(dedup_key)
        kept.append(row)

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(kept)
    return CleanResult(
        output=buf.getvalue(),
        input_rows=input_rows,
        output_rows=len(kept),
        duplicates_removed=duplicates,
        empty_removed=empty,
        changelog=_changelog(input_rows, len(kept), duplicates, empty),
    )


def _changelog(input_rows: int, output_rows: int, dup: int, empty: int) -> str:
    return (
        f"变更日志：数据行输入 {input_rows} 行，输出 {output_rows} 行；"
        f"删除重复行 {dup} 行，删除空行 {empty} 行；"
        "字段已去首尾空格，日期已统一为 YYYY-MM-DD，前导零保留。"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="csv-clean",
        description="CSV 数据清洗：去重、去空行、日期统一、保留前导零，附中文变更日志。",
    )
    parser.add_argument("input", help="输入 CSV 文件路径（- 表示标准输入）")
    parser.add_argument("-o", "--output", help="输出 CSV 文件路径（缺省打印到标准输出）")
    parser.add_argument("--key", help="去重列：列名或列号（1 起）；缺省按首列/整行规则")
    parser.add_argument("--version", action="version", version=f"csv-clean-py {__version__}")
    args = parser.parse_args(argv)

    try:
        if args.input == "-":
            text = sys.stdin.read()
        else:
            # utf-8-sig 自动剥 BOM；errors 严格，编码不对直接友好报错
            text = Path(args.input).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        print(f"错误：找不到输入文件 {args.input!r}，请检查路径。", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print("错误：文件不是 UTF-8 编码，请先在 Excel 里另存为 CSV UTF-8 再试。",
              file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"错误：读取输入失败（{exc.strerror or exc}）。", file=sys.stderr)
        return 2

    try:
        result = clean_csv(text, key=args.key)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    except csv.Error as exc:
        print(f"错误：CSV 解析失败（{exc}），请检查引号是否配对。", file=sys.stderr)
        return 2

    if args.output:
        try:
            Path(args.output).write_text(result.output, encoding="utf-8", newline="")
        except OSError as exc:
            print(f"错误：写入输出失败（{exc.strerror or exc}）。", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(result.output)
    print(result.changelog, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
