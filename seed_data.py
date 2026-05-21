"""Seed the registry with 4 pre-approved example tools."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from core import registry as reg
from core.models import Tool

TOOLS = [
    Tool(
        id="password_reset",
        name="Password Reset",
        description="Resets an employee's password and sends a reset link to their email.",
        input_schema={
            "type": "object",
            "properties": {
                "user_email": {"type": "string", "description": "Email address of the employee"}
            },
            "required": ["user_email"],
        },
        handler_path="workflows/password_reset/handler.py",
        status="approved",
    ),
    Tool(
        id="software_access_request",
        name="Software Access Request",
        description="Submits a request for an employee to gain access to a specific software tool.",
        input_schema={
            "type": "object",
            "properties": {
                "user_email": {"type": "string", "description": "Email of the employee requesting access"},
                "software_name": {"type": "string", "description": "Name of the software (e.g. Figma, Jira, Notion)"},
                "justification": {"type": "string", "description": "Brief reason why access is needed"},
            },
            "required": ["user_email", "software_name"],
        },
        handler_path="workflows/software_access_request/handler.py",
        status="approved",
    ),
    Tool(
        id="vpn_setup",
        name="VPN Setup",
        description="Provisions VPN access and sends configuration instructions to an employee's device.",
        input_schema={
            "type": "object",
            "properties": {
                "user_email": {"type": "string", "description": "Email of the employee"},
                "device_type": {
                    "type": "string",
                    "description": "Type of device: windows, mac, linux, ios, or android",
                },
            },
            "required": ["user_email", "device_type"],
        },
        handler_path="workflows/vpn_setup/handler.py",
        status="approved",
    ),
    Tool(
        id="employee_onboarding",
        name="Employee Onboarding",
        description="Initiates full onboarding for a new employee: accounts, hardware, orientation, and checklist.",
        input_schema={
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Full name of the new employee"},
                "department": {"type": "string", "description": "Department the employee is joining"},
                "start_date": {"type": "string", "description": "Start date in YYYY-MM-DD format"},
            },
            "required": ["name", "department", "start_date"],
        },
        handler_path="workflows/employee_onboarding/handler.py",
        status="approved",
    ),
]


if __name__ == "__main__":
    reg.init_db()
    for tool in TOOLS:
        reg.register_tool(tool)
        print(f"  [ok] seeded: {tool.id}")
    print(f"\nSeeded {len(TOOLS)} tools into registry.")
