import click
from rich.console import Console
from rich.table import Table

from mlvc.exceptions import DatabaseError, ProjectNotFoundError, VersionNotFoundError

console = Console()


@click.command()
@click.argument("version_a")
@click.argument("version_b")
@click.option("--project", envvar="MLVC_PROJECT", default=None)
def diff(version_a, version_b, project) -> None:
    """Compare two model versions side-by-side."""
    project = project or _detect_project()
    if not project:
        console.print("[red]No project.[/red] Use --project or run mlvc init.")
        raise SystemExit(1)

    try:
        from mlvc.core.metrics_engine import MetricsEngine
        from mlvc.storage.metadata_store import MetadataStore

        db = MetadataStore.from_config()
        proj = db.get_project_by_name(project)
        v1 = db.get_version(proj.id, version_a)
        v2 = db.get_version(proj.id, version_b)

        engine = MetricsEngine()
        result = engine.compare_versions(v1, v2)

        console.print(f"\n[bold]Diff: v{v1.version_number} → v{v2.version_number}[/bold]  [dim]{project}[/dim]\n")

        if result.is_precision_recall_tradeoff:
            console.print(
                "[yellow]⚠ Precision/Recall tradeoff detected.[/yellow] "
                "This pattern typically indicates a decision threshold change, not model degradation.\n"
            )

        # Metrics table
        if result.metrics:
            table = Table(title="Metrics")
            table.add_column("Metric")
            table.add_column(f"v{v1.version_number}", justify="right")
            table.add_column(f"v{v2.version_number}", justify="right")
            table.add_column("Delta", justify="right")
            table.add_column("Status")

            for m in result.metrics:
                v1_str = f"{m.v1:.4f}" if m.v1 is not None else "—"
                v2_str = f"{m.v2:.4f}" if m.v2 is not None else "—"
                delta_str = f"{m.delta:+.4f}" if m.delta is not None else "—"
                if m.is_regression is True:
                    status = "[red]↓ Regression[/red]"
                    delta_str = f"[red]{delta_str}[/red]"
                elif m.is_regression is False:
                    status = "[green]↑ Improved[/green]"
                    delta_str = f"[green]{delta_str}[/green]"
                else:
                    status = "[dim]~ Unchanged[/dim]"
                table.add_row(m.name, v1_str, v2_str, delta_str, status)

            console.print(table)

        # Feature diff
        if result.features_added or result.features_removed:
            console.print("\n[bold]Feature Changes[/bold]")
            for f in sorted(result.features_added):
                console.print(f"  [green]+ {f}[/green]")
            for f in sorted(result.features_removed):
                console.print(f"  [red]- {f}[/red]")

        # Hyperparam diff
        if result.hyperparams_changed:
            console.print("\n[bold]Hyperparameter Changes[/bold]")
            for k, (old, new) in sorted(result.hyperparams_changed.items()):
                console.print(f"  {k}: {old} → {new}")

        summary = []
        if result.regression_count:
            summary.append(f"[red]{result.regression_count} regression(s)[/red]")
        if result.improvement_count:
            summary.append(f"[green]{result.improvement_count} improvement(s)[/green]")
        if summary:
            console.print("\n" + " | ".join(summary))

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
