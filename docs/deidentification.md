# FHIR De-identification

This page covers de-identification standards, technical approaches, tools, and implementation patterns for FHIR healthcare data.

## Standards & Regulations

### HIPAA Safe Harbor <Badge type="danger" text="Strictest" />

Requires removal of **all 18 PHI identifiers**:

| # | Identifier | Examples |
|---|------------|----------|
| 1 | Names | Full name, initials |
| 2 | Geographic data | Street, city, ZIP (keep first 3 digits if population >20k) |
| 3 | Dates | Birth, admission, discharge, death (year OK) |
| 4 | Phone numbers | All telephone numbers |
| 5 | Fax numbers | All fax numbers |
| 6 | Email addresses | All email addresses |
| 7 | SSN | Social Security Numbers |
| 8 | Medical record numbers | MRN, chart numbers |
| 9 | Health plan beneficiary numbers | Insurance member IDs |
| 10 | Account numbers | Financial accounts |
| 11 | Certificate/license numbers | Professional licenses |
| 12 | Vehicle identifiers | VIN, license plates |
| 13 | Device identifiers | Serial numbers, UDI |
| 14 | Web URLs | Personal websites |
| 15 | IP addresses | Network addresses |
| 16 | Biometric identifiers | Fingerprints, voice prints |
| 17 | Full-face photos | Photographs, images |
| 18 | Any unique identifying code | Other unique identifiers |

::: warning Limitation
Safe Harbor removes so much data that research utility is often compromised.
:::

### HIPAA Expert Determination <Badge type="warning" text="Flexible" />

A qualified expert certifies that re-identification risk is "very small":
- No specific certification required
- Must document methodology and results
- Better data utility than Safe Harbor
- Context-dependent risk assessment

### GDPR Pseudonymization <Badge type="tip" text="Reversible" />

Key distinctions from anonymization:
- **Pseudonymized data = still personal data** under GDPR
- Full GDPR compliance required (Articles 15-22 rights apply)
- Enables re-identification for medical follow-up
- Requires separate storage of mapping keys

---

## Technical Approaches

### Comparison Matrix

| Approach | Reversible | Reference Integrity | Data Utility | Compliance |
|----------|------------|---------------------|--------------|------------|
| **Deletion** | No | Breaks references | Low | Safe Harbor |
| **Masking** | No | No | Medium | Safe Harbor |
| **Pseudonymization** | Yes | Yes (with hashing) | High | GDPR |
| **Date Shifting** | Partially | Yes | High | Both |
| **Generalization** | No | Yes | Medium | Both |

### Pseudonymization with Reference Integrity

Use HMAC-SHA256 for consistent ID transformation:

```
Original:
  Patient/123
  Observation.subject → Patient/123

After hashing:
  Patient/a3c024f01cccb3b63...
  Observation.subject → Patient/a3c024f01cccb3b63...
```

All references resolve consistently across de-identified resources.

### Date Shifting Strategies

| Strategy | Description | HIPAA Compliant |
|----------|-------------|-----------------|
| **Fixed shift** | Same random offset per patient (1-364 days) | Yes (if 180+ days) |
| **SANT method** | Shift + truncate for boundary protection | Yes |
| **Year only** | Keep only year, remove month/day | Yes |

::: tip Preserve Temporal Relationships
Apply the same shift to ALL dates for a patient to maintain time intervals between events.
:::

### Geographic Generalization

| Original | Generalized | Rule |
|----------|-------------|------|
| 12345 | 123** | Truncate to 3 digits |
| 02138 | 000** | Population <20k → zero out |
| Full address | State only | Remove street, city |

### Free-Text De-identification

**Approaches:**
1. **Delete entirely** - Safe but loses clinical value
2. **NLP extraction** - ML models detect and replace PHI
3. **Hybrid** - Rules + ML for better accuracy

**Tools:** GatorTron, ClinicalBERT, Spark NLP for Healthcare

---

## Implementation Options

### Option 1: Cloud Services <Badge type="tip" text="Recommended for scale" />

| Provider | Strengths | Limitations |
|----------|-----------|-------------|
| **Google Cloud Healthcare API** | Best customization, AI free-text, multilingual | Cost |
| **Azure Health Data Services** | Enterprise integration, HITRUST certified | Rules-based only, deletes text fields |
| **AWS HealthLake** | Lower storage cost | No explicit de-ID service |

### Option 2: Open Source Tools <Badge type="warning" text="Self-managed" />

**Microsoft FHIR Anonymizer**
- GitHub: [Tools-for-Health-Data-Anonymization](https://github.com/microsoft/Tools-for-Health-Data-Anonymization)
- .NET-based, configuration-driven
- Crypto hashing for reference integrity
- Supports FHIR R4

**MIRACUM FHIR Pseudonymizer**
- GitHub: [fhir-pseudonymizer](https://github.com/miracum/fhir-pseudonymizer)
- REST service, proxy layer
- Dynamic pseudonymization

**Synthea**
- Generates synthetic FHIR data
- Alternative to de-identification

### Option 3: Custom Implementation <Badge type="danger" text="Most effort" />

Build using:
- HAPI FHIR (Java) or Firely SDK (.NET)
- NLP libraries for free-text
- HSM for key management

---

## Architecture Patterns

### Batch Processing

```
Source FHIR Server
       ↓
   Export (ndjson)
       ↓
   De-identification Engine
       ↓
   De-identified FHIR Server
```

**Use for:** Large historical datasets, periodic exports

### Real-Time Proxy

```
Client Request
       ↓
   Pseudonymization Proxy
       ↓
   Source FHIR Server
       ↓
   Pseudonymized Response
```

**Use for:** On-demand access, API integration

### Key Management

| Component | Storage | Access |
|-----------|---------|--------|
| De-identified data | Primary database | Researchers |
| Mapping table | Secure vault (HSM) | Authorized only |
| Encryption keys | Key management service | System only |

::: danger Critical
Mapping table leak converts safe data into liability. Treat keys as "crown jewels."
:::

---

## Challenges & Mitigations

### Cross-Resource Inference

**Risk:** Combining quasi-identifiers across resources can re-identify patients.

**Example (Sweeney Attack):**
- Gender + 3-digit ZIP + birth date = 63% of US population uniquely identifiable

**Mitigation:**
- Generalize dates beyond day precision
- Broader geographic generalization
- k-anonymity validation

### Rare Disease Re-identification

**Risk:** Fewer patients = higher uniqueness per record

**Mitigation:**
- Cell suppression for small counts
- Data use agreements
- Restricted access environments

### Embedded Documents

**Challenge:** PDFs, images in DocumentReference attachments

**Mitigation:**
- OCR + NLP for scanned documents
- Separate document processing pipeline
- Consider exclusion from de-identified set

### Free-Text Clinical Notes

**Challenge:** Unstructured PHI in narratives

**Mitigation:**
- NLP entity recognition (BERT, RoBERTa)
- Conservative approach: delete if uncertain
- Manual review for high-risk documents

---

## Audit & Compliance

### Required Audit Trail

- All pseudonym generation events
- All re-identification requests
- Access to mapping tables
- Validity periods for pseudonym links

### Security Labels

Mark de-identified resources with FHIR security labels:

| Label | Meaning |
|-------|---------|
| `ANONYED` | Anonymized (irreversible) |
| `PSEUDED` | Pseudonymized (reversible) |
| `MASKED` | Masked/encrypted |
| `REDACTED` | Redacted/removed |

---

## Decision Guide

```
Need to re-identify later?
├── Yes → Pseudonymization (GDPR-compliant)
│         └── Use crypto hashing + secure key storage
└── No → Anonymization
         ├── Maximum legal protection needed?
         │   └── Yes → HIPAA Safe Harbor (remove all 18)
         └── No → Expert Determination (preserve utility)
```

## References

- [HHS De-identification Guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html)
- [Microsoft FHIR Anonymizer](https://github.com/microsoft/Tools-for-Health-Data-Anonymization)
- [Google Cloud FHIR De-identification](https://docs.cloud.google.com/healthcare-api/docs/how-tos/fhir-deidentify)
- [Azure Health Data Services](https://learn.microsoft.com/en-us/azure/healthcare-apis/deidentification/overview)
- [IHE De-Identification Profile](https://build.fhir.org/ig/IHE/ITI.DeIdHandbook/)
- [EDPB Pseudonymisation Guidelines 2025](https://www.edpb.europa.eu/system/files/2025-01/edpb_guidelines_202501_pseudonymisation_en.pdf)
