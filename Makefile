# FHIR De-identification Pipeline Makefile

.PHONY: help install install-dev test test-unit test-e2e lint format clean \
        docker-up docker-down docker-logs run verify

# Default target
help:
	@echo "FHIR De-identification Pipeline"
	@echo ""
	@echo "Setup:"
	@echo "  make install       Install production dependencies"
	@echo "  make install-dev   Install development dependencies"
	@echo ""
	@echo "Testing:"
	@echo "  make test          Run all tests"
	@echo "  make test-unit     Run unit tests only"
	@echo "  make test-e2e      Run E2E tests (requires Docker)"
	@echo ""
	@echo "Docker:"
	@echo "  make docker-up     Start Aidbox instances"
	@echo "  make docker-down   Stop Aidbox instances"
	@echo "  make docker-logs   Show Docker logs"
	@echo ""
	@echo "Pipeline:"
	@echo "  make run           Run de-identification pipeline"
	@echo "  make verify        Verify Aidbox connections"
	@echo ""
	@echo "Development:"
	@echo "  make lint          Run linters"
	@echo "  make format        Format code"
	@echo "  make clean         Clean build artifacts"

# Python environment
PYTHON := python3
PIP := $(PYTHON) -m pip
PYTEST := $(PYTHON) -m pytest

# Docker
DOCKER_COMPOSE := docker compose -f docker-compose.e2e.yaml

# Aidbox defaults
SOURCE_URL ?= http://localhost:8080
TARGET_URL ?= http://localhost:8081
SOURCE_USER ?= root
SOURCE_PASSWORD ?= secret
TARGET_USER ?= root
TARGET_PASSWORD ?= secret

# Installation
install:
	$(PIP) install -e .

install-dev:
	$(PIP) install -e ".[dev]"

# Testing
test: test-unit test-e2e

test-unit:
	$(PYTEST) tests/unit/ -v

test-e2e:
	$(PYTEST) tests/e2e/ -v \
		--tb=short \
		-x

test-coverage:
	$(PYTEST) tests/ -v \
		--cov=fhir_deid \
		--cov-report=term-missing \
		--cov-report=html

# Docker management
docker-up:
	$(DOCKER_COMPOSE) up -d
	@echo "Waiting for Aidbox instances to be healthy..."
	@sleep 30
	@echo "Source: $(SOURCE_URL)"
	@echo "Target: $(TARGET_URL)"

docker-down:
	$(DOCKER_COMPOSE) down -v

docker-logs:
	$(DOCKER_COMPOSE) logs -f

docker-status:
	$(DOCKER_COMPOSE) ps

# Pipeline commands
run:
	$(PYTHON) -m fhir_deid run \
		--source-url $(SOURCE_URL) \
		--source-user $(SOURCE_USER) \
		--source-password $(SOURCE_PASSWORD) \
		--target-url $(TARGET_URL) \
		--target-user $(TARGET_USER) \
		--target-password $(TARGET_PASSWORD)

run-streaming:
	$(PYTHON) -m fhir_deid run \
		--source-url $(SOURCE_URL) \
		--source-user $(SOURCE_USER) \
		--source-password $(SOURCE_PASSWORD) \
		--target-url $(TARGET_URL) \
		--target-user $(TARGET_USER) \
		--target-password $(TARGET_PASSWORD) \
		--streaming

verify:
	$(PYTHON) -m fhir_deid verify \
		--source-url $(SOURCE_URL) \
		--source-user $(SOURCE_USER) \
		--source-password $(SOURCE_PASSWORD) \
		--target-url $(TARGET_URL) \
		--target-user $(TARGET_USER) \
		--target-password $(TARGET_PASSWORD)

validate-config:
	$(PYTHON) -m fhir_deid validate-config configs/deidentification.yaml

# Development
lint:
	$(PYTHON) -m ruff check src/ tests/
	$(PYTHON) -m mypy src/

format:
	$(PYTHON) -m ruff format src/ tests/
	$(PYTHON) -m ruff check --fix src/ tests/

clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf .ruff_cache/
	rm -rf htmlcov/
	rm -rf .coverage
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

# Full workflow
setup: install-dev docker-up
	@echo "Setup complete!"
	@echo "Run 'make verify' to check connections"
	@echo "Run 'make run' to execute pipeline"

# Load sample data (for testing)
load-sample-data:
	@echo "Loading sample patient data to source..."
	curl -X PUT $(SOURCE_URL)/fhir/Patient/test-patient-001 \
		-H "Content-Type: application/fhir+json" \
		-u $(SOURCE_USER):$(SOURCE_PASSWORD) \
		-d '{"resourceType":"Patient","id":"test-patient-001","identifier":[{"system":"http://hospital.org/mrn","value":"MRN-123456"},{"system":"http://hl7.org/fhir/sid/us-ssn","value":"123-45-6789"}],"name":[{"use":"official","family":"Smith","given":["John","William"]}],"birthDate":"1985-07-23","gender":"male","telecom":[{"system":"phone","value":"555-123-4567","use":"home"},{"system":"email","value":"john.smith@example.com"}],"address":[{"use":"home","line":["123 Main Street","Apt 4B"],"city":"Boston","state":"MA","postalCode":"02138","country":"USA"}]}'
	@echo ""
	@echo "Loading sample observation..."
	curl -X PUT $(SOURCE_URL)/fhir/Observation/test-obs-001 \
		-H "Content-Type: application/fhir+json" \
		-u $(SOURCE_USER):$(SOURCE_PASSWORD) \
		-d '{"resourceType":"Observation","id":"test-obs-001","status":"final","code":{"coding":[{"system":"http://loinc.org","code":"29463-7","display":"Body Weight"}]},"subject":{"reference":"Patient/test-patient-001","display":"John Smith"},"effectiveDateTime":"2024-01-15T10:30:00Z","valueQuantity":{"value":70.5,"unit":"kg","system":"http://unitsofmeasure.org","code":"kg"}}'
	@echo ""
	@echo "Sample data loaded!"
