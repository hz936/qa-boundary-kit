"""Generate boundary-value and equivalence-partition test cases from a JSON spec."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any

SUPPORTED_TYPES = {"integer", "number", "string", "enum", "boolean", "date"}
MISSING = object()


@dataclass(frozen=True)
class TestCase:
    id: str
    field: str
    category: str
    input: Any
    expected: str
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SpecError(ValueError):
    """Raised when a field specification is invalid."""


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_spec(spec: Any) -> list[dict[str, Any]]:
    if not isinstance(spec, dict) or not isinstance(spec.get("fields"), list):
        raise SpecError("Spec must be a JSON object with a 'fields' array.")
    if not spec["fields"]:
        raise SpecError("'fields' must contain at least one field.")

    seen: set[str] = set()
    for index, field in enumerate(spec["fields"], start=1):
        where = f"fields[{index - 1}]"
        if not isinstance(field, dict):
            raise SpecError(f"{where} must be an object.")
        name = field.get("name")
        if not isinstance(name, str) or not name.strip():
            raise SpecError(f"{where}.name must be a non-empty string.")
        if name in seen:
            raise SpecError(f"Duplicate field name: {name!r}.")
        seen.add(name)

        field_type = field.get("type")
        if field_type not in SUPPORTED_TYPES:
            raise SpecError(
                f"{where}.type must be one of {sorted(SUPPORTED_TYPES)}; got {field_type!r}."
            )
        if "required" in field and not isinstance(field["required"], bool):
            raise SpecError(f"{where}.required must be true or false.")

        if field_type in {"integer", "number"}:
            for key in ("min", "max"):
                if key in field and not _is_number(field[key]):
                    raise SpecError(f"{where}.{key} must be a number.")
                if field_type == "integer" and key in field and not float(field[key]).is_integer():
                    raise SpecError(f"{where}.{key} must be an integer.")
            if "min" in field and "max" in field and field["min"] > field["max"]:
                raise SpecError(f"{where}.min must not be greater than max.")
            if "step" in field and (not _is_number(field["step"]) or field["step"] <= 0):
                raise SpecError(f"{where}.step must be a positive number.")

        if field_type == "string":
            for key in ("min_length", "max_length"):
                if key in field and (
                    not isinstance(field[key], int) or isinstance(field[key], bool) or field[key] < 0
                ):
                    raise SpecError(f"{where}.{key} must be a non-negative integer.")
            if (
                "min_length" in field
                and "max_length" in field
                and field["min_length"] > field["max_length"]
            ):
                raise SpecError(f"{where}.min_length must not exceed max_length.")

        if field_type == "date":
            parsed = {}
            for key in ("min", "max"):
                if key in field:
                    try:
                        parsed[key] = date.fromisoformat(field[key])
                    except (TypeError, ValueError):
                        raise SpecError(f"{where}.{key} must be an ISO date (YYYY-MM-DD).")
            if "min" in parsed and "max" in parsed and parsed["min"] > parsed["max"]:
                raise SpecError(f"{where}.min must not be after max.")

        if field_type == "enum":
            values = field.get("values")
            if not isinstance(values, list) or not values:
                raise SpecError(f"{where}.values must be a non-empty array.")
            if len({json.dumps(v, sort_keys=True) for v in values}) != len(values):
                raise SpecError(f"{where}.values must not contain duplicates.")

    return spec["fields"]


def _clean_number(value: float, field_type: str) -> int | float:
    if field_type == "integer":
        return int(round(value))
    return round(value, 10)


def _numeric_cases(field: dict[str, Any]) -> list[tuple[str, Any, str, str]]:
    field_type = field["type"]
    step = field.get("step", 1 if field_type == "integer" else 0.01)
    minimum = field.get("min")
    maximum = field.get("max")
    cases: list[tuple[str, Any, str, str]] = []

    if minimum is not None and maximum is not None:
        typical = _clean_number((minimum + maximum) / 2, field_type)
    elif minimum is not None:
        typical = _clean_number(minimum + step, field_type)
    elif maximum is not None:
        typical = _clean_number(maximum - step, field_type)
    else:
        typical = 1 if field_type == "integer" else 1.0
    cases.append(("valid", typical, "accept", "Typical value inside the valid range."))

    if minimum is not None:
        cases.extend(
            [
                ("boundary", _clean_number(minimum - step, field_type), "reject", "Just below the minimum."),
                ("boundary", _clean_number(minimum, field_type), "accept", "Exactly at the minimum."),
                ("boundary", _clean_number(minimum + step, field_type), "accept", "Just above the minimum."),
            ]
        )
    if maximum is not None:
        cases.extend(
            [
                ("boundary", _clean_number(maximum - step, field_type), "accept", "Just below the maximum."),
                ("boundary", _clean_number(maximum, field_type), "accept", "Exactly at the maximum."),
                ("boundary", _clean_number(maximum + step, field_type), "reject", "Just above the maximum."),
            ]
        )
    cases.append(("invalid-type", "not-a-number", "reject", "Text supplied for a numeric field."))
    return cases


def _string_cases(field: dict[str, Any]) -> list[tuple[str, Any, str, str]]:
    min_length = field.get("min_length", 0)
    max_length = field.get("max_length")
    typical_length = max(min_length, 1)
    if max_length is not None:
        typical_length = min(typical_length, max_length)
    cases: list[tuple[str, Any, str, str]] = [
        ("valid", "a" * typical_length, "accept", "Typical string within the length limits.")
    ]
    if min_length > 0:
        cases.extend(
            [
                ("boundary", "a" * (min_length - 1), "reject", "One character below the minimum length."),
                ("boundary", "a" * min_length, "accept", "Exactly the minimum length."),
                ("boundary", "a" * (min_length + 1), "accept", "One character above the minimum length."),
            ]
        )
    if max_length is not None and max_length > 0:
        cases.extend(
            [
                ("boundary", "a" * (max_length - 1), "accept", "One character below the maximum length."),
                ("boundary", "a" * max_length, "accept", "Exactly the maximum length."),
                ("boundary", "a" * (max_length + 1), "reject", "One character above the maximum length."),
            ]
        )
    cases.append(("invalid-type", 12345, "reject", "Number supplied for a string field."))
    return cases


def _enum_cases(field: dict[str, Any]) -> list[tuple[str, Any, str, str]]:
    cases = [
        ("valid", value, "accept", "Allowed enum value.") for value in field["values"]
    ]
    invalid = "__invalid__"
    while invalid in field["values"]:
        invalid += "_"
    cases.append(("invalid-value", invalid, "reject", "Value outside the allowed enum set."))
    return cases


def _boolean_cases() -> list[tuple[str, Any, str, str]]:
    return [
        ("valid", True, "accept", "Boolean true."),
        ("valid", False, "accept", "Boolean false."),
        ("invalid-type", "yes", "reject", "Text supplied for a boolean field."),
    ]


def _date_cases(field: dict[str, Any]) -> list[tuple[str, Any, str, str]]:
    minimum = date.fromisoformat(field["min"]) if "min" in field else None
    maximum = date.fromisoformat(field["max"]) if "max" in field else None
    one = timedelta(days=1)
    if minimum and maximum:
        typical = minimum + (maximum - minimum) / 2
    elif minimum:
        typical = minimum + one
    elif maximum:
        typical = maximum - one
    else:
        typical = date(2026, 1, 15)
    cases = [("valid", typical.isoformat(), "accept", "Typical date inside the valid range.")]
    if minimum:
        cases += [("boundary", (minimum-one).isoformat(), "reject", "One day before the minimum date."),
                  ("boundary", minimum.isoformat(), "accept", "Exactly the minimum date."),
                  ("boundary", (minimum+one).isoformat(), "accept", "One day after the minimum date.")]
    if maximum:
        cases += [("boundary", (maximum-one).isoformat(), "accept", "One day before the maximum date."),
                  ("boundary", maximum.isoformat(), "accept", "Exactly the maximum date."),
                  ("boundary", (maximum+one).isoformat(), "reject", "One day after the maximum date.")]
    cases += [("invalid-format", "2026-13-40", "reject", "Impossible calendar date."),
              ("invalid-type", 20260115, "reject", "Number supplied for a date field.")]
    return cases


def generate_cases(spec: Any) -> list[TestCase]:
    fields = validate_spec(spec)
    result: list[TestCase] = []
    counter = 1

    for field in fields:
        field_type = field["type"]
        if field_type in {"integer", "number"}:
            raw_cases = _numeric_cases(field)
        elif field_type == "string":
            raw_cases = _string_cases(field)
        elif field_type == "date":
            raw_cases = _date_cases(field)
        elif field_type == "enum":
            raw_cases = _enum_cases(field)
        else:
            raw_cases = _boolean_cases()

        if field.get("required", True):
            raw_cases.append(("missing", MISSING, "reject", "Required field is omitted."))
            if field_type in {"string", "date"}:
                raw_cases.append(("empty", "", "reject", "Required field is empty."))
        else:
            raw_cases.append(("missing", MISSING, "accept", "Optional field is omitted."))

        seen_inputs: dict[str, int] = {}
        field_cases: list[TestCase] = []
        for category, value, expected, rationale in raw_cases:
            marker = "<missing>" if value is MISSING else json.dumps(value, sort_keys=True)
            dedupe_key = f"{marker}:{expected}"
            if dedupe_key in seen_inputs:
                # Prefer the more informative "boundary" label over "valid".
                existing = field_cases[seen_inputs[dedupe_key]]
                if existing.category == "valid" and category == "boundary":
                    field_cases[seen_inputs[dedupe_key]] = TestCase(
                        id=existing.id,
                        field=existing.field,
                        category=category,
                        input=existing.input,
                        expected=expected,
                        rationale=rationale,
                    )
                continue
            seen_inputs[dedupe_key] = len(field_cases)
            field_cases.append(
                TestCase(
                    id=f"TC-{counter:03d}",
                    field=field["name"],
                    category=category,
                    input=None if value is MISSING else value,
                    expected=expected,
                    rationale=rationale,
                )
            )
            counter += 1
        result.extend(field_cases)
    return result


def _display_input(case: TestCase) -> str:
    if case.category == "missing":
        return "<missing>"
    return json.dumps(case.input, ensure_ascii=False)


def render_markdown(cases: list[TestCase]) -> str:
    lines = [
        "| ID | Field | Category | Input | Expected | Rationale |",
        "|---|---|---|---|---|---|",
    ]
    for case in cases:
        values = [
            case.id,
            case.field,
            case.category,
            f"`{_display_input(case)}`",
            case.expected,
            case.rationale,
        ]
        lines.append("| " + " | ".join(v.replace("|", "\\|") for v in values) + " |")
    return "\n".join(lines) + "\n"


def render_csv(cases: list[TestCase]) -> str:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["id", "field", "category", "input", "expected", "rationale"])
    for case in cases:
        writer.writerow(
            [case.id, case.field, case.category, _display_input(case), case.expected, case.rationale]
        )
    return output.getvalue()


def render_json(cases: list[TestCase]) -> str:
    payload = []
    for case in cases:
        item = case.to_dict()
        if case.category == "missing":
            item["input"] = None
            item["missing"] = True
        payload.append(item)
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render(cases: list[TestCase], output_format: str) -> str:
    if output_format == "md":
        return render_markdown(cases)
    if output_format == "csv":
        return render_csv(cases)
    if output_format == "json":
        return render_json(cases)
    raise ValueError(f"Unsupported format: {output_format}")
