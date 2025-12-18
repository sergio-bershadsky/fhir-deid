"""CLI entry point for FHIR de-identification pipeline."""

import asyncio
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from .config.loader import load_config
from .pipeline.batch import BatchPipeline, PipelineConfig

console = Console()


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """FHIR De-identification Pipeline CLI.

    De-identify FHIR resources from source Aidbox and import to target Aidbox.
    """
    pass


@cli.command()
@click.option(
    "--source-url",
    required=True,
    help="Source Aidbox base URL",
)
@click.option(
    "--source-user",
    default="root",
    help="Source Aidbox username",
)
@click.option(
    "--source-password",
    required=True,
    help="Source Aidbox password",
)
@click.option(
    "--target-url",
    required=True,
    help="Target Aidbox base URL",
)
@click.option(
    "--target-user",
    default="root",
    help="Target Aidbox username",
)
@click.option(
    "--target-password",
    required=True,
    help="Target Aidbox password",
)
@click.option(
    "--config",
    "config_path",
    type=click.Path(exists=True),
    default="configs/deidentification.yaml",
    help="Path to de-identification config YAML",
)
@click.option(
    "--resource-types",
    "-t",
    multiple=True,
    help="Resource types to export (can specify multiple)",
)
@click.option(
    "--batch-size",
    default=100,
    help="Batch size for processing",
)
@click.option(
    "--streaming/--no-streaming",
    default=False,
    help="Use streaming mode (more memory efficient)",
)
def run(
    source_url: str,
    source_user: str,
    source_password: str,
    target_url: str,
    target_user: str,
    target_password: str,
    config_path: str,
    resource_types: tuple[str, ...],
    batch_size: int,
    streaming: bool,
):
    """Run the de-identification pipeline.

    Exports FHIR resources from source Aidbox, de-identifies them,
    and imports to target Aidbox.
    """
    console.print("[bold blue]FHIR De-identification Pipeline[/bold blue]")
    console.print()

    # Load configuration
    console.print(f"Loading config from: {config_path}")
    try:
        deid_config = load_config(config_path)
    except Exception as e:
        console.print(f"[red]Error loading config: {e}[/red]")
        sys.exit(1)

    # Create pipeline config
    pipeline_config = PipelineConfig(
        source_url=source_url,
        source_basic_auth=(source_user, source_password),
        target_url=target_url,
        target_basic_auth=(target_user, target_password),
        resource_types=list(resource_types) if resource_types else None,
        batch_size=batch_size,
    )

    console.print()
    console.print(f"Source: {source_url}")
    console.print(f"Target: {target_url}")
    if resource_types:
        console.print(f"Resource types: {', '.join(resource_types)}")
    console.print()

    # Run pipeline
    async def execute():
        pipeline = BatchPipeline(pipeline_config, deid_config)

        # Verify connections
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Verifying connections...", total=None)
            source_ok, target_ok = await pipeline.verify_connections()
            progress.remove_task(task)

        if not source_ok:
            console.print("[red]Cannot connect to source Aidbox[/red]")
            return None
        if not target_ok:
            console.print("[red]Cannot connect to target Aidbox[/red]")
            return None

        console.print("[green]Connections verified[/green]")
        console.print()

        # Run pipeline
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Running de-identification pipeline...", total=None)

            if streaming:
                result = await pipeline.run_streaming()
            else:
                result = await pipeline.run()

            progress.remove_task(task)

        return result

    result = asyncio.run(execute())

    if result is None:
        sys.exit(1)

    # Display results
    console.print()
    if result.success:
        console.print("[bold green]Pipeline completed successfully![/bold green]")
    else:
        console.print("[bold red]Pipeline completed with errors[/bold red]")
        for error in result.errors:
            console.print(f"  [red]- {error}[/red]")

    console.print()

    # Stats table
    table = Table(title="Pipeline Statistics")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="magenta")

    table.add_row("Resources Exported", str(result.resources_exported))
    table.add_row("Resources Imported", str(result.resources_imported))
    table.add_row("Duration", f"{result.duration_seconds:.2f} seconds")

    console.print(table)

    # Resources by type
    if result.resources_by_type:
        console.print()
        type_table = Table(title="Resources by Type")
        type_table.add_column("Resource Type", style="cyan")
        type_table.add_column("Count", style="magenta")

        for resource_type, count in sorted(result.resources_by_type.items()):
            type_table.add_row(resource_type, str(count))

        console.print(type_table)

    sys.exit(0 if result.success else 1)


@cli.command()
@click.option(
    "--source-url",
    required=True,
    help="Source Aidbox base URL",
)
@click.option(
    "--source-user",
    default="root",
    help="Source Aidbox username",
)
@click.option(
    "--source-password",
    required=True,
    help="Source Aidbox password",
)
@click.option(
    "--target-url",
    required=True,
    help="Target Aidbox base URL",
)
@click.option(
    "--target-user",
    default="root",
    help="Target Aidbox username",
)
@click.option(
    "--target-password",
    required=True,
    help="Target Aidbox password",
)
def verify(
    source_url: str,
    source_user: str,
    source_password: str,
    target_url: str,
    target_user: str,
    target_password: str,
):
    """Verify connections to source and target Aidbox instances."""
    from .client.aidbox import AidboxClient

    console.print("[bold blue]Connection Verification[/bold blue]")
    console.print()

    async def check():
        results = {}

        # Check source
        source_client = AidboxClient(
            base_url=source_url,
            basic_auth=(source_user, source_password),
        )
        try:
            health = await source_client.health_check()
            results["source"] = health.get("status") in ("pass", "ok", None)
        except Exception as e:
            results["source"] = False
            results["source_error"] = str(e)
        finally:
            await source_client.close()

        # Check target
        target_client = AidboxClient(
            base_url=target_url,
            basic_auth=(target_user, target_password),
        )
        try:
            health = await target_client.health_check()
            results["target"] = health.get("status") in ("pass", "ok", None)
        except Exception as e:
            results["target"] = False
            results["target_error"] = str(e)
        finally:
            await target_client.close()

        return results

    results = asyncio.run(check())

    # Display results
    table = Table()
    table.add_column("Server", style="cyan")
    table.add_column("URL", style="blue")
    table.add_column("Status", style="magenta")

    source_status = "[green]OK[/green]" if results["source"] else f"[red]FAIL: {results.get('source_error', 'Unknown')}[/red]"
    target_status = "[green]OK[/green]" if results["target"] else f"[red]FAIL: {results.get('target_error', 'Unknown')}[/red]"

    table.add_row("Source", source_url, source_status)
    table.add_row("Target", target_url, target_status)

    console.print(table)

    if results["source"] and results["target"]:
        console.print()
        console.print("[green]All connections verified successfully![/green]")
        sys.exit(0)
    else:
        sys.exit(1)


@cli.command()
@click.argument("config_path", type=click.Path(exists=True))
def validate_config(config_path: str):
    """Validate a de-identification configuration file."""
    console.print(f"Validating: {config_path}")

    try:
        config = load_config(config_path)
        console.print("[green]Configuration is valid![/green]")
        console.print()

        # Display summary
        console.print(f"Mode: {config.mode.value}")
        console.print(f"Hash algorithm: {config.crypto.algorithm}")
        console.print(f"ZIP digits: {config.geographic.zip_digits}")
        console.print(f"Date shift enabled: {config.date_shift.enabled}")

        if config.resource_tiers.HIGH:
            console.print(f"HIGH tier resources: {', '.join(config.resource_tiers.HIGH)}")
        if config.resource_tiers.MIDDLE:
            console.print(f"MIDDLE tier resources: {', '.join(config.resource_tiers.MIDDLE)}")
        if config.resource_tiers.LOW:
            console.print(f"LOW tier resources: {', '.join(config.resource_tiers.LOW)}")

    except Exception as e:
        console.print(f"[red]Configuration error: {e}[/red]")
        sys.exit(1)


def main():
    """Entry point."""
    cli()


if __name__ == "__main__":
    main()
