
import uuid
import datetime
import random
import string

def handler(inputs: dict) -> dict:
    # Validate required inputs
    username = inputs.get("username")
    reason = inputs.get("reason")

    if not username:
        return {"status": "error", "detail": "Missing required parameter: 'username'."}
    if not reason:
        return {"status": "error", "detail": "Missing required parameter: 'reason'."}

    # Optional inputs
    detected_ip = inputs.get("detected_ip", "unknown")
    notify_user = inputs.get("notify_user", True)

    # Simulate locking the user account
    # In production: PATCH to Okta API /api/v1/users/{userId}/lifecycle/suspend
    # or POST to Active Directory via LDAP/Graph API to disable the account

    timestamp = datetime.datetime.utcnow().isoformat() + "Z"
    incident_id = "INC-" + "".join(random.choices(string.digits, k=8))
    lock_token = str(uuid.uuid4())

    # Simulate notification
    # In production: POST to SendGrid / SES to email the user's registered address
    notification_status = "sent" if notify_user else "skipped"

    # Simulate audit log entry
    # In production: POST to SIEM (e.g., Splunk, Sentinel) audit log endpoint
    audit_log = {
        "incident_id": incident_id,
        "action": "ACCOUNT_LOCKED",
        "target_user": username,
        "reason": reason,
        "detected_ip": detected_ip,
        "performed_at": timestamp,
        "lock_token": lock_token,
    }

    return {
        "status": "success",
        "message": f"Account '{username}' has been locked immediately due to suspicious activity.",
        "incident_id": incident_id,
        "lock_token": lock_token,
        "locked_at": timestamp,
        "detected_ip": detected_ip,
        "reason": reason,
        "user_notification": notification_status,
        "audit_log": audit_log,
    }
