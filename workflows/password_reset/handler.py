import uuid
import datetime
import random
import string


def handler(inputs: dict) -> dict:
    user_email = inputs.get("user_email")
    if not user_email:
        return {"status": "error", "detail": "user_email is required"}

    # In production: call identity provider (Okta/Azure AD) to force password reset
    # and send reset link to user's recovery email
    temp_suffix = "".join(random.choices(string.ascii_letters + string.digits, k=8))
    reset_token = uuid.uuid4().hex[:12].upper()

    return {
        "status": "ok",
        "message": f"Password reset initiated for {user_email}.",
        "reset_token": reset_token,
        "expires_in": "15 minutes",
        "sent_to": user_email,
        "timestamp": datetime.datetime.utcnow().isoformat(),
    }
