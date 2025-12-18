"""Date generalization processor."""

import hashlib
import re
from datetime import date, datetime, timedelta
from typing import Any

from .base import FieldProcessor, ProcessorContext


class DateGeneralizeProcessor(FieldProcessor):
    """
    Date generalization processor.

    Supports two modes:
    1. Year-only: Reduce date to just the year (HIPAA Safe Harbor)
    2. Date shifting: Shift date by consistent offset per patient

    Examples (year-only mode):
        Input: "1985-07-23"
        Output: "1985"

    Examples (date-shift mode):
        Input: "1985-07-23" (patient offset: +45 days)
        Output: "1985-09-06"
    """

    def __init__(
        self,
        mode: str = "year_only",
        min_days: int = -180,
        max_days: int = 180,
        hash_key: bytes | str = b"",
    ):
        """
        Initialize with generalization settings.

        Args:
            mode: "year_only" or "shift"
            min_days: Minimum shift days (for shift mode).
            max_days: Maximum shift days (for shift mode).
            hash_key: Key for deterministic shift calculation.
        """
        self.mode = mode
        self.min_days = min_days
        self.max_days = max_days

        if isinstance(hash_key, str):
            hash_key = hash_key.encode("utf-8")
        self.hash_key = hash_key

        # Cache for patient-specific shifts
        self._shift_cache: dict[str, int] = {}

    @property
    def action_name(self) -> str:
        return "generalize" if self.mode == "year_only" else "date_shift"

    def process(
        self,
        value: Any,
        context: ProcessorContext,
    ) -> Any:
        """
        Generalize date value(s).

        Handles:
        - ISO date strings (YYYY-MM-DD)
        - ISO datetime strings (YYYY-MM-DDTHH:MM:SS)
        - Partial dates (YYYY, YYYY-MM)
        """
        if value is None:
            return None

        if isinstance(value, str):
            return self._process_date_string(value, context)

        if isinstance(value, list):
            return [self.process(item, context) for item in value]

        return value

    def _process_date_string(self, date_str: str, context: ProcessorContext) -> str:
        """Process a date string."""
        if not date_str:
            return date_str

        if self.mode == "year_only":
            return self._generalize_to_year(date_str)
        else:
            return self._shift_date(date_str, context)

    def _generalize_to_year(self, date_str: str) -> str:
        """
        Reduce date to year only.

        Handles various formats:
        - "1985-07-23" -> "1985"
        - "1985-07-23T10:30:00" -> "1985"
        - "1985-07" -> "1985"
        - "1985" -> "1985"
        """
        # Extract year from start of string
        match = re.match(r"^(\d{4})", date_str)
        if match:
            return match.group(1)
        return date_str

    def _shift_date(self, date_str: str, context: ProcessorContext) -> str:
        """
        Shift date by patient-specific offset.

        The offset is deterministic based on patient ID.
        """
        # Parse the date
        parsed = self._parse_date(date_str)
        if parsed is None:
            return date_str

        # Get shift for this patient
        patient_key = context.patient_id or context.resource_id
        shift_days = self._get_shift_days(patient_key)

        # Apply shift
        shifted = parsed + timedelta(days=shift_days)

        # Format back to original precision
        return self._format_date(shifted, date_str)

    def _get_shift_days(self, key: str) -> int:
        """Get consistent shift for key (cached)."""
        if key not in self._shift_cache:
            # Deterministic shift based on key + secret
            h = hashlib.sha256(self.hash_key + key.encode("utf-8")).digest()
            # Map first 4 bytes to range
            val = int.from_bytes(h[:4], "big")
            shift_range = self.max_days - self.min_days
            if shift_range > 0:
                self._shift_cache[key] = (val % shift_range) + self.min_days
            else:
                self._shift_cache[key] = 0
        return self._shift_cache[key]

    def _parse_date(self, date_str: str) -> date | None:
        """Parse date from various formats."""
        # Try full datetime
        for fmt in [
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%d",
            "%Y-%m",
        ]:
            try:
                dt = datetime.strptime(date_str[:len(fmt.replace("%", ""))], fmt)
                return dt.date()
            except (ValueError, IndexError):
                continue

        # Year only
        if re.match(r"^\d{4}$", date_str):
            return date(int(date_str), 1, 1)

        return None

    def _format_date(self, d: date, original: str) -> str:
        """Format date to match original precision."""
        # Full datetime
        if "T" in original:
            # Preserve time component
            time_part = original.split("T")[1] if "T" in original else ""
            return f"{d.isoformat()}T{time_part}"

        # Full date
        if re.match(r"^\d{4}-\d{2}-\d{2}$", original):
            return d.isoformat()

        # Year-month
        if re.match(r"^\d{4}-\d{2}$", original):
            return d.strftime("%Y-%m")

        # Year only
        return str(d.year)
