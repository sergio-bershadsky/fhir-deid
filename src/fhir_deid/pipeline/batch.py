"""Batch de-identification pipeline orchestrator."""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..client.aidbox import AidboxClient
from ..client.export import ExportHandler
from ..client.import_ import ImportHandler
from ..config.models import DeidentificationConfig
from ..deid.engine import DeidentificationEngine, EngineStats

logger = logging.getLogger(__name__)


@dataclass
class PipelineConfig:
    """Configuration for pipeline execution."""

    # Source Aidbox settings
    source_url: str
    source_auth_token: str | None = None
    source_basic_auth: tuple[str, str] | None = None

    # Target Aidbox settings
    target_url: str
    target_auth_token: str | None = None
    target_basic_auth: tuple[str, str] | None = None

    # Export settings
    resource_types: list[str] | None = None
    since: str | None = None  # ISO 8601 datetime

    # Pipeline settings
    batch_size: int = 100
    poll_interval: int = 5
    export_timeout: int = 3600
    import_timeout: int = 3600


@dataclass
class PipelineResult:
    """Result of pipeline execution."""

    success: bool
    start_time: datetime
    end_time: datetime | None = None
    resources_exported: int = 0
    resources_imported: int = 0
    resources_by_type: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    engine_stats: EngineStats | None = None

    @property
    def duration_seconds(self) -> float:
        """Get pipeline duration in seconds."""
        if self.end_time is None:
            return 0
        return (self.end_time - self.start_time).total_seconds()


class BatchPipeline:
    """
    Batch de-identification pipeline.

    Orchestrates the complete flow:
    1. Export FHIR resources from source Aidbox
    2. Stream and de-identify each resource
    3. Import de-identified resources to target Aidbox

    Example:
        config = PipelineConfig(
            source_url="http://localhost:8080",
            source_basic_auth=("root", "secret"),
            target_url="http://localhost:8081",
            target_basic_auth=("root", "secret"),
        )
        deid_config = load_config("config.yaml")

        pipeline = BatchPipeline(config, deid_config)
        result = await pipeline.run()

        print(f"Processed {result.resources_imported} resources")
    """

    def __init__(
        self,
        pipeline_config: PipelineConfig,
        deid_config: DeidentificationConfig,
    ):
        """
        Initialize pipeline.

        Args:
            pipeline_config: Pipeline execution configuration.
            deid_config: De-identification rules configuration.
        """
        self.pipeline_config = pipeline_config
        self.deid_config = deid_config

        # Initialize clients
        self.source_client = AidboxClient(
            base_url=pipeline_config.source_url,
            auth_token=pipeline_config.source_auth_token,
            basic_auth=pipeline_config.source_basic_auth,
        )
        self.target_client = AidboxClient(
            base_url=pipeline_config.target_url,
            auth_token=pipeline_config.target_auth_token,
            basic_auth=pipeline_config.target_basic_auth,
        )

        # Initialize handlers
        self.export_handler = ExportHandler(self.source_client)
        self.import_handler = ImportHandler(self.target_client)

        # Initialize de-identification engine
        self.engine = DeidentificationEngine(deid_config)

    async def run(self) -> PipelineResult:
        """
        Execute the de-identification pipeline.

        Returns:
            PipelineResult with execution details.
        """
        result = PipelineResult(
            success=False,
            start_time=datetime.now(),
        )

        try:
            # Step 1: Start export from source
            logger.info("Starting export from source Aidbox...")
            job_id = await self.export_handler.start_system_export(
                resource_types=self.pipeline_config.resource_types,
                since=self.pipeline_config.since,
            )
            logger.info(f"Export job started: {job_id}")

            # Step 2: Wait for export completion
            logger.info("Waiting for export to complete...")
            export_job = await self.export_handler.wait_for_completion(
                job_id,
                poll_interval=self.pipeline_config.poll_interval,
                timeout=self.pipeline_config.export_timeout,
            )
            logger.info(f"Export completed with {len(export_job.output)} output files")

            # Step 3: Stream, de-identify, and collect resources
            logger.info("Processing and de-identifying resources...")
            de_identified_resources: list[dict[str, Any]] = []
            batch: list[dict[str, Any]] = []

            async for resource in self.export_handler.stream_output(export_job):
                result.resources_exported += 1

                # Track by resource type
                resource_type = resource.get("resourceType", "Unknown")
                if resource_type not in result.resources_by_type:
                    result.resources_by_type[resource_type] = 0
                result.resources_by_type[resource_type] += 1

                # De-identify the resource
                processor_result = self.engine.process_resource(resource)
                batch.append(processor_result.resource)

                # Process in batches
                if len(batch) >= self.pipeline_config.batch_size:
                    de_identified_resources.extend(batch)
                    logger.info(f"Processed {result.resources_exported} resources...")
                    batch = []

            # Add remaining batch
            if batch:
                de_identified_resources.extend(batch)

            logger.info(f"De-identified {len(de_identified_resources)} resources")

            # Step 4: Import to target
            logger.info("Importing de-identified resources to target...")
            result.resources_imported = await self.import_handler.import_resources_direct(
                de_identified_resources
            )
            logger.info(f"Imported {result.resources_imported} resources")

            result.success = True
            result.engine_stats = self.engine.get_stats()

        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            result.errors.append(str(e))

        finally:
            result.end_time = datetime.now()
            await self._cleanup()

        return result

    async def run_streaming(self) -> PipelineResult:
        """
        Execute pipeline with true streaming (import as we export).

        This is more memory-efficient for large datasets.

        Returns:
            PipelineResult with execution details.
        """
        result = PipelineResult(
            success=False,
            start_time=datetime.now(),
        )

        try:
            # Start export
            logger.info("Starting streaming export from source Aidbox...")
            job_id = await self.export_handler.start_system_export(
                resource_types=self.pipeline_config.resource_types,
                since=self.pipeline_config.since,
            )

            export_job = await self.export_handler.wait_for_completion(
                job_id,
                poll_interval=self.pipeline_config.poll_interval,
                timeout=self.pipeline_config.export_timeout,
            )

            # Process and import in batches
            batch: list[dict[str, Any]] = []

            async for resource in self.export_handler.stream_output(export_job):
                result.resources_exported += 1

                resource_type = resource.get("resourceType", "Unknown")
                if resource_type not in result.resources_by_type:
                    result.resources_by_type[resource_type] = 0
                result.resources_by_type[resource_type] += 1

                # De-identify
                processor_result = self.engine.process_resource(resource)
                batch.append(processor_result.resource)

                # Import batch when full
                if len(batch) >= self.pipeline_config.batch_size:
                    imported = await self.import_handler.import_resources_direct(batch)
                    result.resources_imported += imported
                    logger.info(
                        f"Streamed batch: {result.resources_exported} exported, "
                        f"{result.resources_imported} imported"
                    )
                    batch = []

            # Import remaining
            if batch:
                imported = await self.import_handler.import_resources_direct(batch)
                result.resources_imported += imported

            result.success = True
            result.engine_stats = self.engine.get_stats()

        except Exception as e:
            logger.error(f"Streaming pipeline error: {e}")
            result.errors.append(str(e))

        finally:
            result.end_time = datetime.now()
            await self._cleanup()

        return result

    async def run_direct(
        self,
        resources: list[dict[str, Any]],
    ) -> PipelineResult:
        """
        Run pipeline directly on provided resources (no export).

        Useful for testing or when resources are already loaded.

        Args:
            resources: List of FHIR resources to de-identify.

        Returns:
            PipelineResult with execution details.
        """
        result = PipelineResult(
            success=False,
            start_time=datetime.now(),
            resources_exported=len(resources),
        )

        try:
            de_identified: list[dict[str, Any]] = []

            for resource in resources:
                resource_type = resource.get("resourceType", "Unknown")
                if resource_type not in result.resources_by_type:
                    result.resources_by_type[resource_type] = 0
                result.resources_by_type[resource_type] += 1

                processor_result = self.engine.process_resource(resource)
                de_identified.append(processor_result.resource)

            # Import to target
            result.resources_imported = await self.import_handler.import_resources_direct(
                de_identified
            )

            result.success = True
            result.engine_stats = self.engine.get_stats()

        except Exception as e:
            logger.error(f"Direct pipeline error: {e}")
            result.errors.append(str(e))

        finally:
            result.end_time = datetime.now()
            await self._cleanup()

        return result

    async def _cleanup(self) -> None:
        """Clean up resources after pipeline execution."""
        await self.source_client.close()
        await self.target_client.close()

    async def verify_connections(self) -> tuple[bool, bool]:
        """
        Verify connections to source and target Aidbox instances.

        Returns:
            Tuple of (source_ok, target_ok).
        """
        source_ok = False
        target_ok = False

        try:
            source_health = await self.source_client.health_check()
            source_ok = source_health.get("status") == "pass"
        except Exception as e:
            logger.error(f"Source connection failed: {e}")

        try:
            target_health = await self.target_client.health_check()
            target_ok = target_health.get("status") == "pass"
        except Exception as e:
            logger.error(f"Target connection failed: {e}")

        return source_ok, target_ok


async def run_pipeline(
    source_url: str,
    target_url: str,
    config_path: str,
    source_auth: tuple[str, str] | None = None,
    target_auth: tuple[str, str] | None = None,
    resource_types: list[str] | None = None,
) -> PipelineResult:
    """
    Convenience function to run the pipeline.

    Args:
        source_url: Source Aidbox base URL.
        target_url: Target Aidbox base URL.
        config_path: Path to de-identification config YAML.
        source_auth: Optional (username, password) for source.
        target_auth: Optional (username, password) for target.
        resource_types: Optional list of resource types to process.

    Returns:
        PipelineResult with execution details.
    """
    from ..config.loader import load_config

    # Load configuration
    deid_config = load_config(config_path)

    # Create pipeline config
    pipeline_config = PipelineConfig(
        source_url=source_url,
        source_basic_auth=source_auth,
        target_url=target_url,
        target_basic_auth=target_auth,
        resource_types=resource_types,
    )

    # Run pipeline
    pipeline = BatchPipeline(pipeline_config, deid_config)
    return await pipeline.run()
