import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from mlvc.exceptions import DatabaseError, ProjectNotFoundError, VersionNotFoundError

console = Console()


@click.command()
@click.argument("version_id")
@click.option("--project", envvar="MLVC_PROJECT", default=None)
@click.option("--hyperparams", is_flag=True, help="Show hyperparameters")
@click.option("--env", is_flag=True, help="Show environment details")
def show(version_id, project, hyperparams, env) -> None:
    """Show details of a specific version."""
    project = project or _detect_project()
    if not project:
        console.print("[red]No project.[/red] Use --project or run mlvc init.")
        raise SystemExit(1)

    try:
        from mlvc.storage.metadata_store import MetadataStore

        db = MetadataStore.from_config()
        proj = db.get_project_by_name(project)
        v = db.get_version(proj.id, version_id)

        console.print(Panel(
            f"[bold cyan]v{v.version_number}[/bold cyan]  [dim]{v.artifact_hash[:8]}[/dim]\n"
            f"[white]{v.commit_message}[/white]",
            title=f"[bold]{project}[/bold]",
        ))

        console.print(f"  Author  : {v.author}")
        console.print(f"  Date    : {v.created_at}")
        console.print(f"  Format  : {v.artifact_format} | {_human_size(v.artifact_size)}")
        console.print(f"  URI     : {v.artifact_uri}")
        if v.dataset_name:
            console.print(f"  Dataset : {v.dataset_name}" + (f" ({v.dataset_version})" if v.dataset_version else ""))
        if v.parent_version_id:
            console.print(f"  Parent  : {v.parent_version_id}")

        if v.metrics:
            console.print("\n[bold]Metrics[/bold]")
            for name, val in sorted(v.metrics.items()):
                console.print(f"  {name}: {val:.4f}")

        if v.features:
            console.print(f"\n[bold]Features[/bold] ({len(v.features)} total)")
            console.print("  " + ", ".join(v.features[:20]) + ("..." if len(v.features) > 20 else ""))

        if hyperparams and v.hyperparameters:
            console.print("\n[bold]Hyperparameters[/bold]")
            for k, val in sorted(v.hyperparameters.items()):
                console.print(f"  {k}: {val}")

        if env and v.environment:
            console.print("\n[bold]Environment[/bold]")
            console.print(f"  Python: {v.environment.get('python_version', 'unknown')}")
            console.print(f"  Platform: {v.environment.get('platform', 'unknown')}")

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


def _human_size(size: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"
