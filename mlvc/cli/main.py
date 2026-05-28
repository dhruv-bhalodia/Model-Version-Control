import click
from rich.console import Console

from mlvc.cli import commit as commit_cmd
from mlvc.cli import deploy as deploy_cmd
from mlvc.cli import diff as diff_cmd
from mlvc.cli import init as init_cmd
from mlvc.cli import log as log_cmd
from mlvc.cli import rollback as rollback_cmd
from mlvc.cli import show as show_cmd
from mlvc.cli import query as query_cmd
from mlvc.cli import config as config_cmd

console = Console()


@click.group()
@click.version_option(package_name="mlvc")
def cli() -> None:
    """Semantic version control for ML models."""


cli.add_command(init_cmd.init)
cli.add_command(commit_cmd.commit)
cli.add_command(log_cmd.log)
cli.add_command(show_cmd.show)
cli.add_command(diff_cmd.diff)
cli.add_command(rollback_cmd.rollback)
cli.add_command(deploy_cmd.deploy)
cli.add_command(query_cmd.query)
cli.add_command(config_cmd.config)
