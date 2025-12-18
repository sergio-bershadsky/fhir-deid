"""Telecom removal processor."""

from typing import Any

from .base import FieldProcessor, ProcessorContext


class TelecomRemoveProcessor(FieldProcessor):
    """
    Telecom removal processor.

    Completely removes telecom/contact information as it's
    direct PHI under HIPAA.

    Examples:
        Input: [{"system": "phone", "value": "555-1234"}]
        Output: []

        Input: {"system": "email", "value": "john@example.com"}
        Output: None
    """

    @property
    def action_name(self) -> str:
        return "remove"

    def process(
        self,
        value: Any,
        context: ProcessorContext,
    ) -> Any:
        """
        Remove telecom value(s).

        Always returns None or empty list.
        """
        if value is None:
            return None

        if isinstance(value, list):
            return []

        # For single values, return None
        return None


class PhotoRemoveProcessor(FieldProcessor):
    """
    Photo removal processor.

    Completely removes photo attachments as they're
    biometric identifiers under HIPAA.
    """

    @property
    def action_name(self) -> str:
        return "remove"

    def process(
        self,
        value: Any,
        context: ProcessorContext,
    ) -> Any:
        """Remove photo value(s)."""
        if value is None:
            return None

        if isinstance(value, list):
            return []

        return None


class RemoveProcessor(FieldProcessor):
    """
    Generic removal processor.

    Removes any field value completely.
    """

    @property
    def action_name(self) -> str:
        return "remove"

    def process(
        self,
        value: Any,
        context: ProcessorContext,
    ) -> Any:
        """Remove value."""
        if isinstance(value, list):
            return []
        return None
