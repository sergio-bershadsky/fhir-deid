"""Reference remapping processor."""

from typing import Any

from .base import FieldProcessor, ProcessorContext
from ..mapping.id_mapper import IDMapper


class ReferenceRemapProcessor(FieldProcessor):
    """
    Reference remapping processor.

    Updates FHIR references to use pseudonymized IDs,
    maintaining referential integrity across resources.

    Examples:
        Input: {"reference": "Patient/123", "display": "John Smith"}
        Output: {"reference": "Patient/a7f3b2c1"}

        Input: "Patient/123"
        Output: "Patient/a7f3b2c1"
    """

    def __init__(self, id_mapper: IDMapper):
        """
        Initialize with ID mapper.

        Args:
            id_mapper: IDMapper instance for consistent ID hashing.
        """
        self.id_mapper = id_mapper

    @property
    def action_name(self) -> str:
        return "remap_reference"

    def process(
        self,
        value: Any,
        context: ProcessorContext,
    ) -> Any:
        """
        Remap reference value(s).

        Handles:
        - Simple reference strings ("Patient/123")
        - FHIR Reference objects ({"reference": "...", "display": "..."})
        - Lists of references
        """
        if value is None:
            return None

        if isinstance(value, str):
            return self.id_mapper.remap_reference(value)

        if isinstance(value, dict):
            return self._remap_reference_object(value)

        if isinstance(value, list):
            return [self.process(item, context) for item in value]

        return value

    def _remap_reference_object(self, ref_obj: dict[str, Any]) -> dict[str, Any]:
        """
        Remap a FHIR Reference object.

        Removes display (may contain PHI like patient name).
        """
        result: dict[str, Any] = {}

        # Remap the reference
        if "reference" in ref_obj:
            result["reference"] = self.id_mapper.remap_reference(ref_obj["reference"])

        # Preserve type if present
        if "type" in ref_obj:
            result["type"] = ref_obj["type"]

        # Preserve identifier if present (but it should be hashed separately)
        if "identifier" in ref_obj:
            result["identifier"] = ref_obj["identifier"]

        # Remove display - may contain PHI
        # Intentionally not copied

        return result
