"""Aidbox $import operation handler."""

import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .aidbox import AidboxClient


@dataclass
class ImportInput:
    """Input specification for import."""

    resource_type: str
    url: str


@dataclass
class ImportInputStatus:
    """Status of a single import input."""

    resource_type: str
    status: str
    count: int = 0
    error: str | None = None


@dataclass
class ImportJob:
    """Import job status and results."""

    id: str
    status: str  # in-progress, completed, error
    inputs: list[ImportInputStatus] = field(default_factory=list)
    start_time: str = ""
    end_time: str = ""


class ImportHandler:
    """
    Handles Aidbox $import bulk operations.

    Usage:
        handler = ImportHandler(client)
        inputs = [ImportInput("Patient", "file:///data/patients.ndjson")]
        job_id = await handler.start_import(inputs)
        job = await handler.wait_for_completion(job_id)
    """

    def __init__(self, client: AidboxClient):
        self.client = client

    async def start_import(
        self,
        inputs: list[ImportInput],
        content_encoding: str = "plain",
        import_id: str | None = None,
    ) -> str:
        """
        Initiate $import operation.

        Args:
            inputs: List of import inputs with resource type and URL.
            content_encoding: "plain" or "gzip" for ndjson files.
            import_id: Optional custom import ID.

        Returns:
            Import job ID.
        """
        body: dict[str, Any] = {
            "contentEncoding": content_encoding,
            "inputs": [
                {"resourceType": inp.resource_type, "url": inp.url}
                for inp in inputs
            ],
        }

        if import_id:
            body["id"] = import_id

        response = await self.client.request(
            "POST",
            "/fhir/$import",
            json=body,
        )

        if response.status_code not in (200, 202):
            response.raise_for_status()

        # Extract job ID from Content-Location or response body
        content_location = response.headers.get("Content-Location", "")
        if content_location:
            job_id = content_location.rsplit("/", 1)[-1]
        else:
            data = response.json()
            job_id = data.get("id", import_id or "unknown")

        return job_id

    async def poll_status(self, job_id: str) -> ImportJob:
        """
        Check import job status.

        Args:
            job_id: Import job ID.

        Returns:
            ImportJob with current status.
        """
        response = await self.client.request("GET", f"/BulkImportStatus/{job_id}")

        if response.status_code == 202:
            return ImportJob(id=job_id, status="in-progress")

        response.raise_for_status()
        data = response.json()

        inputs = [
            ImportInputStatus(
                resource_type=inp.get("resourceType", ""),
                status=inp.get("status", ""),
                count=inp.get("count", 0),
                error=inp.get("error"),
            )
            for inp in data.get("inputs", [])
        ]

        status = data.get("status", "completed")
        if any(inp.error for inp in inputs):
            status = "error"

        return ImportJob(
            id=job_id,
            status=status,
            inputs=inputs,
            start_time=data.get("time", {}).get("start", ""),
            end_time=data.get("time", {}).get("end", ""),
        )

    async def wait_for_completion(
        self,
        job_id: str,
        poll_interval: int = 5,
        timeout: int = 3600,
    ) -> ImportJob:
        """
        Block until import completes or times out.

        Args:
            job_id: Import job ID.
            poll_interval: Seconds between status checks.
            timeout: Maximum seconds to wait.

        Returns:
            Completed ImportJob.
        """
        elapsed = 0

        while elapsed < timeout:
            job = await self.poll_status(job_id)

            if job.status in ("completed", "error"):
                return job

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval

        raise TimeoutError(f"Import {job_id} did not complete within {timeout}s")

    async def import_bundle(
        self,
        bundle: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Import a FHIR Bundle via transaction.

        Args:
            bundle: FHIR Bundle with type "transaction" or "batch".

        Returns:
            Response bundle.
        """
        response = await self.client.request("POST", "/fhir", json=bundle)
        response.raise_for_status()
        return response.json()

    async def import_ndjson_file(
        self,
        filepath: Path | str,
        resource_type: str,
    ) -> int:
        """
        Import resources from local ndjson file via individual creates.

        This is a fallback for when bulk $import isn't available.

        Args:
            filepath: Path to ndjson file.
            resource_type: FHIR resource type.

        Returns:
            Number of resources imported.
        """
        filepath = Path(filepath)
        count = 0

        with open(filepath) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue

                resource = json.loads(line)
                resource["resourceType"] = resource.get("resourceType", resource_type)

                await self.client.update_resource(resource)
                count += 1

        return count

    async def import_resources_direct(
        self,
        resources: list[dict[str, Any]],
    ) -> int:
        """
        Import resources directly via individual PUT requests.

        Args:
            resources: List of FHIR resources.

        Returns:
            Number of resources imported.
        """
        count = 0

        for resource in resources:
            await self.client.update_resource(resource)
            count += 1

        return count
