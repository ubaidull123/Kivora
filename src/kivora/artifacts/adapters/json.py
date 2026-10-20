from __future__ import annotations

import json

from kivora.artifacts.render import plan_to_json_payload
from kivora.artifacts.types import Plan, ValidationResult


class JsonAdapter:
    format = "json"
    extension = ".json"
    mime = "application/json"
    label = "JSON"

    def generate(self, plan: Plan) -> bytes:
        payload = plan_to_json_payload(plan)
        return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            payload = json.loads(data)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return ValidationResult(ok=False, errors=[f"JSON did not parse: {exc}"])

        if not isinstance(payload, (dict, list)):
            errors.append("JSON root must be an object or array")

        return ValidationResult(
            ok=not errors,
            details={"bytes": len(data), "root": type(payload).__name__},
            errors=errors,
        )
