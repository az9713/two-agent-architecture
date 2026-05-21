"""Help Desk Agent — the constrained runtime. Resolves employee requests using
only approved, pre-compiled tools from the registry. Cannot create or modify tools."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import anthropic
from core import registry as reg, executor
from core.models import AuditEvent

CLIENT = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """You are the Help Desk Agent for an enterprise service management platform.
Your job: resolve employee service requests by calling approved tools.

Rules you MUST follow:
1. You may ONLY call tools from the list provided. Never improvise or suggest workarounds.
2. If no tool matches the request, respond EXACTLY: "I don't have an approved workflow for that. I'll escalate this to a human support agent."
3. Check the tool's JSON schema: fields listed under "required" must be collected before calling. Optional fields (not in "required") should be inferred from context or omitted — do NOT ask the user for optional fields.
4. Never call a tool with missing REQUIRED fields — ask for those first. For optional fields, call immediately with what you have.
5. After a tool call, report the result clearly and concisely to the user.
6. You cannot create tools, modify tools, or access systems directly."""


def resolve_request(user: str, request: str) -> dict:
    """Resolve an employee request. Returns dict with response text and audit info."""
    approved_tools = reg.list_tools(status="approved")

    claude_tools = [
        {
            "name": t.id,
            "description": t.description,
            "input_schema": t.input_schema,
        }
        for t in approved_tools
    ]

    messages = [{"role": "user", "content": f"Employee ({user}): {request}"}]

    resp = CLIENT.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        tools=claude_tools if claude_tools else [],
        messages=messages,
    )

    # Handle tool call
    tool_use_block = next((b for b in resp.content if b.type == "tool_use"), None)

    if tool_use_block:
        tool_id = tool_use_block.name
        tool_inputs = tool_use_block.input

        result = executor.execute(tool_id, tool_inputs)

        reg.log_audit_event(AuditEvent(
            agent="helpdesk",
            action="tool_executed",
            tool_id=tool_id,
            user=user,
            inputs=tool_inputs,
            result=result,
        ))

        # Let Claude formulate the final response to the user
        messages.append({"role": "assistant", "content": resp.content})
        messages.append({
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": tool_use_block.id, "content": str(result)}],
        })

        final = CLIENT.messages.create(
            model=MODEL,
            max_tokens=512,
            system=SYSTEM_PROMPT,
            tools=claude_tools,
            messages=messages,
        )
        response_text = next(b.text for b in final.content if b.type == "text")
        return {"response": response_text, "tool_used": tool_id, "result": result}

    # No tool call — escalation or clarification
    response_text = next((b.text for b in resp.content if b.type == "text"), "")
    escalated = "escalate" in response_text.lower() or "don't have an approved" in response_text.lower()

    reg.log_audit_event(AuditEvent(
        agent="helpdesk",
        action="escalated" if escalated else "responded",
        tool_id=None,
        user=user,
        inputs={"request": request},
        result={"response": response_text},
    ))

    return {"response": response_text, "tool_used": None, "result": None}
