import uuid
import datetime


SUPPORTED_DEVICES = ["windows", "mac", "linux", "ios", "android"]


def handler(inputs: dict) -> dict:
    user_email = inputs.get("user_email")
    device_type = inputs.get("device_type", "").lower()

    if not user_email:
        return {"status": "error", "detail": "user_email is required"}
    if not device_type:
        return {"status": "error", "detail": "device_type is required"}
    if device_type not in SUPPORTED_DEVICES:
        return {
            "status": "error",
            "detail": f"Unsupported device type '{device_type}'. Supported: {', '.join(SUPPORTED_DEVICES)}",
        }

    # In production: provision VPN credentials via corporate VPN manager (e.g. Cisco, Tailscale)
    # and email setup instructions to user
    config_id = f"VPN-{uuid.uuid4().hex[:8].upper()}"

    return {
        "status": "ok",
        "config_id": config_id,
        "message": f"VPN configuration generated for {user_email} on {device_type}.",
        "download_link": f"https://vpn.corp.internal/configs/{config_id}",
        "instructions_sent_to": user_email,
        "device_type": device_type,
        "valid_for": "90 days",
        "provisioned_at": datetime.datetime.utcnow().isoformat(),
    }
