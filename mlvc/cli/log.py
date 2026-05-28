import json

import click
from rich.console import Console
from rich.table import Table
from rich.tree import Tree

from mlvc.exceptions import DatabaseError, ProjectNotFoundError

console = Console()


@click.command()
@click.option("--project", envvar="MLVC_PROJECT", default=None)
@click.option("--all", "show_all", is_flag=True, help="Show all versions (default: last 20)")
@click.option("--limit", default=20, show_default=True)
@click.option("--format", "fmt", type=click.Choice(["table", "json", "tree"]), default="table")
def log(project, show_all, limit, fmt) -> None:
    """List version history for a project."""
    project = project or _detect_project()
    if not project:
        console.print("[red]No project.[/red] Use --project or run mlvc init.")
        raise SystemExit(1)

    try:
        from mlvc.storage.metadata_store import MetadataStore

        db = MetadataStore.from_config()
        proj = db.get_project_by_name(project)
        versions = db.list_versions(proj.id, limit=999 if show_all else limit)

        if not versions:
            console.print(f"No versions found for project [bold]{project}[/bold]. Run mlvc commit to add one.")
            return

        if fmt == "json":
            data = [
                {
                    "version": v.version_number,
                    "hash": v.artifact_hash[:8],
                    "author": v.author,
                    "message": v.commit_message,
                    "created_at": v.created_at.isoformat(),
                    "metrics": v.metrics,
                }
                for v in versions
            ]
            console.print_json(json.dumps(data))
        elif fmt == "tree":
            tree = Tree(f"[bold]Project: {project}[/bold]")
            for v in versions:
                node = tree.add(
                    f"[cyan]v{v.version_number}[/cyan]: {v.commit_message} "
                    f"[dim]({v.author}, {v.created_at.date()})[/dim]"
                )
                for name, val in v.metrics.items():
                    node.add(f"[green]{name}[/green]: {val:.4f}")
            console.print(tree)
        else:
            # table format
            metric_names = sorted({m for v in versions for m in v.metrics})
            table = Table(title=f"Project: {project}", show_lines=False)
            table.add_column("Ver", style="cyan", no_wrap=True)
            table.add_column("Hash", style="dim")
            table.add_column("Message")
            table.add_column("Author", style="dim")
            table.add_column("Date", style="dim")
            for m in metric_names:
                table.add_column(m, justify="right")

            for v in versions:
                row = [
                    f"v{v.version_number}",
                    v.artifact_hash[:8],
                    v.commit_message[:50],
                    v.author,
                    str(v.created_at.date()),
                ]
                for m in metric_names:
                    val = v.metrics.get(m)
                    row.append(f"{val:.4f}" if val is not None else "—")
                table.add_row(*row)

            console.print(table)
    except ProjectNotFoundError as e:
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
