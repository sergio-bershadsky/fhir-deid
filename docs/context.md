# Context

This page provides all essential context for working with this project.

## Local Aidbox Instance

**URL**: http://localhost:8080

### Configuration

| Setting | Value |
|---------|-------|
| FHIR Version | R4 (4.0.1) |
| FHIR Compliant Mode | Enabled |
| Schema Validation | Enabled |
| Terminology Engine | Hybrid |
| External TX Server | tx.health-samurai.io |

### Authentication

**Admin UI**: http://localhost:8080
- Username: `admin`
- Password: `yrMT2xPNm1`

**API Access (Basic Auth)**:
- Client ID: `root`
- Client Secret: `WfdFr5T9Ly`

```python
import requests

auth = ("root", "WfdFr5T9Ly")
response = requests.get("http://localhost:8080/fhir/Patient", auth=auth)
```

```bash
curl -u root:WfdFr5T9Ly http://localhost:8080/fhir/Patient
```

### Docker Commands

```bash
# Start Aidbox
docker compose up -d

# View logs
docker compose logs -f aidbox

# Stop everything
docker compose down

# Stop and remove data
docker compose down -v
```

---

## FHIR R4 Basics

### Resource Structure

Every FHIR resource has:

```json
{
  "resourceType": "Patient",
  "id": "example",
  "meta": {
    "versionId": "1",
    "lastUpdated": "2024-01-01T00:00:00Z"
  }
}
```

### Common Resources

| Resource | Description |
|----------|-------------|
| Patient | Demographics and administrative info |
| Practitioner | Healthcare provider |
| Observation | Measurements, lab results |
| Condition | Diagnoses |
| Encounter | Healthcare visit |
| MedicationRequest | Prescriptions |

### REST API

```http
GET    /fhir/Patient/{id}      # Read
POST   /fhir/Patient           # Create
PUT    /fhir/Patient/{id}      # Update
DELETE /fhir/Patient/{id}      # Delete
GET    /fhir/Patient?name=John # Search
```

### Search Parameters

| Parameter | Description | Example |
|-----------|-------------|---------|
| `_id` | Resource ID | `_id=123` |
| `_lastUpdated` | Last modified | `_lastUpdated=gt2024-01-01` |
| `_count` | Page size | `_count=10` |
| `_sort` | Sort order | `_sort=-_lastUpdated` |
| `name` | Patient name | `name=Smith` |
| `birthdate` | Date of birth | `birthdate=lt1990-01-01` |

### Search Modifiers

- `:exact` - Exact match: `name:exact=Smith`
- `:contains` - Contains: `name:contains=mit`
- `gt`, `lt`, `ge`, `le` - Date comparisons

### Chained Search

```http
GET /fhir/Observation?subject:Patient.name=Smith
```

---

## Resource Examples

### Patient

```json
{
  "resourceType": "Patient",
  "id": "example",
  "active": true,
  "name": [
    {
      "use": "official",
      "family": "Smith",
      "given": ["John", "Jacob"]
    }
  ],
  "gender": "male",
  "birthDate": "1990-01-15",
  "address": [
    {
      "use": "home",
      "line": ["123 Main St"],
      "city": "Springfield",
      "state": "IL",
      "postalCode": "62701"
    }
  ]
}
```

### Observation (Vital Sign)

```json
{
  "resourceType": "Observation",
  "status": "final",
  "category": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/observation-category",
          "code": "vital-signs"
        }
      ]
    }
  ],
  "code": {
    "coding": [
      {
        "system": "http://loinc.org",
        "code": "8867-4",
        "display": "Heart rate"
      }
    ]
  },
  "subject": {
    "reference": "Patient/example"
  },
  "valueQuantity": {
    "value": 72,
    "unit": "beats/minute",
    "system": "http://unitsofmeasure.org",
    "code": "/min"
  }
}
```

---

## External References

### Aidbox Documentation

- [Main Docs](https://docs.aidbox.app)
- [Run Locally with Docker](https://docs.aidbox.app/getting-started/run-aidbox-locally-with-docker)
- [Python SDK Tutorial](https://docs.aidbox.app/getting-started/tutorials/python-sdk)
- [FHIR REST API](https://docs.aidbox.app/api-1/fhir-api)
- [Search](https://docs.aidbox.app/api-1/fhir-api/search-1)
- [Authentication](https://docs.aidbox.app/security-and-access-control)

### FHIR R4 Specification

- [FHIR R4 Home](https://hl7.org/fhir/R4/)
- [Resource Index](https://hl7.org/fhir/R4/resourcelist.html)
- [Data Types](https://hl7.org/fhir/R4/datatypes.html)
- [Search Parameters](https://hl7.org/fhir/R4/search.html)
- [RESTful API](https://hl7.org/fhir/R4/http.html)

### Common Resources (R4)

- [Patient](https://hl7.org/fhir/R4/patient.html)
- [Observation](https://hl7.org/fhir/R4/observation.html)
- [Condition](https://hl7.org/fhir/R4/condition.html)
- [Encounter](https://hl7.org/fhir/R4/encounter.html)
- [Bundle](https://hl7.org/fhir/R4/bundle.html)

### Terminology

| System | URL |
|--------|-----|
| SNOMED CT | http://snomed.info/sct |
| LOINC | http://loinc.org |
| ICD-10 | http://hl7.org/fhir/sid/icd-10 |
| RxNorm | http://www.nlm.nih.gov/research/umls/rxnorm |
| UCUM | http://unitsofmeasure.org |

### Community

- [Zulip Chat](https://chat.fhir.org/)
- [Health Samurai GitHub](https://github.com/healthsamurai)
