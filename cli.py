"""Serval MVP — CLI entry point."""
import sys
import os
from pathlib import Path

# Force UTF-8 output on Windows so emoji in LLM responses don't crash
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Load .env if present
env_file = Path(__file__).parent / ".env"
if env_file.exists():
    for line in env_file.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

import typer
from rich.console import Console
from rich.table import Table
from rich import print as rprint

sys.path.insert(0, str(Path(__file__).parent))
from core import registry as reg

app = typer.Typer(help="Serval MVP — two-agent enterprise automation platform")
admin_app = typer.Typer(help="Admin Agent commands")
app.add_typer(admin_app, name="admin")

console = Console(highlight=False)


@admin_app.command("create")
def admin_create(description: str = typer.Argument(..., help="Natural language workflow description")):
    """Compile a new workflow from natural language."""
    from agents.admin_agent import create_workflow

    reg.init_db()
    console.print(f"\n[bold cyan]Admin Agent[/bold cyan] compiling: [italic]\"{description}\"[/italic]\n")

    with console.status("[cyan]Pass 1: Checking for duplicate workflows...[/cyan]"):
        from agents.admin_agent import check_duplicate
        decision = check_duplicate(description)

    if not decision.upper().startswith("PROCEED"):
        rprint(f"[yellow]Duplicate detected:[/yellow] {decision}")
        raise typer.Exit()

    rprint(f"[green]Pass 1:[/green] {decision}")

    with console.status("[cyan]Pass 2: Compiling workflow (spec + handler.py + evals)...[/cyan]"):
        workflow_id, _ = create_workflow(description)

    if not workflow_id:  # pragma: no cover
        rprint("[red]Compilation failed.[/red]")
        raise typer.Exit(1)

    workflow_dir = Path(__file__).parent / "workflows" / workflow_id
    spec_text = (workflow_dir / "spec.yaml").read_text(encoding="utf-8")

    rprint(f"\n[green]Compiled:[/green] [bold]{workflow_id}[/bold] [dim](status: pending)[/dim]")
    rprint(f"\n[bold]spec.yaml:[/bold]")
    console.print(spec_text, markup=False)
    rprint(f"\n[bold]handler.py:[/bold] [dim]{workflow_dir / 'handler.py'}[/dim]")
    rprint(f"[bold]evals.jsonl:[/bold] [dim]{workflow_dir / 'evals.jsonl'}[/dim]")
    rprint(f"\n[dim]Run:[/dim] [bold]python cli.py admin approve {workflow_id}[/bold]")


@admin_app.command("list")
def admin_list():
    """List all workflows in the registry."""
    reg.init_db()
    tools = reg.list_tools()
    if not tools:
        rprint("[dim]No workflows registered yet.[/dim]")
        return

    table = Table(title="Workflow Registry", show_lines=True)
    table.add_column("ID", style="cyan")
    table.add_column("Name")
    table.add_column("Status")
    table.add_column("Risk")
    table.add_column("Description")

    for t in tools:
        status_style = "green" if t.status == "approved" else "yellow"
        # Read risk_level from spec.yaml if available
        spec_path = Path(__file__).parent / "workflows" / t.id / "spec.yaml"
        risk = "-"
        if spec_path.exists():
            import yaml
            spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
            risk = spec.get("risk_level", "-")
        table.add_row(t.id, t.name, f"[{status_style}]{t.status}[/{status_style}]", risk, t.description[:60])

    console.print(table)


@admin_app.command("approve")
def admin_approve(workflow_id: str = typer.Argument(..., help="Workflow ID to approve")):
    """Approve a pending workflow, making it available to the Help Desk Agent."""
    reg.init_db()
    ok = reg.approve_tool(workflow_id)
    if ok:
        rprint(f"[green]Approved:[/green] [bold]{workflow_id}[/bold] is now available to the Help Desk Agent.")
    else:
        rprint(f"[red]Not found:[/red] No workflow with id '{workflow_id}'.")
        raise typer.Exit(1)


@app.command("helpdesk")
def helpdesk(
    request: str = typer.Argument(..., help="Employee's service request in natural language"),
    user: str = typer.Option("employee@corp.com", "--user", help="Employee email"),
):
    """Help Desk Agent: resolve an employee request using approved tools."""
    from agents.helpdesk_agent import resolve_request

    reg.init_db()
    console.print(f"\n[bold magenta]Help Desk Agent[/bold magenta]")
    console.print(f"[dim]User:[/dim] {user}")
    console.print(f"[dim]Request:[/dim] {request}\n")

    with console.status("[magenta]Resolving request...[/magenta]"):
        outcome = resolve_request(user, request)

    if outcome["tool_used"]:
        rprint(f"[green]Tool executed:[/green] [bold]{outcome['tool_used']}[/bold]")
        rprint(f"[green]Result:[/green] {outcome['result']}\n")
    else:
        rprint("[yellow]No tool used (escalated or clarification needed)[/yellow]\n")

    console.print("[bold]Response to employee:[/bold]")
    console.print(outcome["response"], markup=False)


@app.command("audit")
def audit(n: int = typer.Option(20, "--n", help="Number of recent events to show")):
    """Show the audit log."""
    reg.init_db()
    events = reg.get_audit_log(n)
    if not events:
        rprint("[dim]No audit events yet.[/dim]")
        return

    table = Table(title=f"Audit Log (last {n})", show_lines=True)
    table.add_column("ID", style="dim")
    table.add_column("Timestamp", style="dim")
    table.add_column("Agent")
    table.add_column("Action")
    table.add_column("Tool")
    table.add_column("User")
    table.add_column("Status")

    for e in events:
        status = e.result.get("status", "-") if e.result else "-"
        status_style = "green" if status == "ok" else ("yellow" if status == "-" else "red")
        table.add_row(
            e.id, e.timestamp[:19], e.agent, e.action,
            e.tool_id or "-", e.user,
            f"[{status_style}]{status}[/{status_style}]"
        )

    console.print(table)


if __name__ == "__main__":
    app()
