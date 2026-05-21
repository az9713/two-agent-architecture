from __future__ import annotations
from typing import Literal, Any
from pydantic import BaseModel, Field
import datetime
import uuid


class Param(BaseModel):
    name: str
    type: str
    description: str
    required: bool = True


class Permissions(BaseModel):
    allowed_roles: list[str] = Field(default_factory=lambda: ["employee"])
    requires_approval: bool = False
    approver_role: str = "it_admin"


class WorkflowSpec(BaseModel):
    id: str
    name: str
    description: str
    risk_level: Literal["low", "medium", "high"]
    parameters: list[Param] = Field(default_factory=list)
    permissions: Permissions = Field(default_factory=Permissions)


class Tool(BaseModel):
    id: str
    name: str
    description: str
    input_schema: dict[str, Any]
    handler_path: str
    status: Literal["pending", "approved"] = "pending"
    created_at: str = Field(default_factory=lambda: datetime.datetime.utcnow().isoformat())


class AuditEvent(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    agent: str
    action: str
    tool_id: str | None = None
    user: str = "system"
    timestamp: str = Field(default_factory=lambda: datetime.datetime.utcnow().isoformat())
    inputs: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] = Field(default_factory=dict)


def build_json_schema(parameters: list[Param]) -> dict[str, Any]:
    """Convert a list of Params into a JSON Schema object for Claude tool definitions."""
    props = {}
    required = []
    for p in parameters:
        props[p.name] = {"type": p.type, "description": p.description}
        if p.required:
            required.append(p.name)
    return {"type": "object", "properties": props, "required": required}
