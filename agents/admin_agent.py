"""Admin Agent — the compiler. Converts natural language workflow descriptions into
spec.yaml + handler.py artifacts. Two-pass: duplicate check, then codegen."""
import json
import os
import sys
from pathlib import Path
import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))

import anthropic
from core import registry as reg
from core.models import Tool, WorkflowSpec, Param, Permissions, build_json_schema

CLIENT = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
MODEL = "claude-sonnet-4-6"

COMPILE_TOOL_SCHEMA = {
    "name": "compile_workflow",
    "description": "Output the compiled workflow artifacts as structured data.",
    "input_schema": {
        "type": "object",
        "properties": {
            "spec": {
                "type": "object",
                "description": "The WorkflowSpec",
                "properties": {
                    "id": {"type": "string", "description": "snake_case slug, e.g. salesforce_access_request"},
                    "name": {"type": "string"},
                    "description": {"type": "string", "description": "One sentence. Used as the tool description for the Help Desk Agent."},
                    "risk_level": {"type": "string", "enum": ["low", "medium", "high"]},
                    "parameters": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "type": {"type": "string"},
                                "description": {"type": "string"},
                                "required": {"type": "boolean"},
                            },
                            "required": ["name", "type", "description", "required"],
                        },
                    },
                    "permissions": {
                        "type": "object",
                        "properties": {
                            "allowed_roles": {"type": "array", "items": {"type": "string"}},
                            "requires_approval": {"type": "boolean"},
                            "approver_role": {"type": "string"},
                        },
                        "required": ["allowed_roles", "requires_approval", "approver_role"],
                    },
                },
                "required": ["id", "name", "description", "risk_level", "parameters", "permissions"],
            },
            "handler_code": {
                "type": "string",
                "description": "Complete Python source for handler.py. Must define: def handler(inputs: dict) -> dict. Use only stdlib. Simulate the action realistically. Return dict with 'status' key.",
            },
            "evals": {
                "type": "array",
                "description": "3-5 test cases",
                "items": {
                    "type": "object",
                    "properties": {
                        "description": {"type": "string"},
                        "inputs": {"type": "object"},
                        "expected_status": {"type": "string"},
                    },
                    "required": ["description", "inputs", "expected_status"],
                },
            },
        },
        "required": ["spec", "handler_code", "evals"],
    },
}

PASS_1_SYSTEM = """You are the Admin Agent for an enterprise service management platform.
Your job is to prevent "slop automation" — workflows that duplicate existing ones.
Be decisive. If it's genuinely new, say PROCEED."""

PASS_2_SYSTEM = """You are the Admin Agent compiler for an enterprise service management platform.
Your role: compile natural language workflow requests into deployable artifacts.

Rules for handler_code:
- Pure Python, stdlib only (os, json, datetime, uuid, random, string)
- Define exactly: def handler(inputs: dict) -> dict
- Validate required inputs at the top, return {"status": "error", "detail": "..."} if missing
- Simulate the action realistically with plausible IDs, timestamps, confirmation messages
- Add a comment explaining what a real implementation would call (e.g. "# In production: POST to Okta API")
- Under 70 lines

Always call the compile_workflow tool with your output."""


def check_duplicate(description: str) -> str:
    """Pass 1: Check if this workflow already exists. Returns PROCEED, MERGE, or DUPLICATE."""
    existing = reg.list_tools()
    if not existing:
        return "PROCEED"

    tool_list = "\n".join(f"- {t.id}: {t.description}" for t in existing)
    prompt = f"""Existing workflows in registry:
{tool_list}

New workflow request:
"{description}"

Respond with exactly one of:
- PROCEED: <brief reason it's genuinely new>
- MERGE: recommend merging with <existing_id> because <reason>
- DUPLICATE: already exists as <existing_id>"""

    resp = CLIENT.messages.create(
        model=MODEL,
        max_tokens=256,
        system=PASS_1_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text.strip()


def compile_workflow(description: str) -> tuple[dict, str, list]:
    """Pass 2: Generate spec, handler code, and evals via structured tool call."""
    prompt = f"""Compile this workflow request into deployable artifacts:

"{description}"

Call the compile_workflow tool with spec, handler_code, and evals."""

    resp = CLIENT.messages.create(
        model=MODEL,
        max_tokens=4096,
        system=PASS_2_SYSTEM,
        tools=[COMPILE_TOOL_SCHEMA],
        tool_choice={"type": "tool", "name": "compile_workflow"},
        messages=[{"role": "user", "content": prompt}],
    )

    tool_use = next(b for b in resp.content if b.type == "tool_use")
    data = tool_use.input
    return data["spec"], data["handler_code"], data["evals"]


def create_workflow(description: str) -> str | None:
    """Orchestrate Pass 2 only (compile + write + register). Caller must run check_duplicate first."""
    # Pass 2: compile
    spec_data, handler_code, evals = compile_workflow(description)
    workflow_id = spec_data["id"]

    # Write artifacts
    workflow_dir = Path(__file__).parent.parent / "workflows" / workflow_id
    workflow_dir.mkdir(parents=True, exist_ok=True)

    (workflow_dir / "spec.yaml").write_text(yaml.dump(spec_data, sort_keys=False), encoding="utf-8")
    (workflow_dir / "handler.py").write_text(handler_code, encoding="utf-8")

    evals_path = workflow_dir / "evals.jsonl"
    with evals_path.open("w", encoding="utf-8") as f:
        for ev in evals:
            f.write(json.dumps(ev) + "\n")

    # Build JSON schema from parameters for Claude tool definitions
    params = [Param(**p) for p in spec_data["parameters"]]
    input_schema = build_json_schema(params)

    tool = Tool(
        id=workflow_id,
        name=spec_data["name"],
        description=spec_data["description"],
        input_schema=input_schema,
        handler_path=f"workflows/{workflow_id}/handler.py",
        status="pending",
    )
    reg.register_tool(tool)

    return workflow_id, "PROCEED"
