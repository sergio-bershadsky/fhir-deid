"""ID pseudonymization with consistent HMAC-SHA256 hashing."""

import hashlib
import hmac
from typing import Any


class IDMapper:
    """
    Manages ID pseudonymization with consistent mapping.

    Uses HMAC-SHA256 for deterministic ID transformation,
    maintaining reference integrity across resources.

    Example:
        mapper = IDMapper(b"secret_key")
        new_id = mapper.get_pseudonym("Patient", "123")
        # Same input always produces same output
        assert mapper.get_pseudonym("Patient", "123") == new_id
    """

    def __init__(self, hash_key: bytes | str):
        """
        Initialize ID mapper with HMAC key.

        Args:
            hash_key: Secret key for HMAC-SHA256 hashing.
        """
        if isinstance(hash_key, str):
            hash_key = hash_key.encode("utf-8")
        self.hash_key = hash_key
        self._cache: dict[str, str] = {}

    def get_pseudonym(
        self,
        resource_type: str,
        original_id: str,
    ) -> str:
        """
        Get or create pseudonym for resource ID.

        Uses deterministic HMAC-SHA256 hash for consistent mapping.
        Results are cached for performance.

        Args:
            resource_type: FHIR resource type (e.g., "Patient").
            original_id: Original resource ID.

        Returns:
            Pseudonymized ID (16-character hex string).
        """
        cache_key = f"{resource_type}/{original_id}"

        if cache_key not in self._cache:
            # Generate deterministic hash
            pseudo = hmac.new(
                self.hash_key,
                cache_key.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()[:16]
            self._cache[cache_key] = pseudo

        return self._cache[cache_key]

    def remap_reference(self, reference: str) -> str:
        """
        Remap a FHIR reference to use pseudonymized ID.

        Handles various reference formats:
        - "Patient/123" -> "Patient/{hash}"
        - "urn:uuid:abc-123" -> hashed
        - "http://example.com/Patient/123" -> full URL with hashed ID

        Args:
            reference: FHIR reference string.

        Returns:
            Reference with pseudonymized ID.
        """
        if not reference:
            return reference

        # Handle relative references: "Patient/123"
        if "/" in reference and not reference.startswith("http"):
            parts = reference.rsplit("/", 1)
            if len(parts) == 2:
                resource_type, original_id = parts
                # Handle nested paths like "Patient/123/_history/1"
                if "/" in resource_type:
                    # Keep the path prefix, just hash the ID
                    path_parts = resource_type.rsplit("/", 1)
                    resource_type = path_parts[-1]
                new_id = self.get_pseudonym(resource_type, original_id)
                return f"{parts[0]}/{new_id}"

        # Handle URN references
        if reference.startswith("urn:"):
            return f"urn:uuid:{self.get_pseudonym('urn', reference)}"

        # Handle absolute URL references
        if reference.startswith("http"):
            # Parse URL to extract resource type and ID
            # Format: http://server/fhir/Patient/123
            parts = reference.rsplit("/", 2)
            if len(parts) >= 2:
                resource_type = parts[-2]
                original_id = parts[-1]
                new_id = self.get_pseudonym(resource_type, original_id)
                return "/".join(parts[:-1]) + "/" + new_id

        # Fallback: hash the entire reference
        return self.get_pseudonym("Unknown", reference)

    def remap_reference_object(self, ref_obj: dict[str, Any]) -> dict[str, Any]:
        """
        Remap a FHIR Reference object.

        Args:
            ref_obj: Reference object with "reference" key.

        Returns:
            Reference object with remapped reference.
        """
        result = ref_obj.copy()

        if "reference" in result:
            result["reference"] = self.remap_reference(result["reference"])

        # Remove display if present (may contain PHI)
        if "display" in result:
            del result["display"]

        return result

    def export_mapping(self) -> dict[str, str]:
        """
        Export ID mapping for audit/recovery.

        Returns:
            Dict mapping original "Type/ID" to pseudonym.
        """
        return dict(self._cache)

    def import_mapping(self, mapping: dict[str, str]) -> None:
        """
        Import existing ID mapping.

        Args:
            mapping: Dict mapping "Type/ID" to pseudonym.
        """
        self._cache.update(mapping)

    def clear_cache(self) -> None:
        """Clear the mapping cache."""
        self._cache.clear()

    def __len__(self) -> int:
        """Return number of cached mappings."""
        return len(self._cache)
