"""End-to-end tests for de-identification pipeline.

These tests require running Aidbox instances:
    docker compose -f docker-compose.e2e.yaml up -d

Run tests:
    pytest tests/e2e/ -v
"""

import re
from typing import Any

import pytest

from fhir_deid.client.aidbox import AidboxClient
from fhir_deid.config.models import CryptoConfig, DeidentificationConfig
from fhir_deid.deid.engine import DeidentificationEngine
from fhir_deid.pipeline.batch import BatchPipeline, PipelineConfig


def is_hex_hash(value: str, min_length: int = 8) -> bool:
    """Check if value looks like a hex hash."""
    return bool(re.match(r"^[a-f0-9]+$", value.lower()) and len(value) >= min_length)


class TestDeidentificationEngine:
    """Tests for de-identification engine processing."""

    def test_patient_id_is_hashed(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
    ):
        """Patient ID should be hashed to a pseudonym."""
        result = deid_engine.process_resource(sample_patient)

        assert result.new_id != sample_patient["id"]
        assert is_hex_hash(result.new_id)
        assert result.resource["id"] == result.new_id

    def test_patient_identifiers_are_hashed(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
    ):
        """Patient identifiers should be hashed."""
        result = deid_engine.process_resource(sample_patient)

        for i, identifier in enumerate(result.resource.get("identifier", [])):
            original_value = sample_patient["identifier"][i]["value"]
            assert identifier["value"] != original_value
            assert is_hex_hash(identifier["value"])

    def test_patient_name_is_redacted(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
    ):
        """Patient name should be redacted."""
        result = deid_engine.process_resource(sample_patient)

        for name in result.resource.get("name", []):
            assert name.get("family") == "[REDACTED]"
            for given in name.get("given", []):
                assert given == "[REDACTED]"

    def test_patient_birthdate_is_year_only(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
    ):
        """Patient birthDate should be reduced to year only."""
        result = deid_engine.process_resource(sample_patient)

        birthdate = result.resource.get("birthDate")
        assert birthdate == "1985"

    def test_patient_telecom_is_removed(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
    ):
        """Patient telecom should be removed."""
        result = deid_engine.process_resource(sample_patient)

        # Telecom should be empty or not present
        assert not result.resource.get("telecom")

    def test_patient_address_is_generalized(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
    ):
        """Patient address should be generalized (state + ZIP3)."""
        result = deid_engine.process_resource(sample_patient)

        for address in result.resource.get("address", []):
            # Street lines should be removed
            assert "line" not in address

            # City should be removed
            assert "city" not in address

            # State should be preserved
            assert address.get("state") == "MA"

            # Postal code should be truncated to 3 digits
            assert address.get("postalCode") == "021"

            # Country should be preserved
            assert address.get("country") == "USA"

    def test_observation_subject_reference_is_remapped(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
        sample_observation: dict[str, Any],
    ):
        """Observation subject reference should point to hashed patient ID."""
        # Process patient first to get the new ID
        patient_result = deid_engine.process_resource(sample_patient)
        patient_new_id = patient_result.new_id

        # Process observation
        obs_result = deid_engine.process_resource(sample_observation)

        # Subject reference should be remapped
        subject = obs_result.resource.get("subject", {})
        expected_ref = f"Patient/{patient_new_id}"

        assert subject.get("reference") == expected_ref

        # Display should be removed (contains PHI)
        assert "display" not in subject

    def test_observation_performer_reference_is_remapped(
        self,
        deid_engine: DeidentificationEngine,
        sample_observation: dict[str, Any],
    ):
        """Observation performer references should be remapped."""
        result = deid_engine.process_resource(sample_observation)

        performers = result.resource.get("performer", [])
        assert len(performers) > 0

        for performer in performers:
            ref = performer.get("reference", "")
            # Should start with Practitioner/ and have a hashed ID
            assert ref.startswith("Practitioner/")
            practitioner_id = ref.split("/")[1]
            assert is_hex_hash(practitioner_id)

            # Display should be removed
            assert "display" not in performer

    def test_encounter_reference_consistency(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
        sample_encounter: dict[str, Any],
    ):
        """Encounter subject reference should match processed patient ID."""
        # Process both
        patient_result = deid_engine.process_resource(sample_patient)
        encounter_result = deid_engine.process_resource(sample_encounter)

        # References should match
        expected_ref = f"Patient/{patient_result.new_id}"
        actual_ref = encounter_result.resource.get("subject", {}).get("reference")

        assert actual_ref == expected_ref

    def test_consistent_hashing(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
    ):
        """Same input should produce same output (deterministic)."""
        result1 = deid_engine.process_resource(sample_patient)
        result2 = deid_engine.process_resource(sample_patient)

        assert result1.new_id == result2.new_id

    def test_gender_is_preserved(
        self,
        deid_engine: DeidentificationEngine,
        sample_patient: dict[str, Any],
    ):
        """Non-PHI fields like gender should be preserved."""
        result = deid_engine.process_resource(sample_patient)

        assert result.resource.get("gender") == sample_patient["gender"]


@pytest.mark.asyncio
class TestAidboxIntegration:
    """Integration tests with Aidbox servers.

    These tests require running Aidbox instances.
    Skip if not available.
    """

    async def test_source_connection(self, source_client: AidboxClient):
        """Test connection to source Aidbox."""
        health = await source_client.health_check()
        assert health.get("status") in ("pass", "ok", None) or "error" not in health

    async def test_target_connection(self, target_client: AidboxClient):
        """Test connection to target Aidbox."""
        health = await target_client.health_check()
        assert health.get("status") in ("pass", "ok", None) or "error" not in health

    async def test_create_and_retrieve_patient(
        self,
        source_client: AidboxClient,
        sample_patient: dict[str, Any],
    ):
        """Test creating and retrieving a patient from source."""
        # Create patient
        created = await source_client.update_resource(sample_patient)
        assert created["id"] == sample_patient["id"]

        # Retrieve patient
        retrieved = await source_client.get_resource("Patient", sample_patient["id"])
        assert retrieved["id"] == sample_patient["id"]

        # Cleanup
        await source_client.delete_resource("Patient", sample_patient["id"])


@pytest.mark.asyncio
class TestFullPipeline:
    """Full pipeline tests (export -> de-identify -> import).

    These tests require running Aidbox instances and may take longer.
    """

    async def test_pipeline_direct_mode(
        self,
        source_client: AidboxClient,
        target_client: AidboxClient,
        sample_patient: dict[str, Any],
        sample_observation: dict[str, Any],
        deid_config: DeidentificationConfig,
    ):
        """Test pipeline in direct mode (no export, just de-identify and import)."""
        # Create test data in source (for verification)
        await source_client.update_resource(sample_patient)
        await source_client.update_resource(sample_observation)

        try:
            # Create pipeline
            pipeline_config = PipelineConfig(
                source_url="http://localhost:8080",
                source_basic_auth=("root", "secret"),
                target_url="http://localhost:8081",
                target_basic_auth=("root", "secret"),
            )

            pipeline = BatchPipeline(pipeline_config, deid_config)

            # Run in direct mode
            result = await pipeline.run_direct([sample_patient, sample_observation])

            assert result.success
            assert result.resources_imported == 2

            # Verify de-identified patient in target
            # First, find the patient (ID is hashed)
            search_result = await target_client.search("Patient", {"_count": "10"})

            patients = [
                e.get("resource", e)
                for e in search_result.get("entry", [])
                if e.get("resource", e).get("resourceType") == "Patient"
            ]

            assert len(patients) >= 1

            # Find our patient (by checking it has redacted name)
            deid_patient = None
            for p in patients:
                names = p.get("name", [])
                if names and names[0].get("family") == "[REDACTED]":
                    deid_patient = p
                    break

            assert deid_patient is not None

            # Verify de-identification
            assert deid_patient["id"] != sample_patient["id"]
            assert is_hex_hash(deid_patient["id"])
            assert deid_patient["birthDate"] == "1985"
            assert not deid_patient.get("telecom")

            # Verify observation references the correct patient
            obs_search = await target_client.search("Observation", {"_count": "10"})
            observations = [
                e.get("resource", e)
                for e in obs_search.get("entry", [])
                if e.get("resource", e).get("resourceType") == "Observation"
            ]

            if observations:
                deid_obs = observations[0]
                subject_ref = deid_obs.get("subject", {}).get("reference", "")
                assert subject_ref == f"Patient/{deid_patient['id']}"

        finally:
            # Cleanup source
            try:
                await source_client.delete_resource("Patient", sample_patient["id"])
                await source_client.delete_resource("Observation", sample_observation["id"])
            except Exception:
                pass

            # Cleanup target (need to find by searching since IDs are hashed)
            try:
                search_result = await target_client.search("Patient", {"_count": "100"})
                for entry in search_result.get("entry", []):
                    resource = entry.get("resource", entry)
                    await target_client.delete_resource("Patient", resource["id"])

                search_result = await target_client.search("Observation", {"_count": "100"})
                for entry in search_result.get("entry", []):
                    resource = entry.get("resource", entry)
                    await target_client.delete_resource("Observation", resource["id"])
            except Exception:
                pass
