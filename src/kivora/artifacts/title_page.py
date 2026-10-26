from __future__ import annotations

import base64
import binascii
from typing import Any

from kivora.artifacts.types import Plan


def report_title_page(plan: Plan) -> dict[str, Any] | None:
    value = plan.meta.get("report_title_page")
    if not isinstance(value, dict) or value.get("enabled") is not True:
        return None
    return value


def title_page_image_bytes(value: dict[str, Any]) -> bytes | None:
    if value.get("mode") != "image":
        return None
    image_data = value.get("image_data")
    if not isinstance(image_data, str):
        raise ValueError("Title page image data is missing.")
    try:
        header, encoded = image_data.split(",", 1)
        if header not in {"data:image/png;base64", "data:image/jpeg;base64"}:
            raise ValueError("Title page must be a PNG or JPEG image.")
        result = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Title page image data is invalid.") from exc
    if not result or len(result) > 2_000_000:
        raise ValueError("Title page image must be 2 MB or smaller.")
    return result
