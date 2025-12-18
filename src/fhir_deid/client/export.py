"""Aidbox $export operation handler."""

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, AsyncIterator

import httpx

from .aidbox import AidboxClient


@dataclass
class ExportOutput:
    """Single output file from export."""

    type: str
    url: str
    count: int = 0


@dataclass
class ExportJob:
    """Export job status and results."""

    id: str
    status: str  # in-progress, completed, error
    transaction_time: str = ""
    output: list[ExportOutput] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)


class ExportHandler:
    """
    Handles Aidbox $export bulk operations.

    Usage:
        handler = ExportHandler(client)
        job_id = await handler.start_system_export()
        job = await handler.wait_for_completion(job_id)
        async for resource in handler.stream_output(job):
            process(resource)
    """

    def __init__(self, client: AidboxClient):
        self.client = client

    async def start_system_export(
        self,
        resource_types: list[str] | None = None,
        since: str | None = None,
        output_format: str = "application/fhir+ndjson",
    ) -> str:
        """
        Initiate system-level $export.

        Args:
            resource_types: Optional list of resource types to export.
            since: Optional ISO 8601 datetime to export resources modified after.
            output_format: Output format (ndjson or gzip compressed).

        Returns:
            Export job ID from Content-Location header.

        Raises:
            httpx.HTTPStatusError: If export initiation fails.
        """
        params: dict[str, Any] = {"_outputFormat": output_format}

        if resource_types:
            params["_type"] = ",".join(resource_types)
        if since:
            params["_since"] = since

        response = await self.client.request(
            "GET",
            "/fhir/$export",
            params=params,
            headers={
                "Accept": "application/fhir+json",
                "Prefer": "respond-async",
            },
        )

        if response.status_code != 202:
            response.raise_for_status()

        # Extract job ID from Content-Location header
        content_location = response.headers.get("Content-Location", "")
        # Format: /fhir/$export-status/{id}
        job_id = content_location.rsplit("/", 1)[-1] if content_location else ""

        if not job_id:
            raise ValueError("No job ID returned from $export")

        return job_id

    async def poll_status(self, job_id: str) -> ExportJob:
        """
        Check export job status.

        Args:
            job_id: Export job ID.

        Returns:
            ExportJob with current status.
        """
        response = await self.client.request("GET", f"/fhir/$export-status/{job_id}")

        if response.status_code == 202:
            # Still in progress
            return ExportJob(id=job_id, status="in-progress")

        response.raise_for_status()
        data = response.json()

        output = [
            ExportOutput(
                type=item.get("type", ""),
                url=item.get("url", ""),
                count=item.get("count", 0),
            )
            for item in data.get("output", [])
        ]

        return ExportJob(
            id=job_id,
            status="completed",
            transaction_time=data.get("transactionTime", ""),
            output=output,
            errors=data.get("error", []),
        )

    async def wait_for_completion(
        self,
        job_id: str,
        poll_interval: int = 5,
        timeout: int = 3600,
    ) -> ExportJob:
        """
        Block until export completes or times out.

        Args:
            job_id: Export job ID.
            poll_interval: Seconds between status checks.
            timeout: Maximum seconds to wait.

        Returns:
            Completed ExportJob.

        Raises:
            TimeoutError: If export doesn't complete within timeout.
        """
        elapsed = 0

        while elapsed < timeout:
            job = await self.poll_status(job_id)

            if job.status == "completed":
                return job

            if job.status == "error":
                raise RuntimeError(f"Export failed: {job.errors}")

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval

        raise TimeoutError(f"Export {job_id} did not complete within {timeout}s")

    async def cancel_export(self, job_id: str) -> None:
        """
        Cancel an in-progress export.

        Args:
            job_id: Export job ID.
        """
        response = await self.client.request("DELETE", f"/fhir/$export-status/{job_id}")
        response.raise_for_status()

    async def stream_output(
        self,
        export_job: ExportJob,
    ) -> AsyncIterator[dict[str, Any]]:
        """
        Stream FHIR resources from export output URLs.

        Args:
            export_job: Completed export job with output URLs.

        Yields:
            Individual FHIR resources from ndjson files.
        """
        async with httpx.AsyncClient(timeout=httpx.Timeout(300)) as http_client:
            for output in export_job.output:
                async with http_client.stream("GET", output.url) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if line:
                            yield json.loads(line)

    async def download_output_to_file(
        self,
        export_job: ExportJob,
        output_dir: str,
    ) -> list[str]:
        """
        Download export output files to local directory.

        Args:
            export_job: Completed export job.
            output_dir: Directory to save files.

        Returns:
            List of downloaded file paths.
        """
        import os

        os.makedirs(output_dir, exist_ok=True)
        downloaded: list[str] = []

        async with httpx.AsyncClient(timeout=httpx.Timeout(300)) as http_client:
            for output in export_job.output:
                filename = f"{output.type}.ndjson"
                filepath = os.path.join(output_dir, filename)

                async with http_client.stream("GET", output.url) as response:
                    response.raise_for_status()
                    with open(filepath, "wb") as f:
                        async for chunk in response.aiter_bytes():
                            f.write(chunk)

                downloaded.append(filepath)

        return downloaded
