import os

import click
from rich.console import Console

from mlvc.exceptions import DatabaseError, ProjectNotFoundError, VersionNotFoundError

console = Console()


@click.command()
@click.argument("target_version")
@click.option("--reason", "-r", required=True, help="Why are you rolling back?")
@click.option("--project", envvar="MLVC_PROJECT", default=None)
@click.option("--from-version", default="latest", help="Version being replaced (default: latest)")
@click.option("--author", default=None)
def rollback(target_version, reason, project, from_version, author) -> None:
    """Roll back to a previous model version. Records audit trail."""
    project = project or _detect_project()
    if not project:
        console.print("[red]No project.[/red] Use --project or run mlvc init.")
        raise SystemExit(1)

    try:
        from mlvc.core.rollback_manager import RollbackManager

        manager = RollbackManager.from_config()
        result = manager.rollback(
            project_name=project,
            target_version_identifier=target_version,
            reason=reason,
            performed_by=author or os.environ.get("USER", "unknown"),
            current_version_identifier=from_version,
        )

        frm = result["from_version"]
        to = result["to_version"]
        console.print(f"\n[green]✓ Rollback recorded[/green]")
        console.print(f"  From : v{frm.version_number} ({frm.artifact_hash[:8]})")
        console.print(f"  To   : v{to.version_number} ({to.artifact_hash[:8]})")
        console.print(f"  Reason: {reason}")
        console.print(f"\n  Artifact URI for deployment:")
        console.print(f"  [bold]{to.artifact_uri}[/bold]")
        console.print("\n[dim]Note: mlvc does not redeploy the model. Use the URI above in your deployment pipeline.[/dim]")

    except (ProjectNotFoundError, VersionNotFoundError) as e:
        console.print(f"[red]{e}[/red]")
        raise SystemExit(1)
    except DatabaseError as e:
        console.print(f"[red]Database error:[/red] {e}")
        raise SystemExit(1)


def _detect_project() -> str | None:
    import json
    from pathlib import Path
    config = Path(".mlvc") / "config.json"
    if config.exists():
        return json.loads(config.read_text()).get("project")
    return None
