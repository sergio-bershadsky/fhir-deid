"""De-identification engine - orchestrates all processors."""

from dataclasses import dataclass, field
from typing import Any

from ..config.models import DeidentificationConfig, FieldAction
from .mapping.id_mapper import IDMapper
from .processors.address import AddressGeneralizeProcessor
from .processors.base import FieldProcessor, ProcessorContext, ProcessorResult
from .processors.date import DateGeneralizeProcessor
from .processors.identifier import IdentifierHashProcessor
from .processors.name import NameRedactProcessor
from .processors.reference import ReferenceRemapProcessor
from .processors.telecom import PhotoRemoveProcessor, RemoveProcessor, TelecomRemoveProcessor
from .router import ResourceRouter, Tier


@dataclass
class AuditEntry:
    """Audit log entry for a field transformation."""

    resource_type: str
    resource_id: str
    field_path: str
    action: str
    original_hash: str | None = None  # Hash of original value for verification


@dataclass
class EngineStats:
    """Statistics for de-identification run."""

    resources_processed: int = 0
    fields_processed: int = 0
    by_resource_type: dict[str, int] = field(default_factory=dict)
    by_action: dict[str, int] = field(default_factory=dict)


class DeidentificationEngine:
    """
    De-identification engine for FHIR resources.

    Orchestrates processors based on resource tier:
    - HIGH tier: Full de-identification (Patient, Practitioner, etc.)
    - MIDDLE tier: References + sensitive fields (Observation, Condition, etc.)
    - LOW tier: References only (Device, Goal, etc.)

    Example:
        config = load_config("config.yaml")
        engine = DeidentificationEngine(config)

        # Process a single resource
        result = engine.process_resource(patient_resource)
        de_identified = result.resource

        # Process a batch
        results = engine.process_batch(resources)
    """

    # Fields to process for HIGH tier resources
    HIGH_TIER_FIELDS = {
        "Patient": {
            "id": FieldAction.HASH,
            "identifier": FieldAction.HASH,
            "name": FieldAction.REDACT,
            "telecom": FieldAction.REMOVE,
            "birthDate": FieldAction.GENERALIZE,
            "address": FieldAction.GENERALIZE,
            "photo": FieldAction.REMOVE,
            "contact": FieldAction.REDACT,
            "managingOrganization": FieldAction.REMAP_REFERENCE,
            "generalPractitioner": FieldAction.REMAP_REFERENCE,
            "link": FieldAction.REMAP_REFERENCE,
        },
        "Practitioner": {
            "id": FieldAction.HASH,
            "identifier": FieldAction.HASH,
            "name": FieldAction.REDACT,
            "telecom": FieldAction.REMOVE,
            "address": FieldAction.GENERALIZE,
            "birthDate": FieldAction.GENERALIZE,
            "photo": FieldAction.REMOVE,
            "qualification": FieldAction.KEEP,
        },
        "RelatedPerson": {
            "id": FieldAction.HASH,
            "identifier": FieldAction.HASH,
            "patient": FieldAction.REMAP_REFERENCE,
            "name": FieldAction.REDACT,
            "telecom": FieldAction.REMOVE,
            "address": FieldAction.GENERALIZE,
            "birthDate": FieldAction.GENERALIZE,
            "photo": FieldAction.REMOVE,
        },
        "Person": {
            "id": FieldAction.HASH,
            "identifier": FieldAction.HASH,
            "name": FieldAction.REDACT,
            "telecom": FieldAction.REMOVE,
            "address": FieldAction.GENERALIZE,
            "birthDate": FieldAction.GENERALIZE,
            "photo": FieldAction.REMOVE,
            "link": FieldAction.REMAP_REFERENCE,
        },
        "Organization": {
            "id": FieldAction.HASH,
            "identifier": FieldAction.HASH,
            "name": FieldAction.REDACT,
            "telecom": FieldAction.REMOVE,
            "address": FieldAction.GENERALIZE,
            "partOf": FieldAction.REMAP_REFERENCE,
            "contact": FieldAction.REDACT,
        },
        "Location": {
            "id": FieldAction.HASH,
            "identifier": FieldAction.HASH,
            "name": FieldAction.REDACT,
            "telecom": FieldAction.REMOVE,
            "address": FieldAction.GENERALIZE,
            "managingOrganization": FieldAction.REMAP_REFERENCE,
            "partOf": FieldAction.REMAP_REFERENCE,
        },
    }

    # Fields containing references to remap (common across tiers)
    REFERENCE_FIELDS = {
        "subject",
        "patient",
        "performer",
        "recorder",
        "asserter",
        "author",
        "requester",
        "sender",
        "recipient",
        "participant",
        "individual",
        "actor",
        "agent",
        "owner",
        "custodian",
        "organization",
        "managingOrganization",
        "provider",
        "insurer",
        "payor",
        "careTeam",
        "generalPractitioner",
        "encounter",
        "episodeOfCare",
        "basedOn",
        "partOf",
        "context",
        "location",
        "device",
        "specimen",
        "focus",
        "reasonReference",
        "supportingInfo",
        "derivedFrom",
        "hasMember",
        "result",
    }

    # Sensitive fields in MIDDLE tier resources
    MIDDLE_TIER_SENSITIVE = {
        "text",  # Narrative may contain PHI
        "note",  # Notes may contain PHI
        "comment",
    }

    def __init__(self, config: DeidentificationConfig):
        """
        Initialize engine with configuration.

        Args:
            config: De-identification configuration.
        """
        self.config = config
        self.id_mapper = IDMapper(hash_key=config.crypto.hash_key)
        self.router = ResourceRouter(config.resource_tiers)
        self.stats = EngineStats()

        # Initialize processors
        self._init_processors()

    def _init_processors(self) -> None:
        """Initialize all field processors."""
        self.processors: dict[FieldAction, FieldProcessor] = {
            FieldAction.HASH: IdentifierHashProcessor(
                hash_key=self.config.crypto.hash_key
            ),
            FieldAction.REDACT: NameRedactProcessor(),
            FieldAction.REMOVE: RemoveProcessor(),
            FieldAction.GENERALIZE: AddressGeneralizeProcessor(
                zip_digits=self.config.geographic.zip_digits,
                remove_street=self.config.geographic.remove_street,
                remove_city=self.config.geographic.remove_city,
                keep_state=self.config.geographic.keep_state,
            ),
            FieldAction.DATE_SHIFT: DateGeneralizeProcessor(
                mode="shift" if self.config.date_shift.enabled else "year_only",
                min_days=self.config.date_shift.min_days,
                max_days=self.config.date_shift.max_days,
                hash_key=self.config.crypto.hash_key,
            ),
            FieldAction.REMAP_REFERENCE: ReferenceRemapProcessor(self.id_mapper),
        }

        # Specialized processors
        self.telecom_processor = TelecomRemoveProcessor()
        self.photo_processor = PhotoRemoveProcessor()
        self.date_processor = DateGeneralizeProcessor(
            mode="year_only",
            hash_key=self.config.crypto.hash_key,
        )
        self.reference_processor = ReferenceRemapProcessor(self.id_mapper)

    def process_resource(self, resource: dict[str, Any]) -> ProcessorResult:
        """
        Process a single FHIR resource.

        Args:
            resource: FHIR resource as dictionary.

        Returns:
            ProcessorResult with de-identified resource.
        """
        resource_type = resource.get("resourceType", "")
        original_id = resource.get("id", "")

        # Get processing tier
        tier = self.router.get_tier(resource_type)

        # Create a copy to modify
        result = dict(resource)

        # Get patient ID for date shifting context
        patient_id = self._extract_patient_id(resource)

        # Create processing context
        context = ProcessorContext(
            resource_type=resource_type,
            resource_id=original_id,
            patient_id=patient_id,
        )

        # Track processed fields
        fields_processed: list[str] = []
        audit_entries: list[dict[str, Any]] = []

        # Process based on tier
        if tier == Tier.HIGH:
            result, fields_processed, audit_entries = self._process_high_tier(
                result, context
            )
        elif tier == Tier.MIDDLE:
            result, fields_processed, audit_entries = self._process_middle_tier(
                result, context
            )
        else:  # LOW
            result, fields_processed, audit_entries = self._process_low_tier(
                result, context
            )

        # Always hash the resource ID
        new_id = self.id_mapper.get_pseudonym(resource_type, original_id)
        result["id"] = new_id

        # Update stats
        self._update_stats(resource_type, fields_processed)

        return ProcessorResult(
            resource=result,
            original_id=original_id,
            new_id=new_id,
            fields_processed=fields_processed,
            audit_entries=audit_entries,
        )

    def _process_high_tier(
        self,
        resource: dict[str, Any],
        context: ProcessorContext,
    ) -> tuple[dict[str, Any], list[str], list[dict[str, Any]]]:
        """Process HIGH tier resource (full de-identification)."""
        fields_processed: list[str] = []
        audit_entries: list[dict[str, Any]] = []

        resource_type = context.resource_type
        field_actions = self.HIGH_TIER_FIELDS.get(resource_type, {})

        for field_name, action in field_actions.items():
            if field_name not in resource:
                continue

            if action == FieldAction.KEEP:
                continue

            context.field_path = field_name
            original_value = resource[field_name]

            # Apply the appropriate processor
            if action == FieldAction.HASH:
                if field_name == "identifier":
                    processor = self.processors[FieldAction.HASH]
                    resource[field_name] = processor.process(original_value, context)
                elif field_name == "id":
                    # ID is handled separately
                    continue
            elif action == FieldAction.REDACT:
                processor = self.processors[FieldAction.REDACT]
                resource[field_name] = processor.process(original_value, context)
            elif action == FieldAction.REMOVE:
                if field_name == "telecom":
                    resource[field_name] = self.telecom_processor.process(
                        original_value, context
                    )
                elif field_name == "photo":
                    resource[field_name] = self.photo_processor.process(
                        original_value, context
                    )
                else:
                    processor = self.processors[FieldAction.REMOVE]
                    resource[field_name] = processor.process(original_value, context)
            elif action == FieldAction.GENERALIZE:
                if field_name in ("birthDate",):
                    resource[field_name] = self.date_processor.process(
                        original_value, context
                    )
                elif field_name == "address":
                    processor = self.processors[FieldAction.GENERALIZE]
                    resource[field_name] = processor.process(original_value, context)
            elif action == FieldAction.REMAP_REFERENCE:
                resource[field_name] = self.reference_processor.process(
                    original_value, context
                )

            fields_processed.append(field_name)
            audit_entries.append({
                "field": field_name,
                "action": action.value,
                "resource_type": resource_type,
            })

        # Remove empty values
        resource = self._clean_empty_fields(resource)

        return resource, fields_processed, audit_entries

    def _process_middle_tier(
        self,
        resource: dict[str, Any],
        context: ProcessorContext,
    ) -> tuple[dict[str, Any], list[str], list[dict[str, Any]]]:
        """Process MIDDLE tier resource (references + sensitive fields)."""
        fields_processed: list[str] = []
        audit_entries: list[dict[str, Any]] = []

        # Process all reference fields
        for field_name in self.REFERENCE_FIELDS:
            if field_name in resource:
                context.field_path = field_name
                original_value = resource[field_name]
                resource[field_name] = self.reference_processor.process(
                    original_value, context
                )
                fields_processed.append(field_name)
                audit_entries.append({
                    "field": field_name,
                    "action": "remap_reference",
                    "resource_type": context.resource_type,
                })

        # Process nested references (in arrays like performer, participant)
        resource = self._process_nested_references(resource, context, fields_processed, audit_entries)

        # Remove sensitive text fields
        for field_name in self.MIDDLE_TIER_SENSITIVE:
            if field_name in resource:
                context.field_path = field_name
                # For now, remove text/narrative - NLP processing can be added later
                resource[field_name] = self.processors[FieldAction.REMOVE].process(
                    resource[field_name], context
                )
                fields_processed.append(field_name)
                audit_entries.append({
                    "field": field_name,
                    "action": "remove",
                    "resource_type": context.resource_type,
                })

        return resource, fields_processed, audit_entries

    def _process_low_tier(
        self,
        resource: dict[str, Any],
        context: ProcessorContext,
    ) -> tuple[dict[str, Any], list[str], list[dict[str, Any]]]:
        """Process LOW tier resource (references only)."""
        fields_processed: list[str] = []
        audit_entries: list[dict[str, Any]] = []

        # Only process reference fields
        for field_name in self.REFERENCE_FIELDS:
            if field_name in resource:
                context.field_path = field_name
                original_value = resource[field_name]
                resource[field_name] = self.reference_processor.process(
                    original_value, context
                )
                fields_processed.append(field_name)
                audit_entries.append({
                    "field": field_name,
                    "action": "remap_reference",
                    "resource_type": context.resource_type,
                })

        # Process nested references
        resource = self._process_nested_references(resource, context, fields_processed, audit_entries)

        return resource, fields_processed, audit_entries

    def _process_nested_references(
        self,
        resource: dict[str, Any],
        context: ProcessorContext,
        fields_processed: list[str],
        audit_entries: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Process references nested in arrays and objects."""
        # Common patterns for nested references
        nested_patterns = [
            ("performer", "actor"),
            ("participant", "individual"),
            ("participant", "actor"),
            ("careTeam", None),  # Direct reference array
            ("contained", None),  # Process contained resources
        ]

        for outer_field, inner_field in nested_patterns:
            if outer_field not in resource:
                continue

            value = resource[outer_field]

            if isinstance(value, list):
                for i, item in enumerate(value):
                    if isinstance(item, dict):
                        if inner_field and inner_field in item:
                            context.field_path = f"{outer_field}[{i}].{inner_field}"
                            item[inner_field] = self.reference_processor.process(
                                item[inner_field], context
                            )
                        elif "reference" in item:
                            # Direct reference object in array
                            context.field_path = f"{outer_field}[{i}]"
                            resource[outer_field][i] = self.reference_processor.process(
                                item, context
                            )

        return resource

    def _extract_patient_id(self, resource: dict[str, Any]) -> str | None:
        """Extract patient ID from resource for context."""
        # Direct patient reference
        if resource.get("resourceType") == "Patient":
            return resource.get("id")

        # Subject reference
        subject = resource.get("subject", {})
        if isinstance(subject, dict):
            ref = subject.get("reference", "")
            if ref.startswith("Patient/"):
                return ref.split("/")[1]
        elif isinstance(subject, str) and subject.startswith("Patient/"):
            return subject.split("/")[1]

        # Patient reference
        patient = resource.get("patient", {})
        if isinstance(patient, dict):
            ref = patient.get("reference", "")
            if ref.startswith("Patient/"):
                return ref.split("/")[1]
        elif isinstance(patient, str) and patient.startswith("Patient/"):
            return patient.split("/")[1]

        return None

    def _clean_empty_fields(self, resource: dict[str, Any]) -> dict[str, Any]:
        """Remove empty arrays and None values."""
        cleaned = {}
        for key, value in resource.items():
            if value is None:
                continue
            if isinstance(value, list) and len(value) == 0:
                continue
            if isinstance(value, dict) and len(value) == 0:
                continue
            cleaned[key] = value
        return cleaned

    def _update_stats(self, resource_type: str, fields: list[str]) -> None:
        """Update processing statistics."""
        self.stats.resources_processed += 1
        self.stats.fields_processed += len(fields)

        if resource_type not in self.stats.by_resource_type:
            self.stats.by_resource_type[resource_type] = 0
        self.stats.by_resource_type[resource_type] += 1

    def process_batch(
        self,
        resources: list[dict[str, Any]],
    ) -> list[ProcessorResult]:
        """
        Process a batch of FHIR resources.

        Args:
            resources: List of FHIR resources.

        Returns:
            List of ProcessorResults.
        """
        return [self.process_resource(r) for r in resources]

    def get_stats(self) -> EngineStats:
        """Get processing statistics."""
        return self.stats

    def reset_stats(self) -> None:
        """Reset processing statistics."""
        self.stats = EngineStats()
