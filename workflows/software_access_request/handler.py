import uuid
import datetime


def handler(inputs: dict) -> dict:
    user_email = inputs.get("user_email")
    software_name = inputs.get("software_name")
    justification = inputs.get("justification", "")

    if not user_email:
        return {"status": "error", "detail": "user_email is required"}
    if not software_name:
        return {"status": "error", "detail": "software_name is required"}

    # In production: create Jira ticket + notify IT + check license availability
    ticket_id = f"SW-{uuid.uuid4().hex[:6].upper()}"

    return {
        "status": "ok",
        "ticket_id": ticket_id,
        "message": f"Software access request submitted for {software_name}.",
        "requested_for": user_email,
        "software": software_name,
        "justification": justification,
        "estimated_fulfillment": "1-2 business days",
        "submitted_at": datetime.datetime.utcnow().isoformat(),
    }
