import json
import os

import click
from rich.console import Console

from mlvc.exceptions import ArtifactError, DatabaseError, ProjectNotFoundError

console = Console()


@click.command()
@click.argument("model_path", type=click.Path(exists=True))
@click.option("--message", "-m", required=True, help="Why was this version created?")
@click.option("--project", envvar="MLVC_PROJECT", default=None, help="Project name")
@click.option("--dataset", default=None, help="Dataset name used for training")
@click.option("--dataset-version", default=None, help="Dataset version")
@click.option("--accuracy", type=float, default=None)
@click.option("--f1", type=float, default=None)
@click.option("--precision", type=float, default=None)
@click.option("--recall", type=float, default=None)
@click.option("--auc-roc", type=float, default=None)
@click.option("--metrics-json", default=None, help="JSON string of additional metrics")
@click.option("--hyperparams", default=None, help="JSON string of hyperparameters")
@click.option("--features", default=None, help="JSON array of feature names")
@click.option("--parent", default=None, help="Parent version identifier (for fine-tuned models)")
@click.option("--eval-dataset", default=None, type=click.Path(exists=True), help="CSV for slice evaluation")
@click.option("--target-column", default=None, help="Target column in eval dataset")
@click.option("--slice-columns", default=None, help="Comma-separated slice columns")
@click.option("--author", default=None, help="Author name (defaults to $USER)")
def commit(
    model_path, message, project, dataset, dataset_version, accuracy, f1, precision,
    recall, auc_roc, metrics_json, hyperparams, features, parent, eval_dataset,
    target_column, slice_columns, author,
) -> None:
    """Commit a model version with context."""
    project = project or _detect_project()
    if not project:
        console.print("[red]No project specified.[/red] Use --project or set MLVC_PROJECT, or run mlvc init.")
        raise SystemExit(1)

    try:
        from mlvc.core.commit_manager import CommitManager

        metrics: dict = {}
        for key, val in [("accuracy", accuracy), ("f1", f1), ("precision", precision),
                         ("recall", recall), ("auc_roc", auc_roc)]:
            if val is not None:
                if key in ("accuracy", "f1", "precision", "recall", "auc_roc") and val > 1.0:
                    console.print(f"[yellow]Warning:[/yellow] {key}={val} looks like a percentage. Did you mean {val/100:.4f}?")
                metrics[key] = val

        if metrics_json:
            metrics.update(json.loads(metrics_json))

        hp = json.loads(hyperparams) if hyperparams else {}
        feat = json.loads(features) if features else []

        manager = CommitManager.from_config()

        feature_stats = _compute_feature_stats(eval_dataset, feat) if eval_dataset and feat else None

        with console.status(f"Committing {model_path}..."):
            version = manager.commit(
                model_path=model_path,
                message=message,
                project_name=project,
                author=author or os.environ.get("USER", "unknown"),
                metrics=metrics,
                dataset_name=dataset,
                dataset_version=dataset_version,
                hyperparameters=hp,
                features=feat,
                parent_version_id=parent,
                feature_stats=feature_stats,
            )

        # Duplicate warning
        if version.duplicate_of is not None:
            dup = version.duplicate_of
            console.print(f"[yellow]Note:[/yellow] Artifact identical to v{dup.version_number} (same hash). New version record created.")

        console.print(f"\n[green]✓ Committed[/green] [bold]v{version.version_number}[/bold] ({version.artifact_hash[:8]})")
        console.print(f"  Message : {message}")
        console.print(f"  Format  : {version.artifact_format} | Size: {_human_size(version.artifact_size)}")
        if dataset:
            console.print(f"  Dataset : {dataset}")
        if metrics:
            console.print("  Metrics :")
            for k, v in metrics.items():
                console.print(f"    {k}: {v:.4f}")

        # Baseline anomaly check
        _warn_anomalies(manager, project, metrics)

        # Slice evaluation
        if eval_dataset and target_column:
            _run_slice_eval(manager, version, eval_dataset, target_column, slice_columns, feat)

    except ProjectNotFoundError as e:
        console.print(f"[red]Project not found:[/red] {e}")
        raise SystemExit(1)
    except ArtifactError as e:
        console.print(f"[red]Upload failed:[/red] {e}")
        raise SystemExit(1)
    except DatabaseError as e:
        console.print(f"[red]Database error:[/red] {e}")
        raise SystemExit(1)


def _warn_anomalies(manager, project_name: str, metrics: dict) -> None:
    try:
        project = manager.db.get_project_by_name(project_name)
        anomalies = manager.baselines.get_anomalies(project.id, metrics)
        for name, value, baseline in anomalies:
            lo = baseline["mean"] - 2 * baseline["std_dev"]
            hi = baseline["mean"] + 2 * baseline["std_dev"]
            console.print(
                f"[yellow]⚠ Anomaly:[/yellow] {name}={value:.4f} is outside "
                f"historical 2σ range [{lo:.4f}, {hi:.4f}]"
            )
    except Exception:
        pass


def _run_slice_eval(manager, version, eval_dataset, target_column, slice_columns_str, feature_columns):
    from mlvc.core.slice_evaluator import evaluate_slices

    if not feature_columns:
        console.print("[yellow]Warning:[/yellow] --features required for slice evaluation. Skipped.")
        return

    cols = [c.strip() for c in slice_columns_str.split(",")] if slice_columns_str else []
    if not cols:
        console.print("[yellow]Warning:[/yellow] --slice-columns required. Skipped.")
        return

    console.print("\nRunning slice evaluation...")
    slices, warnings = evaluate_slices(
        model_path=version.artifact_uri,  # downloaded separately in real use
        dataset_path=eval_dataset,
        target_column=target_column,
        slice_columns=cols,
        feature_columns=feature_columns,
    )
    for w in warnings:
        console.print(f"[yellow]Warning:[/yellow] {w}")
    console.print(f"  Evaluated {len(slices)} slices.")


def _compute_feature_stats(dataset_path: str, feature_columns: list[str], max_rows: int = 500) -> dict | None:
    """Sample feature columns from the dataset for use as drift reference distribution."""
    try:
        import pandas as pd
        df = pd.read_csv(dataset_path)
        available = [c for c in feature_columns if c in df.columns]
        if not available:
            return None
        sample = df[available].dropna().head(max_rows)
        return {"columns": sample.columns.tolist(), "data": sample.values.tolist()}
    except Exception:
        return None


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
