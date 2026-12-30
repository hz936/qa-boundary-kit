# qa-boundary-kit

Generate boundary-value and equivalence-partition test cases from a small JSON
field spec — no dependencies, Python 3.10+.

QA engineers repeatedly hand-write the same cases for every form and API:
just below the minimum, exactly at the minimum, just above it, the same at
the maximum, missing required fields, wrong types, and invalid enum values.
`qa-boundary-kit` turns a declarative spec into a ready-to-review test-case
table in Markdown, CSV, or JSON, so testers can spend their time on the
business rules instead of the boilerplate.

## Quick start

```bash
git clone https://github.com/hz936/qa-boundary-kit.git
cd qa-boundary-kit
PYTHONPATH=src python3 -m qa_boundary_kit.cli generate examples/checkout.json
```

Or install it:

```bash
pip install .
qa-boundary-kit generate examples/checkout.json --format csv -o cases.csv
```

## Spec format

```json
{
  "fields": [
    {"name": "quantity", "type": "integer", "min": 1, "max": 99, "required": true},
    {"name": "username", "type": "string", "min_length": 3, "max_length": 20},
    {"name": "payment_method", "type": "enum", "values": ["card", "cash", "wallet"]},
    {"name": "coupon_code", "type": "string", "min_length": 4, "max_length": 12, "required": false},
    {"name": "agree_to_terms", "type": "boolean"}
  ]
}
```

Supported field types:

| Type | Options | Generated cases |
|---|---|---|
| `integer` / `number` | `min`, `max`, `step` | typical value, min/max boundaries (±step), wrong type |
| `string` | `min_length`, `max_length` | typical value, length boundaries, empty, wrong type |
| `enum` | `values` | every allowed value, one invalid value |
| `boolean` | — | `true`, `false`, wrong type |
| `date` | `min`, `max` (ISO `YYYY-MM-DD`) | typical date, ±1 day boundaries, impossible date, wrong type |

Every field also gets a *missing* case: `reject` when `required` is true
(the default), `accept` when it is false.

## Output

```markdown
| ID | Field | Category | Input | Expected | Rationale |
|---|---|---|---|---|---|
| TC-001 | quantity | valid | `50` | accept | Typical value inside the valid range. |
| TC-002 | quantity | boundary | `0` | reject | Just below the minimum. |
| TC-003 | quantity | boundary | `1` | accept | Exactly at the minimum. |
...
```

Use `--format csv` for spreadsheets and test-management tools, or
`--format json` to feed the cases into your own automation.

## Use as a library

```python
from qa_boundary_kit import generate_cases, render

cases = generate_cases({"fields": [{"name": "age", "type": "integer", "min": 0, "max": 150}]})
print(render(cases, "md"))
```

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Roadmap

- [x] Date fields with ±1 day boundaries
- [ ] Date/time fields with relative boundaries (yesterday / today / tomorrow)
- [ ] Regex-pattern strings with generated matching and non-matching samples
- [ ] Pairwise combinations across fields
- [ ] Export adapters for common test-management tools

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## 中文简介

`qa-boundary-kit` 是一个零依赖的 Python 小工具：把表单/API 字段的约束
（最小值、最大值、长度、枚举、必填等）写成一份 JSON 规格，即可自动生成
边界值与等价类测试用例，输出 Markdown、CSV 或 JSON。它解决的是测试工程师
反复手写“最小值-1、最小值、最大值、最大值+1、必填缺失、类型错误”等
样板用例的问题，让人把时间花在业务规则本身上。

## License

[MIT](LICENSE)
