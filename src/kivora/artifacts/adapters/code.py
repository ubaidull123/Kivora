from __future__ import annotations

import ast

import esprima
import sqlparse

from kivora.artifacts.types import Plan, ValidationResult, code_sample

SQL_ALLOWED = {
    "SELECT",
    "INSERT",
    "UPDATE",
    "DELETE",
    "CREATE",
    "DROP",
    "ALTER",
    "WITH",
}


class CodeAdapter:
    def __init__(self, format_name: str, label: str, mime: str, extension: str) -> None:
        self.format = format_name
        self.label = label
        self.mime = mime
        self.extension = extension

    def generate(self, plan: Plan) -> bytes:
        code = plan.meta.get("code")
        if not isinstance(code, str) or not code.strip():
            code = code_sample(
                self.format,
                plan.title or "Kivora sample",
                str(plan.meta.get("prompt") or "Generated locally by Kivora."),
            )
        return code.encode("utf-8")

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            code = data.decode("utf-8")
        except UnicodeDecodeError:
            return ValidationResult(ok=False, errors=["Source is not valid UTF-8"])

        if not code.strip():
            errors.append("Source file is empty")

        if self.format == "py":
            try:
                ast.parse(code)
            except SyntaxError as exc:
                errors.append(f"Python syntax error on line {exc.lineno}: {exc.msg}")
        elif self.format == "js":
            try:
                esprima.parseScript(code)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"JavaScript parse error: {exc}")
        elif self.format == "ts":
            if not _balanced(code):
                errors.append("TypeScript source has unbalanced delimiters")
        elif self.format == "sql":
            statements = [statement for statement in sqlparse.parse(code) if str(statement).strip()]
            if not statements:
                errors.append("SQL file has no statements")
            for index, statement in enumerate(statements, start=1):
                kind = statement.get_type().upper()
                if kind not in SQL_ALLOWED:
                    errors.append(
                        f"SQL statement {index} has a disallowed type: {kind}"
                    )
            if ";" not in code:
                errors.append("SQL statements must end with a semicolon")

        return ValidationResult(
            ok=not errors,
            details={
                "bytes": len(data),
                "lines": code.count("\n") + 1,
                "language": self.format,
            },
            errors=errors,
        )


def _balanced(source: str) -> bool:
    pairs = {"(": ")", "[": "]", "{": "}"}
    closing = {value: key for key, value in pairs.items()}
    stack: list[str] = []
    index = 0
    while index < len(source):
        char = source[index]
        if char in {"'", '"', "`"}:
            quote = char
            index += 1
            while index < len(source):
                if source[index] == "\\":
                    index += 2
                    continue
                if source[index] == quote:
                    break
                index += 1
        elif source.startswith("//", index):
            index = source.find("\n", index)
            if index == -1:
                return not stack
        elif source.startswith("/*", index):
            end = source.find("*/", index + 2)
            if end == -1:
                return False
            index = end + 1
        elif char in pairs:
            stack.append(char)
        elif char in closing:
            if not stack or stack[-1] != closing[char]:
                return False
            stack.pop()
        index += 1
    return not stack


class PythonAdapter(CodeAdapter):
    def __init__(self) -> None:
        super().__init__("py", "Python", "text/x-python", ".py")


class JavaScriptAdapter(CodeAdapter):
    def __init__(self) -> None:
        super().__init__("js", "JavaScript", "application/javascript", ".js")


class TypeScriptAdapter(CodeAdapter):
    def __init__(self) -> None:
        super().__init__("ts", "TypeScript", "application/typescript", ".ts")


class SqlAdapter(CodeAdapter):
    def __init__(self) -> None:
        super().__init__("sql", "SQL", "application/sql", ".sql")
