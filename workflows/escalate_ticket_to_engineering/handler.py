
import uuid
import json
from datetime import datetime, timezone

def handler(inputs: dict) -> dict:
    # --- Validate required inputs ---
    required = ["ticket_id", "ticket_summary", "opened_at", "reporter_email"]
    for field in required:
        if not inputs.get(field):
            return {"status": "error", "detail": f"Missing required field: '{field}'"}

    ticket_id     = inputs["ticket_id"]
    ticket_summary = inputs["ticket_summary"]
    opened_at_raw = inputs["opened_at"]
    reporter_email = inputs["reporter_email"]
    priority       = inputs.get("priority", "medium")

    # --- Parse and validate opened_at timestamp ---
    try:
        opened_at = datetime.fromisoformat(opened_at_raw.replace("Z", "+00:00"))
    except ValueError:
        return {"status": "error", "detail": f"Invalid 'opened_at' format. Expected ISO 8601, got: '{opened_at_raw}'"}

    # --- Check 48-hour threshold ---
    now = datetime.now(timezone.utc)
    age_hours = (now - opened_at).total_seconds() / 3600

    if age_hours < 48:
        return {
            "status": "rejected",
            "detail": f"Ticket '{ticket_id}' has only been open for {age_hours:.1f} hours. Escalation requires > 48 hours with no response.",
            "age_hours": round(age_hours, 2)
        }

    # --- Simulate escalation ---
    # In production: PATCH ticket in Zendesk/Jira API to set escalation flag,
    #   POST to engineering Slack channel via Slack API,
    #   and create a linked engineering task via Jira/Linear API.

    escalation_id   = f"ESC-{uuid.uuid4().hex[:8].upper()}"
    eng_ticket_ref  = f"ENG-{uuid.uuid4().hex[:6].upper()}"
    escalated_at    = now.isoformat()

    result = {
        "status": "success",
        "escalation_id": escalation_id,
        "engineering_ticket_ref": eng_ticket_ref,
        "original_ticket_id": ticket_id,
        "ticket_summary": ticket_summary,
        "reporter_email": reporter_email,
        "priority": priority,
        "age_hours": round(age_hours, 2),
        "escalated_at": escalated_at,
        "notifications_sent": [
            f"engineering-escalations@company.com",
            f"slack:#eng-support-escalations",
            reporter_email
        ],
        "message": (
            f"Ticket '{ticket_id}' has been escalated to Engineering after {age_hours:.1f} hours open. "
            f"Engineering tracking ref: {eng_ticket_ref}. "
            f"Reporter '{reporter_email}' has been notified."
        )
    }

    return result
