import click
from rich.console import Console

console = Console()


@click.command()
@click.argument("question")
@click.option("--project", envvar="MLVC_PROJECT", default=None)
def query(question, project) -> None:
    """Query version history in natural language (requires LLM API key)."""
    project = project or _detect_project()
    if not project:
        console.print("[red]No project.[/red] Use --project or run mlvc init.")
        raise SystemExit(1)

    from mlvc.config import settings
    if not settings.gemini_api_key:
        _keyword_fallback(question, project)
        return

    try:
        from mlvc.query.rag_engine import QueryEngine
        engine = QueryEngine.from_config()
        answer = engine.query(question, project)
        console.print(f"\n[bold]Answer:[/bold] {answer}")
    except Exception as e:
        console.print(f"[red]Query failed:[/red] {e}")
        raise SystemExit(1)


def _keyword_fallback(question: str, project: str) -> None:
    """Simple keyword search over commit messages when no LLM key is configured."""
    from mlvc.storage.metadata_store import MetadataStore
    console.print("[yellow]No LLM API key configured. Falling back to keyword search.[/yellow]\n")

    keywords = [w.lower() for w in question.split() if len(w) > 3]
    db = MetadataStore.from_config()
    proj = db.get_project_by_name(project)
    versions = db.list_versions(proj.id, limit=999)

    matches = [v for v in versions if any(kw in v.commit_message.lower() for kw in keywords)]
    if not matches:
        console.print("No matching versions found.")
        return

    console.print(f"[bold]{len(matches)} matching version(s):[/bold]")
    for v in matches:
        console.print(f"  v{v.version_number}: {v.commit_message}  [dim]({v.author}, {v.created_at.date()})[/dim]")
        if v.metrics:
            console.print("    " + " | ".join(f"{k}={val:.4f}" for k, val in v.metrics.items()))


def _detect_project() -> str | None:
    import json
    from pathlib import Path
    config = Path(".mlvc") / "config.json"
    if config.exists():
        return json.loads(config.read_text()).get("project")
    return None
