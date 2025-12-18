"""Unit tests for de-identification processors."""

import pytest

from fhir_deid.deid.processors.base import ProcessorContext
from fhir_deid.deid.processors.identifier import IdentifierHashProcessor
from fhir_deid.deid.processors.name import NameRedactProcessor
from fhir_deid.deid.processors.address import AddressGeneralizeProcessor
from fhir_deid.deid.processors.date import DateGeneralizeProcessor
from fhir_deid.deid.processors.telecom import TelecomRemoveProcessor, RemoveProcessor
from fhir_deid.deid.processors.reference import ReferenceRemapProcessor
from fhir_deid.deid.mapping.id_mapper import IDMapper


@pytest.fixture
def context() -> ProcessorContext:
    """Default processing context."""
    return ProcessorContext(
        resource_type="Patient",
        resource_id="test-123",
        patient_id="test-123",
    )


class TestIdentifierHashProcessor:
    """Tests for identifier hashing."""

    @pytest.fixture
    def processor(self) -> IdentifierHashProcessor:
        return IdentifierHashProcessor(hash_key="test-secret-key")

    def test_simple_identifier(self, processor: IdentifierHashProcessor, context: ProcessorContext):
        """Test hashing a simple identifier."""
        identifier = {"system": "http://hospital.org/mrn", "value": "MRN-123"}
        result = processor.process(identifier, context)

        assert result["system"] == identifier["system"]
        assert result["value"] != identifier["value"]
        assert len(result["value"]) == 16  # Default truncation

    def test_identifier_list(self, processor: IdentifierHashProcessor, context: ProcessorContext):
        """Test hashing a list of identifiers."""
        identifiers = [
            {"system": "http://hospital.org/mrn", "value": "MRN-123"},
            {"system": "http://hl7.org/fhir/sid/us-ssn", "value": "123-45-6789"},
        ]
        result = processor.process(identifiers, context)

        assert len(result) == 2
        assert result[0]["value"] != identifiers[0]["value"]
        assert result[1]["value"] != identifiers[1]["value"]

    def test_deterministic_hashing(self, processor: IdentifierHashProcessor, context: ProcessorContext):
        """Same input produces same output."""
        identifier = {"system": "http://hospital.org/mrn", "value": "MRN-123"}

        result1 = processor.process(identifier, context)
        result2 = processor.process(identifier, context)

        assert result1["value"] == result2["value"]

    def test_none_value(self, processor: IdentifierHashProcessor, context: ProcessorContext):
        """None input returns None."""
        assert processor.process(None, context) is None


class TestNameRedactProcessor:
    """Tests for name redaction."""

    @pytest.fixture
    def processor(self) -> NameRedactProcessor:
        return NameRedactProcessor()

    def test_human_name_object(self, processor: NameRedactProcessor, context: ProcessorContext):
        """Test redacting a FHIR HumanName object."""
        name = {
            "use": "official",
            "family": "Smith",
            "given": ["John", "William"],
            "prefix": ["Dr."],
        }
        result = processor.process(name, context)

        assert result["use"] == "official"  # Preserved
        assert result["family"] == "[REDACTED]"
        assert result["given"] == ["[REDACTED]", "[REDACTED]"]
        assert result["prefix"] == ["[REDACTED]"]

    def test_simple_string(self, processor: NameRedactProcessor, context: ProcessorContext):
        """Test redacting a simple string."""
        result = processor.process("John Smith", context)
        assert result == "[REDACTED]"

    def test_name_list(self, processor: NameRedactProcessor, context: ProcessorContext):
        """Test redacting a list of names."""
        names = [
            {"family": "Smith", "given": ["John"]},
            {"family": "Jones", "given": ["Jane"]},
        ]
        result = processor.process(names, context)

        assert len(result) == 2
        assert result[0]["family"] == "[REDACTED]"
        assert result[1]["family"] == "[REDACTED]"

    def test_custom_replacement(self, context: ProcessorContext):
        """Test custom replacement text."""
        processor = NameRedactProcessor(replacement="***")
        result = processor.process("John Smith", context)
        assert result == "***"


class TestAddressGeneralizeProcessor:
    """Tests for address generalization."""

    @pytest.fixture
    def processor(self) -> AddressGeneralizeProcessor:
        return AddressGeneralizeProcessor()

    def test_full_address(self, processor: AddressGeneralizeProcessor, context: ProcessorContext):
        """Test generalizing a full address."""
        address = {
            "use": "home",
            "type": "physical",
            "line": ["123 Main Street", "Apt 4B"],
            "city": "Boston",
            "district": "Suffolk",
            "state": "MA",
            "postalCode": "02138",
            "country": "USA",
        }
        result = processor.process(address, context)

        assert result["use"] == "home"  # Preserved
        assert result["type"] == "physical"  # Preserved
        assert "line" not in result  # Removed
        assert "city" not in result  # Removed
        assert "district" not in result  # Removed
        assert result["state"] == "MA"  # Kept
        assert result["postalCode"] == "021"  # Truncated to 3 digits
        assert result["country"] == "USA"  # Kept

    def test_zip_digits_setting(self, context: ProcessorContext):
        """Test different ZIP digit settings."""
        processor = AddressGeneralizeProcessor(zip_digits=5)
        address = {"postalCode": "02138"}
        result = processor.process(address, context)
        assert result["postalCode"] == "02138"

        processor = AddressGeneralizeProcessor(zip_digits=0)
        result = processor.process(address, context)
        assert "postalCode" not in result

    def test_address_list(self, processor: AddressGeneralizeProcessor, context: ProcessorContext):
        """Test generalizing a list of addresses."""
        addresses = [
            {"line": ["123 Main St"], "city": "Boston", "state": "MA", "postalCode": "02138"},
            {"line": ["456 Oak Ave"], "city": "Cambridge", "state": "MA", "postalCode": "02139"},
        ]
        result = processor.process(addresses, context)

        assert len(result) == 2
        assert "line" not in result[0]
        assert result[0]["state"] == "MA"


class TestDateGeneralizeProcessor:
    """Tests for date generalization."""

    @pytest.fixture
    def processor(self) -> DateGeneralizeProcessor:
        return DateGeneralizeProcessor(mode="year_only")

    def test_full_date(self, processor: DateGeneralizeProcessor, context: ProcessorContext):
        """Test generalizing a full date."""
        result = processor.process("1985-07-23", context)
        assert result == "1985"

    def test_datetime(self, processor: DateGeneralizeProcessor, context: ProcessorContext):
        """Test generalizing a datetime."""
        result = processor.process("1985-07-23T10:30:00Z", context)
        assert result == "1985"

    def test_year_month(self, processor: DateGeneralizeProcessor, context: ProcessorContext):
        """Test generalizing year-month."""
        result = processor.process("1985-07", context)
        assert result == "1985"

    def test_year_only_input(self, processor: DateGeneralizeProcessor, context: ProcessorContext):
        """Test year-only input."""
        result = processor.process("1985", context)
        assert result == "1985"

    def test_date_shift_mode(self, context: ProcessorContext):
        """Test date shifting mode."""
        processor = DateGeneralizeProcessor(
            mode="shift",
            min_days=-30,
            max_days=30,
            hash_key="test-key",
        )
        result = processor.process("1985-07-23", context)

        # Result should be a valid date, different from original
        assert len(result) == 10  # YYYY-MM-DD format
        # Can't test exact value since it depends on hash


class TestTelecomRemoveProcessor:
    """Tests for telecom removal."""

    @pytest.fixture
    def processor(self) -> TelecomRemoveProcessor:
        return TelecomRemoveProcessor()

    def test_telecom_list(self, processor: TelecomRemoveProcessor, context: ProcessorContext):
        """Test removing telecom list."""
        telecom = [
            {"system": "phone", "value": "555-1234"},
            {"system": "email", "value": "test@example.com"},
        ]
        result = processor.process(telecom, context)
        assert result == []

    def test_single_telecom(self, processor: TelecomRemoveProcessor, context: ProcessorContext):
        """Test removing single telecom."""
        telecom = {"system": "phone", "value": "555-1234"}
        result = processor.process(telecom, context)
        assert result is None


class TestRemoveProcessor:
    """Tests for generic removal."""

    @pytest.fixture
    def processor(self) -> RemoveProcessor:
        return RemoveProcessor()

    def test_remove_list(self, processor: RemoveProcessor, context: ProcessorContext):
        """Test removing a list."""
        result = processor.process([1, 2, 3], context)
        assert result == []

    def test_remove_dict(self, processor: RemoveProcessor, context: ProcessorContext):
        """Test removing a dict."""
        result = processor.process({"key": "value"}, context)
        assert result is None

    def test_remove_string(self, processor: RemoveProcessor, context: ProcessorContext):
        """Test removing a string."""
        result = processor.process("some text", context)
        assert result is None


class TestReferenceRemapProcessor:
    """Tests for reference remapping."""

    @pytest.fixture
    def id_mapper(self) -> IDMapper:
        return IDMapper(hash_key="test-secret-key")

    @pytest.fixture
    def processor(self, id_mapper: IDMapper) -> ReferenceRemapProcessor:
        return ReferenceRemapProcessor(id_mapper)

    def test_simple_reference(self, processor: ReferenceRemapProcessor, context: ProcessorContext):
        """Test remapping a simple reference string."""
        result = processor.process("Patient/123", context)

        assert result.startswith("Patient/")
        assert result != "Patient/123"

    def test_reference_object(self, processor: ReferenceRemapProcessor, context: ProcessorContext):
        """Test remapping a reference object."""
        ref = {
            "reference": "Patient/123",
            "display": "John Smith",
            "type": "Patient",
        }
        result = processor.process(ref, context)

        assert result["reference"].startswith("Patient/")
        assert result["reference"] != "Patient/123"
        assert result["type"] == "Patient"  # Preserved
        assert "display" not in result  # Removed (PHI)

    def test_reference_list(self, processor: ReferenceRemapProcessor, context: ProcessorContext):
        """Test remapping a list of references."""
        refs = [
            {"reference": "Practitioner/dr-1", "display": "Dr. Smith"},
            {"reference": "Practitioner/dr-2", "display": "Dr. Jones"},
        ]
        result = processor.process(refs, context)

        assert len(result) == 2
        assert result[0]["reference"] != "Practitioner/dr-1"
        assert result[1]["reference"] != "Practitioner/dr-2"

    def test_consistent_remapping(self, processor: ReferenceRemapProcessor, context: ProcessorContext):
        """Same reference produces same result."""
        result1 = processor.process("Patient/123", context)
        result2 = processor.process("Patient/123", context)

        assert result1 == result2


class TestIDMapper:
    """Tests for ID mapper."""

    @pytest.fixture
    def mapper(self) -> IDMapper:
        return IDMapper(hash_key="test-secret-key")

    def test_get_pseudonym(self, mapper: IDMapper):
        """Test generating pseudonym."""
        result = mapper.get_pseudonym("Patient", "123")

        assert result != "123"
        assert len(result) >= 8

    def test_pseudonym_consistency(self, mapper: IDMapper):
        """Same input produces same pseudonym."""
        result1 = mapper.get_pseudonym("Patient", "123")
        result2 = mapper.get_pseudonym("Patient", "123")

        assert result1 == result2

    def test_different_resource_types(self, mapper: IDMapper):
        """Different resource types produce different pseudonyms."""
        patient_id = mapper.get_pseudonym("Patient", "123")
        obs_id = mapper.get_pseudonym("Observation", "123")

        assert patient_id != obs_id

    def test_remap_reference(self, mapper: IDMapper):
        """Test remapping a reference string."""
        result = mapper.remap_reference("Patient/123")

        assert result.startswith("Patient/")
        new_id = result.split("/")[1]
        assert new_id != "123"

    def test_remap_reference_with_url(self, mapper: IDMapper):
        """Test remapping an absolute reference URL."""
        result = mapper.remap_reference("http://example.org/fhir/Patient/123")

        assert "Patient/" in result
