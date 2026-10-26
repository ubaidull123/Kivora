from __future__ import annotations

import io
import re
import zipfile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from kivora.artifacts.types import Plan, Sheet, ValidationResult

# openpyxl hardcodes "Microsoft Excel Compatible / Openpyxl <version>" in
# docProps/app.xml and offers no API to change it, so the saved archive is
# rewritten with the library name and version dropped.
APPLICATION = "Microsoft Excel Compatible"
APPLICATION_ELEMENT = re.compile(rb"(<Application>)[^<]*(</Application>)")


def _neutralize_application(data: bytes) -> bytes:
    """Replace the generator stamp in docProps/app.xml, preserving the archive."""
    buffer = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(data)) as source,
        zipfile.ZipFile(buffer, "w") as target,
    ):
        for info in source.infolist():
            payload = source.read(info.filename)
            if info.filename == "docProps/app.xml":
                payload = APPLICATION_ELEMENT.sub(
                    rb"\g<1>" + APPLICATION.encode() + rb"\g<2>", payload
                )
            copy = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            copy.compress_type = info.compress_type
            copy.create_system = info.create_system
            copy.external_attr = info.external_attr
            target.writestr(copy, payload)
    return buffer.getvalue()


def _safe_cell(value: object) -> object:
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    # Preserve genuine Excel formulas
    if text.startswith("=") and len(text) > 2:
        return text
    # Guard against CSV/formula injection on non-formulas
    if text.startswith(("+", "-", "@")):
        try:
            if "." in text:
                return float(text)
            return int(text)
        except ValueError:
            return "'" + text
    return text


class XlsxAdapter:
    format = "xlsx"
    extension = ".xlsx"
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    label = "Excel workbook"

    def generate(self, plan: Plan) -> bytes:
        workbook = Workbook()
        sheets = plan.sheets or self._fallback_sheets(plan)
        for index, sheet_data in enumerate(sheets):
            if index == 0:
                worksheet = workbook.active or workbook.create_sheet()
            else:
                worksheet = workbook.create_sheet()
            worksheet.title = self._unique_title(workbook, sheet_data, index)
            self._write_sheet(worksheet, sheet_data)
        workbook.properties.title = plan.title or "Untitled"
        workbook.properties.creator = ""

        buffer = io.BytesIO()
        workbook.save(buffer)
        return _neutralize_application(buffer.getvalue())

    @staticmethod
    def _fallback_sheets(plan: Plan) -> list[Sheet]:
        for block in plan.blocks:
            if block.type == "table" and block.rows:
                return [
                    Sheet(
                        name="Sheet1",
                        header=[str(cell) for cell in block.rows[0]],
                        rows=[
                            [str(cell) for cell in row]
                            for row in block.rows[1:]
                        ],
                    )
                ]
        return [
            Sheet(
                name="Overview",
                header=["Item", "Value"],
                rows=[["Title", plan.title], ["Format", plan.format]],
            )
        ]

    @staticmethod
    def _unique_title(workbook: Workbook, sheet: Sheet, index: int) -> str:
        base = re.sub(r"[\\/*?:\[\]]", "-", sheet.name or f"Sheet{index + 1}").strip()
        base = (base or f"Sheet{index + 1}")[:31]
        title = base
        counter = 2
        while title in workbook.sheetnames:
            suffix = f" {counter}"
            title = f"{base[: 31 - len(suffix)]}{suffix}"
            counter += 1
        return title

    @staticmethod
    def _write_sheet(worksheet, sheet: Sheet) -> None:  # noqa: ANN001
        rows = sheet.rows or []
        width = max(
            [len(sheet.header or [])]
            + [len(row) for row in rows]
            + [1]
        )
        header = [str(cell) for cell in (sheet.header or [])]
        header += [f"Column {index + 1}" for index in range(len(header), width)]
        worksheet.append([_safe_cell(cell) for cell in header])

        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill("solid", fgColor="4F46E5")
        for cell in worksheet[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(vertical="center")

        for row in rows:
            normalized = [_safe_cell(cell) for cell in row]
            normalized += [""] * (width - len(normalized))
            worksheet.append(normalized)

        for index in range(1, width + 1):
            longest = max(
                [len(str(worksheet.cell(row=1, column=index).value or ""))]
                + [
                    len(str(worksheet.cell(row=row, column=index).value or ""))
                    for row in range(2, worksheet.max_row + 1)
                ]
            )
            worksheet.column_dimensions[get_column_letter(index)].width = min(
                max(longest + 2, 10), 40
            )
        worksheet.freeze_panes = "A2"

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            workbook = load_workbook(io.BytesIO(data), read_only=True)
        except Exception as exc:  # noqa: BLE001
            return ValidationResult(ok=False, errors=[f"XLSX did not open: {exc}"])

        sheets = workbook.sheetnames
        formulas_count = 0
        numeric_count = 0
        if not sheets:
            errors.append("XLSX has no sheets")
        else:
            first = workbook[sheets[0]]
            if first.max_row < 1:
                errors.append("XLSX first sheet is empty")
            for sheet_name in sheets:
                ws = workbook[sheet_name]
                for row in ws.iter_rows(values_only=True):
                    for val in row:
                        if isinstance(val, (int, float)):
                            numeric_count += 1
                        elif isinstance(val, str) and val.startswith("="):
                            formulas_count += 1

        return ValidationResult(
            ok=not errors,
            details={
                "bytes": len(data),
                "sheets": len(sheets),
                "sheet_names": sheets,
                "formulas_count": formulas_count,
                "numeric_count": numeric_count,
            },
            errors=errors,
        )
