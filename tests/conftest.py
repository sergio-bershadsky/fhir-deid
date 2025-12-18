"""Pytest configuration and fixtures."""

import asyncio
import os
from typing import Any, AsyncIterator

import pytest
import pytest_asyncio

from fhir_deid.client.aidbox import AidboxClient
from fhir_deid.config.models import CryptoConfig, DeidentificationConfig
from fhir_deid.deid.engine import DeidentificationEngine


# Environment variables for E2E tests
SOURCE_URL = os.getenv("SOURCE_URL", "http://localhost:8080")
TARGET_URL = os.getenv("TARGET_URL", "http://localhost:8081")
SOURCE_AUTH = ("root", os.getenv("SOURCE_SECRET", "secret"))
TARGET_AUTH = ("root", os.getenv("TARGET_SECRET", "secret"))


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def sample_patient() -> dict[str, Any]:
    """Sample Patient resource with PHI."""
    return {
        "resourceType": "Patient",
        "id": "test-patient-001",
        "identifier": [
            {
                "system": "http://hospital.org/mrn",
                "value": "MRN-123456",
            },
            {
                "system": "http://hl7.org/fhir/sid/us-ssn",
                "value": "123-45-6789",
            },
        ],
        "name": [
            {
                "use": "official",
                "family": "Smith",
                "given": ["John", "William"],
            }
        ],
        "birthDate": "1985-07-23",
        "gender": "male",
        "telecom": [
            {"system": "phone", "value": "555-123-4567", "use": "home"},
            {"system": "email", "value": "john.smith@example.com"},
        ],
        "address": [
            {
                "use": "home",
                "line": ["123 Main Street", "Apt 4B"],
                "city": "Boston",
                "state": "MA",
                "postalCode": "02138",
                "country": "USA",
            }
        ],
    }


@pytest.fixture
def sample_observation(sample_patient: dict[str, Any]) -> dict[str, Any]:
    """Sample Observation resource referencing the patient."""
    return {
        "resourceType": "Observation",
        "id": "test-obs-001",
        "status": "final",
        "code": {
            "coding": [
                {
                    "system": "http://loinc.org",
                    "code": "29463-7",
                    "display": "Body Weight",
                }
            ]
        },
        "subject": {
            "reference": f"Patient/{sample_patient['id']}",
            "display": "John Smith",
        },
        "effectiveDateTime": "2024-01-15T10:30:00Z",
        "valueQuantity": {
            "value": 70.5,
            "unit": "kg",
            "system": "http://unitsofmeasure.org",
            "code": "kg",
        },
        "performer": [
            {
                "reference": "Practitioner/dr-jones",
                "display": "Dr. Jones",
            }
        ],
    }


@pytest.fixture
def sample_encounter(sample_patient: dict[str, Any]) -> dict[str, Any]:
    """Sample Encounter resource."""
    return {
        "resourceType": "Encounter",
        "id": "test-enc-001",
        "status": "finished",
        "class": {
            "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
            "code": "AMB",
            "display": "ambulatory",
        },
        "subject": {
            "reference": f"Patient/{sample_patient['id']}",
            "display": "John Smith",
        },
        "period": {
            "start": "2024-01-15T09:00:00Z",
            "end": "2024-01-15T11:00:00Z",
        },
    }


@pytest.fixture
def deid_config() -> DeidentificationConfig:
    """De-identification configuration for tests."""
    return DeidentificationConfig(
        crypto=CryptoConfig(hash_key="test-secret-key-12345"),
    )


@pytest.fixture
def deid_engine(deid_config: DeidentificationConfig) -> DeidentificationEngine:
    """De-identification engine instance."""
    return DeidentificationEngine(deid_config)


@pytest_asyncio.fixture
async def source_client() -> AsyncIterator[AidboxClient]:
    """Aidbox client for source server."""
    client = AidboxClient(
        base_url=SOURCE_URL,
        basic_auth=SOURCE_AUTH,
    )
    yield client
    await client.close()


@pytest_asyncio.fixture
async def target_client() -> AsyncIterator[AidboxClient]:
    """Aidbox client for target server."""
    client = AidboxClient(
        base_url=TARGET_URL,
        basic_auth=TARGET_AUTH,
    )
    yield client
    await client.close()
