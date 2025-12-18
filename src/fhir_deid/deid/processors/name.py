"""Name redaction processor."""

from typing import Any

from .base import FieldProcessor, ProcessorContext


class NameRedactProcessor(FieldProcessor):
    """
    Name redaction processor.

    Replaces all name components with a redaction placeholder.

    Examples:
        Input: {"family": "Smith", "given": ["John", "William"]}
        Output: {"family": "[REDACTED]", "given": ["[REDACTED]", "[REDACTED]"]}

        Input: "John Smith"
        Output: "[REDACTED]"
    """

    def __init__(self, replacement: str = "[REDACTED]"):
        """
        Initialize with replacement text.

        Args:
            replacement: Text to use for redacted names.
        """
        self.replacement = replacement

    @property
    def action_name(self) -> str:
        return "redact"

    def process(
        self,
        value: Any,
        context: ProcessorContext,
    ) -> Any:
        """
        Redact name value(s).

        Handles:
        - Simple strings
        - FHIR HumanName objects
        - Lists of names
        """
        if value is None:
            return None

        if isinstance(value, str):
            return self.replacement

        if isinstance(value, dict):
            return self._redact_human_name(value)

        if isinstance(value, list):
            return [self.process(item, context) for item in value]

        return value

    def _redact_human_name(self, name: dict[str, Any]) -> dict[str, Any]:
        """
        Redact a FHIR HumanName object.

        Preserves structure but replaces all name parts.
        """
        result: dict[str, Any] = {}

        # Redact text (formatted name)
        if "text" in name:
            result["text"] = self.replacement

        # Redact family name
        if "family" in name:
            result["family"] = self.replacement

        # Redact given names
        if "given" in name:
            result["given"] = [self.replacement for _ in name["given"]]

        # Redact prefix (Dr., Mr., etc.)
        if "prefix" in name:
            result["prefix"] = [self.replacement for _ in name["prefix"]]

        # Redact suffix (Jr., III, etc.)
        if "suffix" in name:
            result["suffix"] = [self.replacement for _ in name["suffix"]]

        # Preserve use (official, nickname, etc.)
        if "use" in name:
            result["use"] = name["use"]

        # Remove period (may indicate when name was valid)
        # Intentionally not copied

        return result
