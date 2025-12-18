"""Configuration loading utilities."""

import os
import re
from pathlib import Path

import yaml

from .models import DeidentificationConfig, FieldAction, FieldRule


def _substitute_env_vars(value: str) -> str:
    """Substitute environment variables in string values."""
    pattern = r"\$\{([^}]+)\}"

    def replacer(match: re.Match[str]) -> str:
        var_name = match.group(1)
        return os.environ.get(var_name, match.group(0))

    return re.sub(pattern, replacer, value)


def _process_env_vars(obj: dict | list | str | None) -> dict | list | str | None:
    """Recursively process environment variables in config."""
    if isinstance(obj, dict):
        return {k: _process_env_vars(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_process_env_vars(item) for item in obj]
    if isinstance(obj, str):
        return _substitute_env_vars(obj)
    return obj


def load_config(config_path: Path | str) -> DeidentificationConfig:
    """
    Load de-identification configuration from YAML file.

    Args:
        config_path: Path to YAML configuration file.

    Returns:
        Validated DeidentificationConfig object.

    Raises:
        FileNotFoundError: If config file doesn't exist.
        ValidationError: If config is invalid.
    """
    config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path) as f:
        raw_config = yaml.safe_load(f)

    # Process environment variables
    processed_config = _process_env_vars(raw_config)

    # Convert rules format from YAML to Pydantic models
    if "rules" in processed_config:
        rules_dict = {}
        for resource_type, rules_list in processed_config["rules"].items():
            rules_dict[resource_type] = [
                FieldRule(**rule) if isinstance(rule, dict) else rule
                for rule in rules_list
            ]
        processed_config["rules"] = rules_dict

    return DeidentificationConfig(**processed_config)


def get_default_config() -> DeidentificationConfig:
    """Get default HIPAA Safe Harbor configuration."""
    default_path = Path(__file__).parent / "default_rules.yaml"
    if default_path.exists():
        return load_config(default_path)

    # Fallback to minimal config
    return DeidentificationConfig(
        crypto={"hash_key": os.environ.get("DEID_HASH_KEY", "default_dev_key")},
        resource_tiers={
            "HIGH": ["Patient", "Practitioner", "RelatedPerson", "Organization", "Location"],
            "MIDDLE": [
                "Encounter", "Observation", "Condition", "DiagnosticReport",
                "MedicationRequest", "Procedure", "AllergyIntolerance",
                "CarePlan", "Coverage", "Appointment"
            ],
            "LOW": [
                "Device", "Goal", "Task", "Consent", "DocumentReference",
                "Specimen", "Immunization", "ServiceRequest"
            ],
        },
    )
