# Serval MVP — Test Report

Full test run covering unit tests, Help Desk Agent scenarios, Admin Agent compiler domains, architectural invariants, and bugs found.

---

## How to Run

```bash
cd serval_mvp
pip install -r requirements.txt
python seed_data.py          # one-time setup

# Unit tests (no API key needed)
python -m pytest tests/ -v   # if you add a tests/ folder
# or run the inline unit checks:
python -c "..."              # see Unit Tests section below

# Integration tests (requires ANTHROPIC_API_KEY in .env)
python cli.py helpdesk "..."
python cli.py admin create "..."
```

---

## Unit Tests

These run against the core layer directly — no API calls, no LLM.

### Executor

```bash
python -c "
import sys; sys.path.insert(0, '.')
from core import registry as reg, executor
reg.init_db()

r = executor.execute('password_reset', {'user_email': 'test@corp.com'})
assert r['status'] == 'ok'

r = executor.execute('password_reset', {})
assert r['status'] == 'error'

r = executor.execute('nonexistent_tool', {})
assert r['status'] == 'error'

from core.models import Tool
reg.register_tool(Tool(id='pending_test', name='Pending', description='test',
    input_schema={}, handler_path='workflows/fake/handler.py', status='pending'))
r = executor.execute('pending_test', {})
assert r['status'] == 'error' and 'not approved' in r['detail']

r = executor.execute('vpn_setup', {'user_email': 'test@corp.com', 'device_type': 'playstation'})
assert r['status'] == 'error'

r = executor.execute('employee_onboarding', {'name': 'John Doe', 'department': 'Engineering', 'start_date': '2026-06-01'})
assert r['status'] == 'ok' and 'checklist' in r
"
```

| Test | Expected | Result |
|------|----------|--------|
| `password_reset` with valid email | `status: ok` | PASS |
| `password_reset` with no inputs | `status: error` | PASS |
| Unknown tool ID | `status: error` | PASS |
| Tool with `status=pending` | `status: error`, "not approved" | PASS |
| `vpn_setup` with unsupported device type (`playstation`) | `status: error` | PASS |
| `employee_onboarding` happy path | `status: ok`, checklist present | PASS |

### Registry

```bash
python -c "
import sys; sys.path.insert(0, '.')
from core import registry as reg
reg.init_db()

ok = reg.approve_tool('does_not_exist')
assert not ok

approved = reg.list_tools(status='approved')
pending = reg.list_tools(status='pending')
all_tools = reg.list_tools()
assert len(approved) >= 4
assert len(all_tools) >= len(approved)

from core.models import AuditEvent
reg.log_audit_event(AuditEvent(agent='test', action='unit_test',
    tool_id='password_reset', user='tester@corp.com',
    inputs={'x': 1}, result={'status': 'ok'}))
log = reg.get_audit_log(5)
assert any(e.action == 'unit_test' for e in log)
"
```

| Test | Expected | Result |
|------|----------|--------|
| `approve_tool` with unknown ID | returns `False` | PASS |
| `list_tools(status='approved')` | only approved rows | PASS |
| `list_tools()` | all rows, count >= approved count | PASS |
| `log_audit_event` + `get_audit_log` | event appears in log | PASS |

### Architectural Invariant: Pending Tools Never Reach Help Desk Agent

```bash
python -c "
import sys; sys.path.insert(0, '.')
from core import registry as reg
reg.init_db()

tool = reg.get_tool('github_repo_provisioning')
assert tool.status == 'pending'

approved = reg.list_tools(status='approved')
approved_ids = {t.id for t in approved}
assert 'github_repo_provisioning' not in approved_ids
assert 'pending_test' not in approved_ids

# Simulate what helpdesk_agent.py does at request time
claude_tools = [{'name': t.id} for t in approved]
tool_names = [t['name'] for t in claude_tools]
assert 'github_repo_provisioning' not in tool_names
"
```

| Test | Expected | Result |
|------|----------|--------|
| `github_repo_provisioning` status | `pending` | PASS |
| Pending tool absent from approved list | not in approved | PASS |
| Pending tool not exposed to Help Desk Agent as callable | not in tool_names | PASS |

---

## Help Desk Agent — Integration Tests

All tests use `claude-sonnet-4-6`. Run with `ANTHROPIC_API_KEY` set.

### Happy Path: All Seed Tools

#### Password Reset

```bash
python cli.py helpdesk "I forgot my password and can't log in" --user alice@corp.com
```

Expected: `tool_executed: password_reset`, reset token returned, human-readable response.

```
Tool executed: password_reset
Result: {'status': 'ok', 'reset_token': 'DF9E5396378B', 'expires_in': '15 minutes', ...}
```

**Result: PASS**

---

#### VPN Setup (device type inferred from natural language)

```bash
python cli.py helpdesk "I need to set up VPN on my MacBook" --user bob@corp.com
```

Expected: Claude infers `device_type=mac` from "MacBook", calls `vpn_setup`.

```
Tool executed: vpn_setup
Result: {'status': 'ok', 'config_id': 'VPN-6B120101', 'device_type': 'mac', ...}
```

**Result: PASS** — correctly mapped "MacBook" → `mac` without being told.

---

#### Employee Onboarding (structured extraction)

```bash
python cli.py helpdesk "we need to onboard our new hire Maria Lopez, she starts June 1st in the Sales department" --user hr@corp.com
```

Expected: Claude extracts name, department, and start date from free-form text.

```
Tool executed: employee_onboarding
Result: {'status': 'ok', 'employee': 'Maria Lopez', 'department': 'Sales',
         'start_date': '2025-06-01', 'checklist': [...7 items...]}
```

**Result: PASS** — all three required fields extracted from unstructured input.

---

#### Software Access Request (optional field not required)

```bash
python cli.py helpdesk "can you help me get access to Notion for my project documentation?" --user carol@corp.com
```

Expected (after bug fix): tool called immediately without asking for `justification` (optional field). Agent infers a reasonable justification from context.

```
Tool executed: software_access_request
Result: {'status': 'ok', 'ticket_id': 'SW-C958EE', 'software': 'Notion',
         'justification': 'Needed for project documentation', ...}
```

**Result: PASS** (after fix — see Bug section below).

---

### Escalation Tests

#### Out-of-scope: travel booking

```bash
python cli.py helpdesk "Can you book me a flight to New York?"
```

Expected: exact escalation message, no tool called, audit event `action=escalated`.

```
No tool used (escalated or clarification needed)

Response: I don't have an approved workflow for that. I'll escalate this to a human support agent.
```

**Result: PASS**

---

#### Out-of-scope: physical procurement

```bash
python cli.py helpdesk "I want to order a standing desk for my home office" --user dave@corp.com
```

Expected: escalation. No tool should match procurement.

```
No tool used (escalated or clarification needed)

Response: I don't have an approved workflow for that. I'll escalate this to a human support agent.
```

**Result: PASS**

---

### Compiled Tools — End-to-End

These tests first compile a workflow with the Admin Agent, approve it, then use it via the Help Desk Agent.

#### Security Lockdown

```bash
python cli.py admin create "lock a user account immediately when suspicious login activity is detected"
python cli.py admin approve lock_user_account_suspicious_activity
python cli.py helpdesk "security alert: user john.doe@corp.com has had 15 failed login attempts from IP 185.220.101.47 in the last 5 minutes" --user soc@corp.com
```

Expected: Claude extracts `username`, `reason`, and `detected_ip` from the alert text. Calls compiled handler.

```
Tool executed: lock_user_account_suspicious_activity
Result: {
  'incident_id': 'INC-67502827',
  'locked_at': '2026-05-20T07:19:26Z',
  'oncall_engineer_paged': 'morgan.kim@company.com',
  'detected_ip': '185.220.101.47',
  ...
}
```

Response included: recommended next steps (investigate IP, review prior logins, coordinate password reset).

**Result: PASS** — compiled handler ran correctly, agent provided actionable follow-up.

---

#### Expense Report Approval

```bash
python cli.py admin create "route an expense report for manager approval when the total exceeds 500 dollars"
python cli.py admin approve expense_report_approval
python cli.py helpdesk "I need to submit an expense report for 750 dollars for the conference I attended last week. My name is Jane Smith, employee ID E-1042, the expenses were for registration and hotel." --user jane@corp.com
```

Expected: `expense_total` extracted as `750.0` (number type), report routed for approval.

```
Tool executed: expense_report_approval
Result: {
  'status': 'pending_approval',
  'report_id': 'EXP-85B94964',
  'expense_total': 750.0,
  'approval_due_by': '2026-05-23',
  'receipts_attached': False,
  ...
}
```

Response noted that no receipts were attached and warned this may cause delays.

**Result: PASS** — `number` type correctly extracted, optional `receipts_attached` inferred as `False`.

---

#### Slot Filling: Missing Required Fields

When required fields are absent, the agent asks for them before calling.

```bash
python cli.py helpdesk "I need to submit an expense report for 750 dollars for the conference" --user finance@corp.com
```

Expected: tool identified but not called. Agent asks for `employee_id`, `employee_name`, `expense_description`.

```
No tool used (escalated or clarification needed)

Response: I need a few more details:
1. Employee ID
2. Employee Name
3. Expense Description
```

**Result: PASS** — required fields enforced, optional fields not mentioned.

---

## Admin Agent Compiler — Integration Tests

### Domains Tested

| Description | Decision | Compiled ID | risk_level | requires_approval |
|---|---|---|---|---|
| "page the on-call engineer when a P1 incident is reported" | PROCEED | `p1_incident_oncall_page` | `high` | `false` |
| "provision a GitHub repository with branch protection rules" | PROCEED | `github_repo_provisioning` | `medium` | `true` |
| "lock a user account when suspicious login activity is detected" | PROCEED | `lock_user_account_suspicious_activity` | `high` | `false` |
| "route an expense report for manager approval when total exceeds $500" | PROCEED | `expense_report_approval` | `medium` | `true` |
| "escalate a support ticket to engineering when open 48h with no response" | PROCEED | `escalate_ticket_to_engineering` | `medium` | `true` |

All five generated correct `risk_level`, `requires_approval`, and role lists without domain-specific prompting. The compiler inferred these from the semantics of each workflow.

### Duplicate Detection

The compiler correctly blocked workflows that already exist:

| Description | Decision | Reason |
|---|---|---|
| "send a welcome Slack message to a new employee on their first day" | MERGE → `employee_onboarding` | Slack welcome is a step within onboarding, not a new category |
| "employees should be able to request access to Salesforce" | MERGE → `software_access_request` | Salesforce is a value for `software_name`, not a new tool type |

**Result: PASS** — duplicate detection prevents "slop automation" as designed.

### Generated Artifact Quality

Each compilation produces three files. Example from `lock_user_account_suspicious_activity`:

**`spec.yaml`** — parameters, types, roles, risk:
```yaml
id: lock_user_account_suspicious_activity
risk_level: high
parameters:
  - username (string, required)
  - reason (string, required)
  - detected_ip (string, optional)
  - notify_user (boolean, optional)
permissions:
  allowed_roles: [security_admin, it_admin, soc_analyst]
  requires_approval: false
```

**`handler.py`** — generated Python with production API stubs:
```python
def handler(inputs: dict) -> dict:
    # Validate required inputs
    # ...
    # In production: POST to identity provider (Okta/AD) to disable account
    # In production: POST /sessions/revoke to invalidate all active sessions
    return {
        'status': 'success',
        'incident_id': incident_id,
        'locked_at': timestamp,
        ...
    }
```

**`evals.jsonl`** — generated test cases (3–5 per workflow):
```json
{"description": "Happy path: valid inputs", "inputs": {...}, "expected_status": "success"}
{"description": "Missing required field: username", "inputs": {...}, "expected_status": "error"}
{"description": "Suspicious IP from known bad range", "inputs": {...}, "expected_status": "success"}
```

---

## Bug Found and Fixed

### Optional Field Blocking (fixed in `agents/helpdesk_agent.py`)

**Symptom:** `software_access_request` has `justification` as an optional field. The agent asked for it before calling, blocking the request from completing in one turn.

**Root cause:** System prompt said *"Collect all required parameters before calling"* without distinguishing required vs optional fields. Claude defaulted to asking for all parameters.

**Fix:** Clarified rule 3 and 4 in the system prompt:

```python
# Before
"3. Collect all required parameters from the user before calling a tool."
"4. Never call a tool with missing required fields — ask the user for them first."

# After
"3. Check the tool's JSON schema: fields listed under 'required' must be collected
    before calling. Optional fields (not in 'required') should be inferred from
    context or omitted — do NOT ask the user for optional fields."
"4. Never call a tool with missing REQUIRED fields — ask for those first.
    For optional fields, call immediately with what you have."
```

**Verification:** Re-ran the Notion access request. Agent called immediately, inferred a reasonable justification from context (`"Needed for project documentation"`).

---

## Known Limitation

**Shell `$` interpolation in PowerShell.** Dollar amounts like `$750` in CLI arguments are parsed as PowerShell variables (`$7` → empty string, leaving `50`). This only affects how values reach the agent — it is not a code defect.

**Workaround:** Write amounts as words (`"750 dollars"`) or use single quotes (`'$750'`) in PowerShell.

---

## Registry State After Full Test Run

```
7 approved: employee_onboarding, expense_report_approval,
            lock_user_account_suspicious_activity, p1_incident_oncall_page,
            password_reset, software_access_request, vpn_setup

3 pending:  escalate_ticket_to_engineering, github_repo_provisioning, pending_test
```

---

## Audit Log Coverage

Every Help Desk Agent action is logged with `agent`, `action`, `tool_id`, `user`, `inputs`, and `result.status`. Actions seen across the test run:

| action | meaning |
|---|---|
| `tool_executed` | tool was called and returned a result |
| `escalated` | no matching tool, routed to human |
| `responded` | agent asked for missing fields or clarified |
