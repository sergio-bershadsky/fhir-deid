---
layout: home

hero:
  name: "Xmas2025"
  text: "FHIR De-Identification System"
  tagline: Guaranteed de-identification for Aidbox healthcare data
  actions:
    - theme: brand
      text: Get Started
      link: /context
    - theme: alt
      text: View Proposals
      link: /comparison

features:
  - title: Multiple Standards
    details: HIPAA Safe Harbor, GDPR Pseudonymization, and custom rules
  - title: Guaranteed Compliance
    details: Audit trail, PHI leak validation, and compliance reporting
  - title: Configurable
    details: Reversible pseudonymization or irreversible anonymization
  - title: Production Ready
    details: Python implementation with E2E tests and CLI tooling
---

## Project Overview

This project provides a comprehensive **de-identification system for FHIR data** with documentation, implementation proposals, and a working Python pipeline.

## Documentation Structure

### Research
| Page | Description |
|------|-------------|
| [Context](/context) | Aidbox configuration, FHIR basics, external references |
| [FHIR Personal Data](/fhir-personal-data) | PHI/PII locations in FHIR resources |
| [De-identification](/deidentification) | Standards, methods, and compliance requirements |
| [Use Cases](/use-cases) | When de-identification is needed |
| [Unstructured Data](/unstructured-data) | Handling PDFs, images, and text without LLMs |

### Implementation Proposals

| Proposal | Architecture | Best For |
|----------|--------------|----------|
| [Proposal A - Batch](/proposal-a) | Export → De-id → Import pipeline | Large datasets, nightly sync |
| [Proposal B - Proxy](/proposal-b) | Real-time proxy with swap dictionary | Live de-identified access |
| [Proposal C - Vault](/proposal-c) | Zero-trust Aidbox with PII vault | Maximum security, air-gapped |
| [Proposal D - Extension](/proposal-d) | Aidbox extension with dual ports | Simple deployment, real-time |
| [Comparison](/comparison) | Side-by-side analysis | Decision making |

### Market & Strategy

| Page | Description |
|------|-------------|
| [Target Market](/target-market) | Companies and deal sizes by segment |
| [Startups](/startups) | Startup opportunities in healthcare de-id |
| [Investor Pitch](/investor-pitch) | Market data, demos, and proof of concept |
| [Inbound Marketing](/inbound-marketing) | SEO, content, and lead generation strategy |
| [Outbound Marketing](/outbound-marketing) | ABM, outreach, and sales development |

## Python Implementation

**Proposal A** is fully implemented in Python:

```
src/fhir_deid/
├── client/          # Aidbox API client (export/import)
├── config/          # YAML configuration loader
├── deid/
│   ├── engine.py    # De-identification orchestrator
│   ├── router.py    # Resource tier routing
│   ├── processors/  # Hash, redact, generalize, remove
│   └── mapping/     # HMAC-SHA256 ID mapper
└── pipeline/        # Batch pipeline orchestrator
```

### Quick Start

```bash
# Install
make install-dev

# Start Aidbox instances
make docker-up

# Load sample data
make load-sample-data

# Run de-identification
make run

# Run tests
make test
```

### De-identification Actions

| Action | Fields | Example |
|--------|--------|---------|
| **Hash** | ID, identifiers | `MRN-123` → `a7f3b2c1` |
| **Redact** | Names | `John Smith` → `[REDACTED]` |
| **Generalize** | Dates, addresses | `1985-07-23` → `1985` |
| **Remove** | Telecom, photos | Completely deleted |
| **Remap** | References | `Patient/123` → `Patient/a7f3b2c1` |

### Resource Tiers

| Tier | Resources | Processing |
|------|-----------|------------|
| **HIGH** | Patient, Practitioner, Organization | Full de-identification |
| **MIDDLE** | Observation, Encounter, Condition | References + sensitive fields |
| **LOW** | Device, Goal, Task | References only |

## Technology Stack

- **Documentation**: VitePress + Mermaid diagrams
- **Pipeline**: Python 3.11+ with async/await
- **Aidbox**: FHIR R4 with $export/$import APIs
- **Hashing**: HMAC-SHA256 for consistent pseudonymization
- **Testing**: pytest with E2E Aidbox integration
- **Deployment**: Cloudflare Pages for docs

## Getting Help

- [GitHub Issues](https://github.com/healthsamurai)
- [Aidbox Documentation](https://docs.aidbox.app)
- [FHIR R4 Specification](https://hl7.org/fhir/R4/)
