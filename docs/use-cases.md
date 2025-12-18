# De-identification Use Cases

This page outlines scenarios where FHIR data de-identification is required, along with regulatory drivers and recommended approaches.

## Use Case Overview

```mermaid
mindmap
  root((De-identification<br/>Use Cases))
    Research
      Clinical Trials
      Population Health
      Retrospective Studies
    Analytics
      Quality Metrics
      ML/AI Training
      Benchmarking
    Data Sharing
      HIE Exchange
      Third-party Vendors
      Open Data Sets
    Compliance
      HIPAA Requests
      GDPR Rights
      Audit Response
    Development
      Testing Environments
      Demo Systems
      Training
```

---

## 1. Clinical Research <Badge type="danger" text="High Priority" />

### Secondary Use of EHR Data

**Scenario:** Research institution wants to analyze patient outcomes from EHR data without individual consent for each study.

```mermaid
flowchart LR
    A[EHR System] --> B{IRB Approved?}
    B -->|Yes| C[De-identification]
    B -->|No| D[Cannot Proceed]
    C --> E[Research Database]
    E --> F[Statistical Analysis]
```

**Requirements:**
- HIPAA Safe Harbor or Expert Determination
- IRB approval documentation
- Limited dataset agreements if dates needed

**Recommended Approach:** `ANONYMIZATION` with date shifting

| Field | Action |
|-------|--------|
| Patient ID | Hash (no reversal needed) |
| Dates | Shift 180+ days |
| ZIP | Truncate to 3 digits |
| Ages >89 | Generalize to "90+" |

---

### Multi-site Clinical Trials

**Scenario:** Pharmaceutical company aggregating trial data from multiple hospital sites.

```mermaid
sequenceDiagram
    participant Site1 as Hospital A
    participant Site2 as Hospital B
    participant DeID as De-id Service
    participant Sponsor as Trial Sponsor

    Site1->>DeID: Patient Data (Site A)
    Site2->>DeID: Patient Data (Site B)
    DeID->>DeID: Pseudonymize with site-specific keys
    DeID->>Sponsor: Pseudonymized Dataset

    Note over Sponsor: Can link records within site<br/>Cannot identify patients
```

**Requirements:**
- Consistent pseudonymization within each site
- Cross-site linkage prevention
- Audit trail for regulatory submission

**Recommended Approach:** `PSEUDONYMIZATION` with site-specific keys

---

## 2. Machine Learning & AI <Badge type="warning" text="Growing Need" />

### Training Healthcare AI Models

**Scenario:** Developing diagnostic AI using historical imaging and clinical data.

```mermaid
flowchart TD
    A[Clinical Data Lake] --> B[De-identification Pipeline]

    subgraph "De-identification"
        B --> C[Remove Direct Identifiers]
        C --> D[Scrub DICOM Headers]
        D --> E[NLP on Clinical Notes]
    end

    E --> F[Training Dataset]
    F --> G[ML Model Training]
    G --> H[Validated Model]
```

**Challenges:**
- Images may contain burned-in PHI
- Clinical notes have unstructured identifiers
- Rare conditions risk re-identification

**Recommended Approach:** `ANONYMIZATION` + NLP scrubbing

| Data Type | Action |
|-----------|--------|
| DICOM metadata | Strip all patient tags |
| Burned-in text | OCR + redact |
| Clinical notes | NLP entity removal |
| Rare diagnoses | Generalize or exclude |

---

### Federated Learning Alternative

**Scenario:** Train models across institutions without centralizing data.

```mermaid
flowchart LR
    subgraph "Hospital A"
        A1[Local Data] --> A2[Local Model]
    end

    subgraph "Hospital B"
        B1[Local Data] --> B2[Local Model]
    end

    subgraph "Aggregator"
        C[Model Weights Only]
    end

    A2 -->|Weights| C
    B2 -->|Weights| C
    C --> D[Global Model]
    D -->|Updated Weights| A2
    D -->|Updated Weights| B2
```

**Benefit:** No PHI leaves the institution - only model parameters shared.

---

## 3. Health Information Exchange <Badge type="tip" text="Interoperability" />

### Cross-Organization Data Sharing

**Scenario:** Regional HIE sharing population health data with public health agency.

```mermaid
flowchart TB
    subgraph "HIE Network"
        H1[Hospital 1]
        H2[Hospital 2]
        H3[Clinic Network]
    end

    subgraph "De-id Layer"
        D[Centralized De-identification]
    end

    subgraph "Recipients"
        P[Public Health Dept]
        R[Research Consortium]
    end

    H1 --> D
    H2 --> D
    H3 --> D
    D --> P
    D --> R
```

**Requirements:**
- Standardized de-identification across sources
- Maintain data linkage for longitudinal tracking
- Support re-identification for outbreak response

**Recommended Approach:** `PSEUDONYMIZATION` with trusted third party

---

### Public Health Reporting

**Scenario:** Syndromic surveillance reporting to CDC.

```mermaid
sequenceDiagram
    participant EHR as Hospital EHR
    participant DeID as De-id Service
    participant PH as Public Health

    EHR->>DeID: Emergency Visits
    DeID->>DeID: Remove identifiers
    DeID->>DeID: Generalize geography
    DeID->>PH: Aggregate Counts + Demographics

    Note over PH: Cannot identify individuals<br/>Can detect disease patterns
```

**Recommended Approach:** `SAFE_HARBOR` with aggregation

---

## 4. Vendor & Third-Party Access <Badge type="danger" text="Common Risk" />

### Analytics Platform Integration

**Scenario:** Healthcare system sending data to cloud analytics vendor.

```mermaid
flowchart LR
    A[Aidbox] --> B{Data Classification}
    B -->|PHI| C[De-identification Required]
    B -->|Non-PHI| D[Direct Transfer]
    C --> E[De-id Service]
    E --> F[Vendor Platform]
    D --> F
```

**BAA Considerations:**
| Scenario | De-id Required? | BAA Required? |
|----------|-----------------|---------------|
| PHI to vendor | Yes (or BAA) | Yes if PHI |
| De-identified to vendor | No | No |
| Aggregate stats only | No | No |

**Recommended Approach:** `ANONYMIZATION` preferred to avoid BAA complexity

---

### Software Development & Testing

**Scenario:** Development team needs realistic test data.

```mermaid
flowchart TD
    A[Production Aidbox] --> B{Data Request}

    B -->|Option 1| C[De-identify Production Data]
    B -->|Option 2| D[Generate Synthetic Data]

    C --> E[Test Environment]
    D --> E

    E --> F[Development Team]
```

**Options Comparison:**

| Approach | Realism | Risk | Effort |
|----------|---------|------|--------|
| De-identified production | High | Medium | Medium |
| Synthetic (Synthea) | Medium | None | Low |
| Manually created | Low | None | High |

**Recommended Approach:** `SYNTHETIC` data preferred; `ANONYMIZATION` if production patterns critical

---

## 5. Patient Rights & Compliance <Badge type="warning" text="Legal Requirement" />

### GDPR Right to Data Portability

**Scenario:** EU patient requests export of their health data.

```mermaid
sequenceDiagram
    participant P as Patient
    participant HC as Healthcare Provider
    participant DeID as De-id Service

    P->>HC: Data Portability Request
    HC->>HC: Extract Patient Records
    HC->>DeID: Remove Third-Party PHI
    DeID->>DeID: Redact other patients' data
    DeID->>HC: Cleaned Export
    HC->>P: FHIR Bundle (own data only)
```

**Challenge:** Export may contain references to other individuals (family history, emergency contacts).

**Recommended Approach:** Selective de-identification of third-party data only

---

### HIPAA Accounting of Disclosures

**Scenario:** Patient requests log of who accessed their data.

```mermaid
flowchart LR
    A[Access Request] --> B[Audit Log Query]
    B --> C{Contains PHI of Others?}
    C -->|Yes| D[De-identify Other Patients]
    C -->|No| E[Direct Response]
    D --> F[Response to Patient]
    E --> F
```

---

### Right to Erasure (GDPR Article 17)

**Scenario:** Patient requests deletion but data needed for research.

```mermaid
flowchart TD
    A[Erasure Request] --> B{Legitimate Retention?}

    B -->|Research Exception| C[Convert to Anonymous]
    B -->|No Exception| D[Full Deletion]

    C --> E[Remove Identifiers]
    E --> F[Destroy Mapping Keys]
    F --> G[Truly Anonymous - Keep]

    D --> H[Delete All Records]
```

**Key Point:** After destroying mapping keys, pseudonymized data becomes anonymous and falls outside GDPR scope.

---

## 6. Quality Improvement <Badge type="tip" text="Internal Use" />

### Internal Quality Metrics

**Scenario:** Hospital quality team analyzing care patterns.

```mermaid
flowchart LR
    A[Clinical Data] --> B{Internal or External?}

    B -->|Internal QI| C[Minimal De-id]
    B -->|External Reporting| D[Full De-id]

    C --> E[Quality Dashboard]
    D --> F[CMS/Joint Commission]
```

**Internal Use:** May use limited dataset under HIPAA (dates, geography allowed)

**External Reporting:** Requires full de-identification or BAA

---

### Benchmarking Against Peers

**Scenario:** Comparing outcomes with other hospitals.

```mermaid
flowchart TB
    subgraph "Hospital A"
        A1[Outcomes Data]
        A2[De-identify]
        A1 --> A2
    end

    subgraph "Hospital B"
        B1[Outcomes Data]
        B2[De-identify]
        B1 --> B2
    end

    subgraph "Benchmarking Service"
        C[Aggregate Analysis]
    end

    A2 --> C
    B2 --> C
    C --> D[Comparative Reports]
    D --> A1
    D --> B1
```

---

## Decision Matrix

### When to Use Each Approach

```mermaid
flowchart TD
    A[Data Sharing Need] --> B{Need to re-identify later?}

    B -->|Yes| C{Who holds keys?}
    B -->|No| D{Maximum legal protection?}

    C -->|Data holder| E[PSEUDONYMIZATION<br/>Internal keys]
    C -->|Trusted third party| F[PSEUDONYMIZATION<br/>TTP keys]

    D -->|Yes| G[SAFE HARBOR<br/>Remove all 18]
    D -->|No| H[EXPERT DETERMINATION<br/>Risk-based]

    style E fill:#69f
    style F fill:#69f
    style G fill:#f66
    style H fill:#f96
```

### Quick Reference

| Use Case | Approach | Reversible | Key Holder |
|----------|----------|------------|------------|
| Clinical trials | Pseudonymization | Yes | Sponsor/Site |
| ML training | Anonymization | No | N/A |
| HIE sharing | Pseudonymization | Yes | TTP |
| Vendor analytics | Anonymization | No | N/A |
| Test environments | Synthetic | N/A | N/A |
| Patient export | Selective de-id | Partial | Provider |
| Quality reporting | Safe Harbor | No | N/A |
| Benchmarking | Anonymization | No | N/A |

---

## Regulatory Quick Reference

| Regulation | Trigger | De-id Standard |
|------------|---------|----------------|
| **HIPAA** | PHI disclosure without authorization | Safe Harbor or Expert Determination |
| **GDPR** | EU resident data processing | Pseudonymization (still personal data) or Anonymization |
| **CCPA** | California resident data sale | De-identification per CCPA definition |
| **HITECH** | Breach notification | De-identified data exempt |
| **Common Rule** | Human subjects research | IRB-approved de-identification |
| **21 CFR Part 11** | FDA submissions | Audit trail required |

---

## References

- [HHS De-identification Guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html)
- [GDPR Article 4(5) - Pseudonymisation](https://gdpr-info.eu/art-4-gdpr/)
- [Common Rule 45 CFR 46](https://www.hhs.gov/ohrp/regulations-and-policy/regulations/45-cfr-46/)
- [Synthea Synthetic Data](https://synthetichealth.github.io/synthea/)
