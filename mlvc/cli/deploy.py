import os

import click
from rich.console import Console

from mlvc.exceptions import DatabaseError, ProjectNotFoundError, VersionNotFoundError

console = Console()


@click.command()
@click.argument("version_id")
@click.option("--project", envvar="MLVC_PROJECT", default=None)
@click.option("--env", "environment", default="production", show_default=True,
              type=click.Choice(["production", "staging", "canary"]))
@click.option("--notes", default=None, help="Optional deployment notes")
@click.option("--author", default=None)
def deploy(version_id, project, environment, notes, author) -> None:
    """Mark a model version as deployed in an environment."""
    project = project or _detect_project()
    if not project:
        console.print("[red]No project.[/red] Use --project or run mlvc init.")
        raise SystemExit(1)

    try:
        from mlvc.storage.metadata_store import MetadataStore
        from sqlalchemy import text

        db = MetadataStore.from_config()
        proj = db.get_project_by_name(project)
        v = db.get_version(proj.id, version_id)
        deployed_by = author or os.environ.get("USER", "unknown")

        with db.conn() as conn:
            with conn.begin():
                # Retire any existing active deployment in this environment
                conn.execute(
                    text("""
                        UPDATE deployments
                        SET retired_at = now()
                        WHERE project_id = :pid AND environment = :env AND retired_at IS NULL
                    """),
                    {"pid": proj.id, "env": environment},
                )
                conn.execute(
                    text("""
                        INSERT INTO deployments (version_id, project_id, environment, deployed_by, notes)
                        VALUES (:version_id, :project_id, :environment, :deployed_by, :notes)
                    """),
                    {
                        "version_id": v.id,
                        "project_id": proj.id,
                        "environment": environment,
                        "deployed_by": deployed_by,
                        "notes": notes,
                    },
                )

        console.print(f"\n[green]✓ Deployed[/green] [bold]v{v.version_number}[/bold] → [bold]{environment}[/bold]")
        console.print(f"  Artifact: {v.artifact_uri}")
        console.print(f"  By: {deployed_by}")
        if notes:
            console.print(f"  Notes: {notes}")
        console.print(f"\n[dim]Previous {environment} deployment (if any) marked as retired.[/dim]")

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
