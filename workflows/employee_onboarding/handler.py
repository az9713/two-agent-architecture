import uuid
import datetime


def handler(inputs: dict) -> dict:
    name = inputs.get("name")
    department = inputs.get("department")
    start_date = inputs.get("start_date")

    if not name:
        return {"status": "error", "detail": "name is required"}
    if not department:
        return {"status": "error", "detail": "department is required"}
    if not start_date:
        return {"status": "error", "detail": "start_date is required"}

    # In production: create accounts in Okta, Slack, Jira, GSuite; assign hardware; schedule orientation
    onboarding_id = f"ONB-{uuid.uuid4().hex[:6].upper()}"

    checklist = [
        "Okta account created",
        "Slack workspace invite sent",
        "Email account provisioned",
        f"{department} team channel added",
        "Laptop order placed",
        "Orientation scheduled",
        "Benefits enrollment link sent",
    ]

    return {
        "status": "ok",
        "onboarding_id": onboarding_id,
        "message": f"Onboarding initiated for {name} starting {start_date}.",
        "employee": name,
        "department": department,
        "start_date": start_date,
        "checklist": checklist,
        "coordinator_notified": True,
        "created_at": datetime.datetime.utcnow().isoformat(),
    }
