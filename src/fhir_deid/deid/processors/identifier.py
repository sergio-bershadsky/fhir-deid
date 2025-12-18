"""Identifier hashing processor."""

import hashlib
import hmac
from typing import Any

from .base import FieldProcessor, ProcessorContext


class IdentifierHashProcessor(FieldProcessor):
    """
    HMAC-SHA256 hash processor for identifiers.

    Transforms identifier values using cryptographic hashing
    while preserving the system if present.

    Examples:
        Input: {"system": "http://hospital/mrn", "value": "MRN12345"}
        Output: {"system": "http://hospital/mrn", "value": "a7f3b2c1e9d8f4a2"}

        Input: "123-45-6789"
        Output: "b2c1e9d8f4a2a7f3"
    """

    def __init__(self, hash_key: bytes | str):
        """
        Initialize with HMAC key.

        Args:
            hash_key: Secret key for HMAC-SHA256.
        """
        if isinstance(hash_key, str):
            hash_key = hash_key.encode("utf-8")
        self.hash_key = hash_key

    @property
    def action_name(self) -> str:
        return "hash"

    def process(
        self,
        value: Any,
        context: ProcessorContext,
    ) -> Any:
        """
        Hash identifier value(s).

        Handles:
        - Simple strings
        - FHIR Identifier objects
        - Lists of identifiers
        """
        if value is None:
            return None

        if isinstance(value, str):
            return self._hash_string(value)

        if isinstance(value, dict):
            return self._hash_identifier_object(value)

        if isinstance(value, list):
            return [self.process(item, context) for item in value]

        return value

    def _hash_string(self, s: str) -> str:
        """Generate HMAC-SHA256 hash of string."""
        return hmac.new(
            self.hash_key,
            s.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[:16]

    def _hash_identifier_object(self, identifier: dict[str, Any]) -> dict[str, Any]:
        """
        Hash a FHIR Identifier object.

        Preserves system, hashes value, removes other fields.
        """
        result: dict[str, Any] = {}

        # Preserve system if present
        if "system" in identifier:
            result["system"] = identifier["system"]

        # Hash the value
        if "value" in identifier:
            result["value"] = self._hash_string(identifier["value"])

        # Preserve use and type if present
        if "use" in identifier:
            result["use"] = identifier["use"]

        if "type" in identifier:
            result["type"] = identifier["type"]

        # Remove period, assigner (may contain PHI)
        # These are intentionally not copied

        return result
