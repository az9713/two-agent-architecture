import uuid
import datetime
import random
import string

def handler(inputs: dict) -> dict:
    # --- Validate required inputs ---
    repo_name = inputs.get("repo_name")
    org_name = inputs.get("org_name")
    if not repo_name:
        return {"status": "error", "detail": "Missing required parameter: repo_name"}
    if not org_name:
        return {"status": "error", "detail": "Missing required parameter: org_name"}

    # Optional inputs with defaults
    description = inputs.get("description", "")
    team_slug = inputs.get("team_slug", None)
    visibility = inputs.get("visibility", "private")
    if visibility not in ("private", "public"):
        return {"status": "error", "detail": "Parameter 'visibility' must be 'private' or 'public'"}

    # Simulate repo creation
    # In production: POST https://api.github.com/orgs/{org}/repos  (GitHub REST API v3)
    repo_id = random.randint(100_000_000, 999_999_999)
    timestamp = datetime.datetime.utcnow().isoformat() + "Z"
    repo_url = f"https://github.com/{org_name}/{repo_name}"
    default_branch = "main"

    # Simulate branch protection on 'main'
    # In production: PUT https://api.github.com/repos/{org}/{repo}/branches/main/protection
    protection_rules = {
        "required_status_checks": {
            "strict": True,
            "contexts": ["ci/tests", "ci/lint"]
        },
        "enforce_admins": True,
        "required_pull_request_reviews": {
            "required_approving_review_count": 1,
            "dismiss_stale_reviews": True,
            "require_code_owner_reviews": True
        },
        "restrictions": None,
        "allow_force_pushes": False,
        "allow_deletions": False
    }

    # Simulate team access grant (if team_slug provided)
    # In production: PUT https://api.github.com/orgs/{org}/teams/{team_slug}/repos/{org}/{repo}
    team_access = None
    if team_slug:
        team_access = {
            "team": team_slug,
            "permission": "push",
            "status": "granted"
        }

    provision_id = str(uuid.uuid4())

    return {
        "status": "success",
        "provision_id": provision_id,
        "timestamp": timestamp,
        "repository": {
            "id": repo_id,
            "name": repo_name,
            "full_name": f"{org_name}/{repo_name}",
            "url": repo_url,
            "visibility": visibility,
            "description": description,
            "default_branch": default_branch
        },
        "branch_protection": {
            "branch": default_branch,
            "rules_applied": protection_rules
        },
        "team_access": team_access,
        "message": (
            f"Repository '{org_name}/{repo_name}' successfully created and "
            f"branch protection rules applied to '{default_branch}'."
        )
    }
