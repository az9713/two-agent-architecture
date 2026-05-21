
import uuid
import datetime
import json

APPROVAL_THRESHOLD = 500.00

def handler(inputs: dict) -> dict:
    # Validate required inputs
    required_fields = ["employee_id", "employee_name", "expense_total", "expense_description"]
    for field in required_fields:
        if field not in inputs or inputs[field] is None or inputs[field] == "":
            return {"status": "error", "detail": f"Missing required field: '{field}'."}

    employee_id = inputs["employee_id"]
    employee_name = inputs["employee_name"]
    expense_description = inputs["expense_description"]
    receipts_attached = inputs.get("receipts_attached", False)

    # Validate expense_total is a positive number
    try:
        expense_total = float(inputs["expense_total"])
        if expense_total < 0:
            return {"status": "error", "detail": "expense_total must be a non-negative number."}
    except (ValueError, TypeError):
        return {"status": "error", "detail": "expense_total must be a valid number."}

    # Check approval threshold
    if expense_total <= APPROVAL_THRESHOLD:
        return {
            "status": "skipped",
            "detail": f"Expense total ${expense_total:,.2f} does not exceed the ${APPROVAL_THRESHOLD:,.2f} threshold. No manager approval required.",
            "expense_total": expense_total,
            "threshold": APPROVAL_THRESHOLD
        }

    # Generate report and approval tracking artifacts
    report_id = f"EXP-{uuid.uuid4().hex[:8].upper()}"
    approval_token = f"APV-{uuid.uuid4().hex[:10].upper()}"
    submitted_at = datetime.datetime.utcnow().isoformat() + "Z"
    due_by = (datetime.datetime.utcnow() + datetime.timedelta(days=3)).strftime("%Y-%m-%d")

    # In production: POST to Concur/Workday Expense API to create report record,
    # then POST to approval workflow engine (e.g., ServiceNow, Jira Service Mgmt)
    # and send manager notification via email/Slack integration.

    return {
        "status": "pending_approval",
        "report_id": report_id,
        "approval_token": approval_token,
        "employee_id": employee_id,
        "employee_name": employee_name,
        "expense_total": expense_total,
        "expense_description": expense_description,
        "receipts_attached": receipts_attached,
        "submitted_at": submitted_at,
        "approval_due_by": due_by,
        "approver_role": "manager",
        "detail": (
            f"Expense report {report_id} for ${expense_total:,.2f} submitted by {employee_name} "
            f"and routed to their manager for approval. Decision required by {due_by}."
        )
    }
