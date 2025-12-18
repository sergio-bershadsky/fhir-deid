"""Resource routing by de-identification tier."""

from enum import Enum

from ..config.models import ResourceTiersConfig


class Tier(Enum):
    """Resource processing tier."""

    HIGH = "HIGH"      # Full de-identification
    MIDDLE = "MIDDLE"  # References + sensitive fields
    LOW = "LOW"        # References only


# Default tier assignments based on HIPAA Safe Harbor
DEFAULT_HIGH_TIER = {
    "Patient",
    "Practitioner",
    "RelatedPerson",
    "Person",
    "Organization",
    "Location",
}

DEFAULT_MIDDLE_TIER = {
    "Encounter",
    "Observation",
    "Condition",
    "DiagnosticReport",
    "MedicationRequest",
    "MedicationAdministration",
    "MedicationStatement",
    "Procedure",
    "AllergyIntolerance",
    "CarePlan",
    "CareTeam",
    "Coverage",
    "Claim",
    "ExplanationOfBenefit",
    "Appointment",
    "Communication",
    "CommunicationRequest",
}

DEFAULT_LOW_TIER = {
    "Device",
    "Goal",
    "Task",
    "Consent",
    "DocumentReference",
    "Specimen",
    "Immunization",
    "ServiceRequest",
    "PractitionerRole",
    "HealthcareService",
    "Schedule",
    "Slot",
    "Bundle",
    "Binary",
    "Media",
}


class ResourceRouter:
    """
    Routes FHIR resources to appropriate processing tier.

    The tier determines what level of de-identification is applied:
    - HIGH: Full de-identification of all PII fields
    - MIDDLE: Reference anonymization + sensitive field processing
    - LOW: Reference updates only

    Example:
        router = ResourceRouter()
        tier = router.get_tier("Patient")  # Returns Tier.HIGH
        tier = router.get_tier("Observation")  # Returns Tier.MIDDLE
        tier = router.get_tier("Device")  # Returns Tier.LOW
    """

    def __init__(self, tier_config: ResourceTiersConfig | None = None):
        """
        Initialize router with tier configuration.

        Args:
            tier_config: Optional custom tier assignments.
                        Uses defaults if not provided.
        """
        self._tier_map: dict[str, Tier] = {}
        self._build_tier_map(tier_config)

    def _build_tier_map(self, tier_config: ResourceTiersConfig | None) -> None:
        """Build lookup map from resource type to tier."""
        # Start with defaults
        for resource_type in DEFAULT_HIGH_TIER:
            self._tier_map[resource_type] = Tier.HIGH

        for resource_type in DEFAULT_MIDDLE_TIER:
            self._tier_map[resource_type] = Tier.MIDDLE

        for resource_type in DEFAULT_LOW_TIER:
            self._tier_map[resource_type] = Tier.LOW

        # Override with custom config
        if tier_config:
            for resource_type in tier_config.HIGH:
                self._tier_map[resource_type] = Tier.HIGH

            for resource_type in tier_config.MIDDLE:
                self._tier_map[resource_type] = Tier.MIDDLE

            for resource_type in tier_config.LOW:
                self._tier_map[resource_type] = Tier.LOW

    def get_tier(self, resource_type: str) -> Tier:
        """
        Determine processing tier for resource type.

        Unknown resource types default to LOW tier (safest default
        as it still processes references).

        Args:
            resource_type: FHIR resource type name.

        Returns:
            Processing tier for the resource.
        """
        return self._tier_map.get(resource_type, Tier.LOW)

    def is_high_tier(self, resource_type: str) -> bool:
        """Check if resource type is HIGH tier."""
        return self.get_tier(resource_type) == Tier.HIGH

    def is_middle_tier(self, resource_type: str) -> bool:
        """Check if resource type is MIDDLE tier."""
        return self.get_tier(resource_type) == Tier.MIDDLE

    def is_low_tier(self, resource_type: str) -> bool:
        """Check if resource type is LOW tier."""
        return self.get_tier(resource_type) == Tier.LOW

    def get_all_by_tier(self, tier: Tier) -> set[str]:
        """
        Get all resource types for a specific tier.

        Args:
            tier: The tier to query.

        Returns:
            Set of resource type names.
        """
        return {rt for rt, t in self._tier_map.items() if t == tier}
