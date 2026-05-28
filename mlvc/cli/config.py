import json
from pathlib import Path

import click
from rich.console import Console

console = Console()

CONFIG_PATH = Path.home() / ".mlvc" / "config.toml"


@click.group()
def config() -> None:
    """Configure mlvc settings."""


@config.command("show")
def config_show() -> None:
    """Show current configuration."""
    from mlvc.config import settings
    data = {
        "database_url": settings.database_url,
        "s3_bucket": settings.s3_bucket,
        "neo4j_uri": settings.neo4j_uri,
        "redis_url": settings.redis_url,
        "kafka_bootstrap_servers": settings.kafka_bootstrap_servers,
        "psi_threshold": settings.psi_threshold,
        "ks_threshold": settings.ks_threshold,
        "api_key": "***" if settings.api_key else "(not set)",
        "openai_api_key": "***" if settings.openai_api_key else "(not set)",
        "slack_webhook_url": "***" if settings.slack_webhook_url else "(not set)",
    }
    for k, v in data.items():
        console.print(f"  {k}: {v}")


@config.command("set")
@click.argument("key")
@click.argument("value")
def config_set(key: str, value: str) -> None:
    """Set a configuration value in ~/.mlvc/config.toml."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        import tomllib
        existing = tomllib.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.exists() else {}
    except Exception:
        existing = {}

    existing[key] = value
    lines = [f'{k} = "{v}"' for k, v in existing.items()]
    CONFIG_PATH.write_text("\n".join(lines) + "\n")
    console.print(f"[green]Set[/green] {key} = {value}")
