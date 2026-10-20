from __future__ import annotations

from fastapi import APIRouter, Depends, status

from kivora.ai.provider import PROVIDER_PRESETS
from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import (
    AITestResponse,
    APIKeyUpdate,
    ConfigOut,
    ConfigUpdate,
)
from kivora.services import settings as settings_service

router = APIRouter()


@router.get("/config", response_model=ConfigOut)
def read_config(context: AppContext = Depends(get_context)) -> ConfigOut:
    return settings_service.config_out(context)


@router.put("/config", response_model=ConfigOut)
def write_config(
    update: ConfigUpdate, context: AppContext = Depends(get_context)
) -> ConfigOut:
    return settings_service.update_config(context, update)


@router.put("/config/ai-key", response_model=ConfigOut)
def save_ai_key(
    payload: APIKeyUpdate, context: AppContext = Depends(get_context)
) -> ConfigOut:
    return settings_service.set_api_key(context, payload.api_key)


@router.delete("/config/ai-key", response_model=ConfigOut, status_code=status.HTTP_200_OK)
def remove_ai_key(context: AppContext = Depends(get_context)) -> ConfigOut:
    return settings_service.clear_api_key(context)


@router.get("/ai/providers")
def list_ai_providers() -> list[dict]:
    return [
        {
            "id": key,
            "label": value["label"],
            "base_url": value["base_url"],
            "model": value["model"],
            "requires_key": value["requires_key"],
        }
        for key, value in PROVIDER_PRESETS.items()
    ]


@router.post("/ai/test", response_model=AITestResponse)
def test_ai(context: AppContext = Depends(get_context)) -> AITestResponse:
    return settings_service.test_ai(context)
