from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from kivora.artifacts.types import Block


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    checks: dict[str, str]


class AIConfigOut(BaseModel):
    enabled: bool
    provider: str
    base_url: str
    model: str
    temperature: float
    max_tokens: int
    has_api_key: bool
    key_hint: str | None = None


class ConfigOut(BaseModel):
    profile_name: str
    timezone: str
    theme: str
    locale: str
    ai: AIConfigOut
    keyring_available: bool
    data_dir: str


class AIConfigUpdate(BaseModel):
    enabled: bool = False
    provider: str = "openai"
    base_url: str = ""
    model: str = ""
    temperature: float = 0.2
    max_tokens: int = 2048


class ConfigUpdate(BaseModel):
    profile_name: str | None = None
    timezone: str | None = None
    theme: str | None = None
    locale: str | None = None
    ai: AIConfigUpdate | None = None


class APIKeyUpdate(BaseModel):
    api_key: str = Field(min_length=1, max_length=500)


class AITestRequest(BaseModel):
    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    api_key: str | None = Field(default=None, max_length=500)


class AITestResponse(BaseModel):
    ok: bool
    message: str
    latency_ms: int = 0
    model: str = ""
    suggested_provider: str | None = None


class CreateArtifactRequest(BaseModel):
    title: str = Field(default="Untitled", max_length=200)
    format: str = "docx"
    prompt: str = Field(default="", max_length=20_000)
    blocks: list[Block] = Field(default_factory=list)
    source_note_id: str | None = None
    source_assignment_id: str | None = None
    options: dict = Field(default_factory=dict)


class ArtifactOut(BaseModel):
    id: str
    title: str
    format: str
    mime: str
    size_bytes: int
    status: str
    created_at: datetime
    download_url: str
    validation: dict


class FormatOut(BaseModel):
    format: str
    label: str
    extension: str
    mime: str
    preview: str


class DiagnosticsOut(BaseModel):
    data_dir: str
    database_bytes: int
    artifacts_bytes: int
    disk_free_bytes: int
    keyring_available: bool
    version: str
