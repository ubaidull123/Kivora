from __future__ import annotations

import csv
import io

from kivora.artifacts.render import table_data
from kivora.artifacts.types import Plan, ValidationResult


def _safe_cell(value: str) -> str:
    text = str(value)
    if text.startswith(("=", "+", "@")):
        return "'" + text
    if text.startswith("-") and not text[1:2].isdigit():
        return "'" + text
    return text


class CsvAdapter:
    format = "csv"
    extension = ".csv"
    mime = "text/csv"
    label = "CSV"

    def generate(self, plan: Plan) -> bytes:
        headers, rows = table_data(plan)
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow([_safe_cell(cell) for cell in headers])
        for row in rows:
            writer.writerow([_safe_cell(cell) for cell in row])
        return buffer.getvalue().encode("utf-8")

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return ValidationResult(ok=False, errors=["CSV is not valid UTF-8"])

        rows = list(csv.reader(io.StringIO(text)))
        if not rows:
            errors.append("CSV is empty")
        elif not rows[0]:
            errors.append("CSV header is empty")
        else:
            width = len(rows[0])
            for index, row in enumerate(rows[1:], start=2):
                if len(row) != width:
                    errors.append(f"Row {index} has {len(row)} cells; expected {width}")

        return ValidationResult(
            ok=not errors,
            details={"bytes": len(data), "rows": len(rows), "columns": len(rows[0]) if rows else 0},
            errors=errors,
        )
