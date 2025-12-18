"""Pydantic models for de-identification configuration."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DeidentificationMode(str, Enum):
    """De-identification operation mode."""

    ANONYMIZATION = "anonymization"
    PSEUDONYMIZATION = "pseudonymization"
    SAFE_HARBOR = "safe_harbor"


class ResourceTier(str, Enum):
    """Resource processing tier."""

    HIGH = "HIGH"
    MIDDLE = "MIDDLE"
    LOW = "LOW"


class FieldAction(str, Enum):
    """Field processing action."""

    HASH = "hash"
    REDACT = "redact"
    REMOVE = "remove"
    GENERALIZE = "generalize"
    DATE_SHIFT = "date_shift"
    REMAP_REFERENCE = "remap_reference"
    NLP_SCRUB = "nlp_scrub"
    KEEP = "keep"


class CryptoConfig(BaseModel):
    """Cryptographic configuration."""

    hash_key: str = Field(description="HMAC-SHA256 secret key")
    algorithm: str = Field(default="hmac-sha256")


class DateShiftConfig(BaseModel):
    """Date shifting configuration."""

    enabled: bool = True
    scope: str = Field(default="patient", description="patient or resource")
    min_days: int = -180
    max_days: int = 180
    preserve_year: bool = False


class GeographicConfig(BaseModel):
    """Geographic generalization configuration."""

    zip_digits: int = Field(default=3, ge=0, le=5)
    remove_street: bool = True
    remove_city: bool = True
    keep_state: bool = True


class FieldRule(BaseModel):
    """Rule for processing a specific field."""

    path: str = Field(description="FHIRPath-like path to field")
    action: FieldAction
    replacement: str | None = None
    format: str | None = None
    keep: list[str] | None = None
    postal_digits: int | None = None


class ResourceConfig(BaseModel):
    """Configuration for a specific resource type."""

    rules: list[FieldRule] = Field(default_factory=list)


class ResourceTiersConfig(BaseModel):
    """Resource tier assignments."""

    HIGH: list[str] = Field(default_factory=list)
    MIDDLE: list[str] = Field(default_factory=list)
    LOW: list[str] = Field(default_factory=list)


class DeidentificationConfig(BaseModel):
    """Main de-identification configuration."""

    version: str = "1.0"
    mode: DeidentificationMode = DeidentificationMode.PSEUDONYMIZATION
    crypto: CryptoConfig
    date_shift: DateShiftConfig = Field(default_factory=DateShiftConfig)
    geographic: GeographicConfig = Field(default_factory=GeographicConfig)
    resource_tiers: ResourceTiersConfig = Field(default_factory=ResourceTiersConfig)
    rules: dict[str, list[FieldRule]] = Field(default_factory=dict)

    def get_tier(self, resource_type: str) -> ResourceTier:
        """Get the processing tier for a resource type."""
        if resource_type in self.resource_tiers.HIGH:
            return ResourceTier.HIGH
        if resource_type in self.resource_tiers.MIDDLE:
            return ResourceTier.MIDDLE
        return ResourceTier.LOW

    def get_rules(self, resource_type: str) -> list[FieldRule]:
        """Get processing rules for a resource type."""
        return self.rules.get(resource_type, [])
