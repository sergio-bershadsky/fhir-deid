"""Address generalization processor."""

from typing import Any

from .base import FieldProcessor, ProcessorContext


class AddressGeneralizeProcessor(FieldProcessor):
    """
    Address generalization processor for geographic de-identification.

    Reduces address precision according to HIPAA Safe Harbor:
    - Removes street address lines
    - Optionally removes city
    - Keeps state
    - Truncates postal code to first 3 digits

    Examples:
        Input: {"line": ["123 Main St"], "city": "Boston", "state": "MA", "postalCode": "02138"}
        Output: {"state": "MA", "postalCode": "021"}
    """

    def __init__(
        self,
        zip_digits: int = 3,
        remove_street: bool = True,
        remove_city: bool = True,
        keep_state: bool = True,
        keep_country: bool = True,
    ):
        """
        Initialize with generalization settings.

        Args:
            zip_digits: Number of postal code digits to keep (0-5).
            remove_street: Remove street address lines.
            remove_city: Remove city name.
            keep_state: Keep state/region.
            keep_country: Keep country.
        """
        self.zip_digits = zip_digits
        self.remove_street = remove_street
        self.remove_city = remove_city
        self.keep_state = keep_state
        self.keep_country = keep_country

    @property
    def action_name(self) -> str:
        return "generalize"

    def process(
        self,
        value: Any,
        context: ProcessorContext,
    ) -> Any:
        """
        Generalize address value(s).

        Handles:
        - FHIR Address objects
        - Lists of addresses
        """
        if value is None:
            return None

        if isinstance(value, dict):
            return self._generalize_address(value)

        if isinstance(value, list):
            return [self.process(item, context) for item in value]

        return value

    def _generalize_address(self, address: dict[str, Any]) -> dict[str, Any]:
        """
        Generalize a FHIR Address object.
        """
        result: dict[str, Any] = {}

        # Preserve use (home, work, etc.)
        if "use" in address:
            result["use"] = address["use"]

        # Preserve type (postal, physical, etc.)
        if "type" in address:
            result["type"] = address["type"]

        # Remove text (formatted address)
        # Intentionally not copied

        # Remove or keep street lines
        if not self.remove_street and "line" in address:
            result["line"] = address["line"]
        # If removing, don't include "line" at all

        # Remove or keep city
        if not self.remove_city and "city" in address:
            result["city"] = address["city"]

        # Remove district (county)
        # Intentionally not copied - may be identifying

        # Keep state if configured
        if self.keep_state and "state" in address:
            result["state"] = address["state"]

        # Truncate postal code
        if "postalCode" in address:
            postal = str(address["postalCode"])
            if self.zip_digits > 0:
                # Keep only first N digits
                result["postalCode"] = postal[:self.zip_digits]
            # If zip_digits is 0, don't include postal code

        # Keep country if configured
        if self.keep_country and "country" in address:
            result["country"] = address["country"]

        # Remove period (when address was valid)
        # Intentionally not copied

        return result if result else {}
