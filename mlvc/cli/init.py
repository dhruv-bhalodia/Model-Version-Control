import json
import os
from pathlib import Path

import click
from rich.console import Console

console = Console()


@click.command()
@click.argument("project_name")
@click.option("--description", "-d", default="", help="Project description")
@click.option("--server", default="http://localhost:8000", help="mlvc API server URL")
def init(project_name: str, description: str, server: str) -> None:
    """Initialize an mlvc project in the current directory."""
    config_path = Path(".mlvc") / "config.json"

    if config_path.exists():
        click.confirm(
            f"[yellow]Project already initialized.[/yellow] Reinitialize '{project_name}'?",
            abort=True,
        )

    try:
        from mlvc.core.commit_manager import CommitManager
        from mlvc.exceptions import DatabaseError

        manager = CommitManager.from_config()
        result = manager.init_project(
            name=project_name,
            description=description,
            author=os.environ.get("USER", "unknown"),
        )

        # Write server URL into config too
        cfg = json.loads(config_path.read_text())
        cfg["server"] = server
        config_path.write_text(json.dumps(cfg, indent=2))

        gitignore = Path(".gitignore")
        if gitignore.exists():
            content = gitignore.read_text()
            if ".mlvc/" not in content:
                gitignore.write_text(content + "\n.mlvc/\n")

        console.print(f"[green]Initialized[/green] project [bold]{project_name}[/bold]")
        console.print(f"  Config: {result['config_path']}")
        console.print(f"  Run [bold]mlvc commit model.pkl -m 'Initial commit'[/bold] to get started.")
    except Exception as e:
        console.print(f"[red]Init failed:[/red] {e}")
        raise SystemExit(1)
