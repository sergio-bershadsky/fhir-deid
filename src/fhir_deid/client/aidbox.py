"""Aidbox FHIR API client."""

import base64
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass
class AidboxConfig:
    """Aidbox connection configuration."""

    base_url: str
    authorization: str
    timeout: int = 30


class AidboxClient:
    """
    Async HTTP client for Aidbox FHIR API.

    Usage:
        # With config object
        async with AidboxClient(config) as client:
            patient = await client.get_resource("Patient", "123")

        # With direct parameters
        client = AidboxClient(
            base_url="http://localhost:8080",
            basic_auth=("root", "secret"),
        )
        patient = await client.get_resource("Patient", "123")
    """

    def __init__(
        self,
        config: AidboxConfig | None = None,
        *,
        base_url: str | None = None,
        auth_token: str | None = None,
        basic_auth: tuple[str, str] | None = None,
        timeout: int = 30,
    ):
        """
        Initialize client with config or direct parameters.

        Args:
            config: AidboxConfig object (legacy).
            base_url: Aidbox base URL.
            auth_token: Bearer token for authentication.
            basic_auth: Tuple of (username, password) for Basic auth.
            timeout: Request timeout in seconds.
        """
        if config:
            self._base_url = config.base_url
            self._authorization = config.authorization
            self._timeout = config.timeout
        else:
            if not base_url:
                raise ValueError("Either config or base_url must be provided")

            self._base_url = base_url
            self._timeout = timeout

            # Build authorization header
            if auth_token:
                if auth_token.startswith("Bearer "):
                    self._authorization = auth_token
                else:
                    self._authorization = f"Bearer {auth_token}"
            elif basic_auth:
                credentials = f"{basic_auth[0]}:{basic_auth[1]}"
                encoded = base64.b64encode(credentials.encode()).decode()
                self._authorization = f"Basic {encoded}"
            else:
                self._authorization = ""

        self._client: httpx.AsyncClient | None = None
        self._owns_client = False

    async def _ensure_client(self) -> httpx.AsyncClient:
        """Ensure HTTP client is initialized."""
        if self._client is None:
            headers: dict[str, str] = {
                "Content-Type": "application/fhir+json",
                "Accept": "application/fhir+json",
            }
            if self._authorization:
                headers["Authorization"] = self._authorization

            self._client = httpx.AsyncClient(
                base_url=self._base_url,
                headers=headers,
                timeout=httpx.Timeout(self._timeout),
            )
            self._owns_client = True
        return self._client

    async def __aenter__(self) -> "AidboxClient":
        """Initialize async HTTP client."""
        await self._ensure_client()
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Cleanup HTTP client."""
        await self.close()

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and self._owns_client:
            await self._client.aclose()
            self._client = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Get the HTTP client, raising if not initialized."""
        if self._client is None:
            raise RuntimeError("Client not initialized. Use 'async with' or call a method first.")
        return self._client

    async def request(
        self,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> httpx.Response:
        """
        Make authenticated request to Aidbox.

        Args:
            method: HTTP method.
            path: API path.
            **kwargs: Additional arguments for httpx.

        Returns:
            HTTP response.
        """
        client = await self._ensure_client()
        response = await client.request(method, path, **kwargs)
        return response

    async def get_resource(
        self,
        resource_type: str,
        resource_id: str,
    ) -> dict[str, Any]:
        """
        Fetch a single FHIR resource.

        Args:
            resource_type: FHIR resource type.
            resource_id: Resource ID.

        Returns:
            FHIR resource as dict.

        Raises:
            httpx.HTTPStatusError: If request fails.
        """
        response = await self.request("GET", f"/fhir/{resource_type}/{resource_id}")
        response.raise_for_status()
        return response.json()

    async def create_resource(self, resource: dict[str, Any]) -> dict[str, Any]:
        """
        Create a FHIR resource.

        Args:
            resource: FHIR resource dict with resourceType.

        Returns:
            Created resource with server-assigned ID.
        """
        resource_type = resource.get("resourceType")
        if not resource_type:
            raise ValueError("Resource must have resourceType")

        response = await self.request("POST", f"/fhir/{resource_type}", json=resource)
        response.raise_for_status()
        return response.json()

    async def update_resource(self, resource: dict[str, Any]) -> dict[str, Any]:
        """
        Update a FHIR resource (PUT).

        Args:
            resource: FHIR resource dict with resourceType and id.

        Returns:
            Updated resource.
        """
        resource_type = resource.get("resourceType")
        resource_id = resource.get("id")
        if not resource_type or not resource_id:
            raise ValueError("Resource must have resourceType and id")

        response = await self.request(
            "PUT",
            f"/fhir/{resource_type}/{resource_id}",
            json=resource,
        )
        response.raise_for_status()
        return response.json()

    async def delete_resource(
        self,
        resource_type: str,
        resource_id: str,
    ) -> None:
        """
        Delete a FHIR resource.

        Args:
            resource_type: FHIR resource type.
            resource_id: Resource ID.
        """
        response = await self.request("DELETE", f"/fhir/{resource_type}/{resource_id}")
        response.raise_for_status()

    async def search(
        self,
        resource_type: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Search for FHIR resources.

        Args:
            resource_type: FHIR resource type.
            params: Search parameters.

        Returns:
            FHIR Bundle with search results.
        """
        response = await self.request("GET", f"/fhir/{resource_type}", params=params)
        response.raise_for_status()
        return response.json()

    async def health_check(self) -> dict[str, Any]:
        """
        Check if Aidbox is healthy.

        Returns:
            Health status dict with "status" key.
        """
        try:
            response = await self.request("GET", "/health")
            if response.status_code == 200:
                return response.json()
            return {"status": "fail", "error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"status": "fail", "error": str(e)}
