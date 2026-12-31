# csv-clean-py

一个小而确定的 CSV 数据清洗工具，Python 实现，**零依赖**（仅标准库，Python 3.10+）。
给它一份从表格/系统导出的乱 CSV，它输出清洗后的 CSV 和一份中文变更日志：
删了多少重复行、多少空行，进出各多少行，一眼能对账。

## 功能

- **BOM 处理**：输入开头带 UTF-8 BOM（Excel 导出常见）时自动剥离，不污染表头首字段。
- **去空行**：所有字段都为空的数据行删除并计数。
- **字段 trim**：每个字段去掉首尾空格/制表符，表头同样处理。
- **去重**：默认首列非空时按首列值去重（订单号场景），首列为空时按整行去重；
  也可用 `--key` 指定按某列去重（列名或列号）。保留第一次出现的行。
- **日期统一**：`YYYY/MM/DD`、`YYYY.MM.DD`、`YYYY-MM-DD`、`DD-MM-YYYY`、`DD/MM/YYYY`
  统一转成 `YYYY-MM-DD`。歧义规则写死：首段是 4 位数字按年-月-日，否则按日/月/年，
  绝不按月/日/年猜。无效日期（如 13 月、2 月 30 日）原样保留，不乱改。
- **保留前导零**：字段全程按字符串处理，邮编 `010001`、编号等不会被吃掉开头的 0。
- **引号字段**：支持带逗号的引号字段、双写引号转义、引号前后空白，输出时按需重新加引号。
- **中文变更日志**：数据行输入/输出行数、删除重复行数、删除空行数。输入行数包含空行与
  重复行，恒有 输入 = 输出 + 删除重复 + 删除空行，可直接对账。
- **友好报错**：文件不存在、编码不对、去重列不存在时给出中文提示和改法，退出码 2。

第一行非空行视为表头，保留并 trim，不参与去重；表头前的空行忽略且不计数。

## 用法

```bash
# 清洗并写到文件，变更日志打印到终端
python3 csv_clean.py examples/input.csv -o examples/output.csv

# 按邮箱列去重
python3 csv_clean.py customers.csv -o clean.csv --key email

# 按第 2 列去重；不写 -o 时清洗结果打印到标准输出
python3 csv_clean.py data.csv --key 2

# 从标准输入读
cat data.csv | python3 csv_clean.py - -o clean.csv
```

作为库使用：

```python
from csv_clean import clean_csv, normalize_date

result = clean_csv(open("data.csv", encoding="utf-8-sig").read(), key="email")
print(result.output)
print(result.changelog)
```

## 示例

输入（`examples/input.csv`）：

```csv
order_id, name ,postcode,order_date
A1001,  Li Wei ,010001,2026/12/01
A1002,Zhang Min,200001,01-12-2026
A1001,Li Wei,010001,2026-12-01

A1003,Wang Fang,051000,2026.12.03
A1004,Chen Jie,310001,05/12/2026
```

输出（`examples/output.csv`）：

```csv
order_id,name,postcode,order_date
A1001,Li Wei,010001,2026-12-01
A1002,Zhang Min,200001,2026-12-01
A1003,Wang Fang,051000,2026-12-03
A1004,Chen Jie,310001,2026-12-05
```

变更日志：

```text
变更日志：数据行输入 6 行，输出 4 行；删除重复行 1 行，删除空行 1 行；字段已去首尾空格，日期已统一为 YYYY-MM-DD，前导零保留。
```

## 测试

```bash
python3 -m unittest discover -s tests -v   # 20 个用例，零依赖
```

覆盖：示例对账、前导零、BOM、空输入、表头前空行、按列名/列号去重、错误列名、
引号字段往返、首列为空整行去重、尾随逗号与引号空白、五种日期格式、日期歧义、
无效日期保留、命令行文件往返与友好报错。

## 已知限制

- 日期规范化对所有字段生效，形如日期的编号字段也会被转换，使用前请确认。
- 输入须为 UTF-8（带 BOM 可）；GBK 文件请先在 Excel 里另存为 CSV UTF-8。
- 整文件读入内存，超大文件（数百 MB 以上）不适用。

## AI 辅助披露

本项目由 AI 辅助编写（代码生成、测试与文档），人工审查清洗规则与测试结果。
清洗规则、日期歧义处理和验收标准均在上文写明，可复现验证。

## 许可证

Apache-2.0，见 [LICENSE](LICENSE)。
