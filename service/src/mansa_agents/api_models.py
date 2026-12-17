"""The service's API shapes. The office app's TypeScript types are generated from these."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class RunOut(BaseModel):
    id: str
    agent: str
    task: str
    input_filename: str
    state: str
    plan: dict[str, Any] | None
    usage: dict[str, Any] | None
    error: str | None
    created_at: datetime
    updated_at: datetime


class Health(BaseModel):
    ok: bool


class ConversationOut(BaseModel):
    id: str
    agent: str
    stage: str
    busy: bool
    messages: list[dict[str, Any]]
    updated_at: datetime


class ActionIn(BaseModel):
    type: str
    accepted: list[str] = []
