"""Base classes for field processors."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ProcessorContext:
    """Context for field processing."""

    resource_type: str
    resource_id: str
    patient_id: str | None = None
    field_path: str = ""


@dataclass
class ProcessorResult:
    """Result of processing a resource."""

    resource: dict[str, Any]
    original_id: str
    new_id: str
    fields_processed: list[str] = field(default_factory=list)
    audit_entries: list[dict[str, Any]] = field(default_factory=list)


class FieldProcessor(ABC):
    """
    Abstract base class for field processors.

    Each processor handles a specific type of de-identification action
    (hash, redact, remove, generalize, etc.).

    Subclasses must implement:
    - process(): Apply the transformation to a value
    - action_name: Property returning the action identifier
    """

    @abstractmethod
    def process(
        self,
        value: Any,
        context: ProcessorContext,
    ) -> Any:
        """
        Process a field value.

        Args:
            value: Original field value (can be any type).
            context: Processing context with resource metadata.

        Returns:
            Processed value (same or different type).
        """
        ...

    @property
    @abstractmethod
    def action_name(self) -> str:
        """Return the action name (hash, redact, remove, etc.)."""
        ...

    def can_process(self, value: Any) -> bool:
        """
        Check if processor can handle this value type.

        Override in subclasses for type-specific checks.
        """
        return value is not None
