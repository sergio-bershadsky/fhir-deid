# Unstructured Data De-identification

Strategies for de-identifying PDFs, images, clinical notes, and communication text **without large LLM involvement**.

## Data Types in FHIR

```mermaid
flowchart TB
    subgraph "Structured Data"
        S1[Patient demographics]
        S2[Observations/vitals]
        S3[Medications]
        S4[Conditions]
    end

    subgraph "Unstructured Data"
        U1[DocumentReference - PDFs, scans]
        U2[Media - images, audio, video]
        U3[DiagnosticReport.text - narratives]
        U4[*.text - any resource narrative]
        U5[Communication - messages]
        U6[Annotation - comments]
    end

    S1 --> E1[Field-level rules]
    U1 --> E2[Content extraction + NER]

    style U1 fill:#e07b53
    style U2 fill:#e07b53
    style U3 fill:#e07b53
    style U4 fill:#e07b53
    style U5 fill:#e07b53
    style U6 fill:#e07b53
```

---

## Current Proposal Gaps

| Proposal | Structured Data | Unstructured Data |
|----------|----------------|-------------------|
| **A - Batch** | Field rules | "NLP Scrub" (undefined) |
| **B - Proxy** | Swap Engine | `narrative: scrub` (undefined) |
| **C - Vault** | PII extraction | Not addressed |

**Problem:** All proposals defer unstructured data to "NLP" without specifying implementation.

---

## Lightweight Processing Stack

```mermaid
flowchart TD
    subgraph "No LLM Required"
        R[Regex Patterns]
        D[Dictionary/Gazetteer]
        N[Small NER Models]
        O[OCR + Heuristics]
    end

    subgraph "Tools"
        T1[Microsoft Presidio]
        T2[spaCy en_core_web_lg]
        T3[DICOM Anonymizers]
        T4[Tesseract OCR]
    end

    R --> T1
    D --> T1
    N --> T2
    O --> T4

    style R fill:#4a9c4a,color:#fff
    style D fill:#4a9c4a,color:#fff
    style N fill:#5b8ed4,color:#fff
    style O fill:#e07b53
```

### Why Avoid Large LLMs?

| Concern | LLM Risk | Lightweight Alternative |
|---------|----------|------------------------|
| **Cost** | $0.01-0.10 per 1K tokens | Free / self-hosted |
| **Latency** | 500ms-3s per call | <50ms local |
| **Data leakage** | Data sent to API | On-premises only |
| **Consistency** | Non-deterministic | Reproducible |
| **Compliance** | BAA complexity | Full control |

---

## Architecture by Data Type

### 1. Free Text (Narratives, Notes)

```mermaid
flowchart LR
    subgraph "Input"
        T[Clinical Note Text]
    end

    subgraph "Processing Pipeline"
        direction TB
        P1[1. Regex Patterns]
        P2[2. Dictionary Lookup]
        P3[3. NER Model]
        P4[4. Context Rules]
    end

    subgraph "Output"
        O[Redacted Text]
    end

    T --> P1 --> P2 --> P3 --> P4 --> O
```

**Recommended Stack:**

```mermaid
graph TB
    subgraph "Microsoft Presidio"
        A[AnalyzerEngine]
        B[Pattern Recognizers]
        C[NER Recognizer - spaCy]
        D[AnonymizerEngine]
    end

    subgraph "spaCy Model"
        E[en_core_web_lg - 560MB]
        F[Entities: PERSON, GPE, DATE, ORG]
    end

    A --> B
    A --> C
    C --> E
    A --> D

    style E fill:#5b8ed4,color:#fff
```

**Processing Layers:**

| Layer | Method | Detects | False Positives |
|-------|--------|---------|-----------------|
| 1. Regex | Pattern matching | SSN, MRN, phone, email, IP | Medium |
| 2. Dictionary | Gazetteer lookup | Names, locations, drugs | Low |
| 3. NER | spaCy model | PERSON, GPE, DATE | Low |
| 4. Context | Rule-based | "Patient:" prefix, age mentions | Low |

### 2. Scanned Documents (PDFs, Images)

```mermaid
flowchart TD
    subgraph "Input"
        P[Scanned PDF / Image]
    end

    subgraph "OCR Layer"
        O1[Tesseract OCR]
        O2[Document Layout Analysis]
        O3[Text Extraction]
    end

    subgraph "PHI Detection"
        D1[Regex Patterns]
        D2[NER on extracted text]
        D3[Coordinate mapping]
    end

    subgraph "Redaction"
        R1[Pixel-level blackout]
        R2[Generate clean PDF]
    end

    P --> O1 --> O2 --> O3
    O3 --> D1 --> D2 --> D3
    D3 --> R1 --> R2
```

**Recommended Stack:**

| Component | Tool | License |
|-----------|------|---------|
| OCR Engine | Tesseract 5.x | Apache 2.0 |
| PDF Processing | pdf2image, PyMuPDF | GPL/AGPL |
| Layout | LayoutParser | Apache 2.0 |
| Redaction | PIL/Pillow | HPND |

### 3. DICOM Medical Images

```mermaid
flowchart TD
    subgraph "DICOM Input"
        I[DICOM File]
        M[Metadata Tags]
        P[Pixel Data]
    end

    subgraph "Metadata De-id"
        M1[Tag Ruleset]
        M2[Keep/Remove/Hash]
        M3[Date Shift]
    end

    subgraph "Pixel De-id"
        P1[Detect burned-in text]
        P2[OCR regions]
        P3[Blackout PHI areas]
        P4[Skull stripping - MRI]
    end

    I --> M --> M1 --> M2 --> M3
    I --> P --> P1 --> P2 --> P3

    style P4 fill:#e07b53
```

**DICOM Tag Actions:**

| Action | Description | Example Tags |
|--------|-------------|--------------|
| **Remove** | Delete entirely | PatientName, PatientID |
| **Keep** | Retain as-is | Modality, BodyPart |
| **Hash** | Consistent pseudonym | StudyInstanceUID |
| **DateShift** | Shift by fixed offset | StudyDate, PatientBirthDate |
| **Encrypt** | Reversible encryption | AccessionNumber |

**Recommended Tools:**

| Tool | Focus | Notes |
|------|-------|-------|
| RSNA CTP | Clinical Trial Processor | High customization, recommended |
| Microsoft DICOM Anonymizer | Azure integration | Docker/CLI available |
| pydicom + deid | Python library | Programmatic control |
| PixelMed | Burned-in text | Pixel blackout |

### 4. Communication Text (Messages, Annotations)

```mermaid
flowchart LR
    subgraph "FHIR Resources"
        C1[Communication.payload]
        C2[Annotation.text]
        C3[CommunicationRequest]
    end

    subgraph "Processing"
        P[Same as Free Text Pipeline]
    end

    subgraph "Considerations"
        N1[Shorter text = less context]
        N2[Higher false positive rate]
        N3[Preserve clinical meaning]
    end

    C1 --> P
    C2 --> P
    C3 --> P
    P --> N1
```

---

## HIPAA Safe Harbor Patterns

The 18 PHI identifiers with regex-based detection:

```mermaid
flowchart TB
    subgraph "High Regex Accuracy"
        H1[SSN: \d{3}-\d{2}-\d{4}]
        H2[Phone: various formats]
        H3[Email: standard pattern]
        H4[IP: \d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}]
        H5[URLs: http/https pattern]
        H6[Fax: phone-like]
        H7[ZIP: \d{5}(-\d{4})?]
    end

    subgraph "Medium - Need NER"
        M1[Names - PERSON entity]
        M2[Addresses - GPE + heuristics]
        M3[Dates - DATE entity + context]
        M4[Ages >89 - number + context]
    end

    subgraph "Low - Domain Specific"
        L1[MRN - institution-specific format]
        L2[Device IDs - varies]
        L3[License numbers - state formats]
        L4[Account numbers - varies]
        L5[Vehicle IDs - VIN pattern]
        L6[Biometric - not in text]
        L7[Photos - image processing]
    end

    style H1 fill:#4a9c4a,color:#fff
    style H2 fill:#4a9c4a,color:#fff
    style H3 fill:#4a9c4a,color:#fff
    style M1 fill:#5b8ed4,color:#fff
    style L1 fill:#e07b53
```

### Sample Regex Patterns

```yaml
patterns:
  ssn:
    regex: '\b\d{3}[-\s]?\d{2}[-\s]?\d{4}\b'
    validation:
      - first_three_not_in: [000, 666, 900-999]
      - middle_two_not: 00
      - last_four_not: 0000

  phone_us:
    regex: '\b(?:\+1[-.\s]?)?(?:\([2-9]\d{2}\)|[2-9]\d{2})[-.\s]?\d{3}[-.\s]?\d{4}\b'

  email:
    regex: '\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'

  mrn_generic:
    regex: '\b(?:MRN|MR#?|Medical Record)[\s:]*([A-Z0-9]{6,12})\b'
    note: "Customize per institution"

  date_full:
    regex: '\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b'

  age_over_89:
    regex: '\b(9[0-9]|1[0-4][0-9]|150)[\s-]?(years?|y\.?o\.?|yr)\b'
```

---

## Integration with Proposals

### Proposal A Enhancement

```mermaid
flowchart TD
    subgraph "Batch Pipeline"
        BP1[Bulk Export]
        BP2[Structured De-id]
        BP3[Unstructured Processor]
        BP4[Import to Research DB]
    end

    subgraph "Unstructured Processor Details"
        U1[Extract attachments]
        U2[Route by MIME type]
        U3[Process with appropriate tool]
        U4[Reattach de-id content]
    end

    BP1 --> BP2 --> BP3 --> BP4
    BP3 --> U1 --> U2
    U2 -->|text/*| T[Text Pipeline]
    U2 -->|application/pdf| P[PDF Pipeline]
    U2 -->|application/dicom| D[DICOM Pipeline]
    U2 -->|image/*| I[Image Pipeline]

    T --> U4
    P --> U4
    D --> U4
    I --> U4
```

### Proposal B Enhancement

```mermaid
flowchart TD
    subgraph "Real-Time Proxy"
        RP1[Request Intercept]
        RP2[Response Intercept]
    end

    subgraph "Attachment Handler"
        AH1{Has attachments?}
        AH2[Extract & cache]
        AH3[De-id async]
        AH4[Return placeholder]
        AH5[Serve from cache]
    end

    RP2 --> AH1
    AH1 -->|Yes| AH2 --> AH3
    AH3 -->|Processing| AH4
    AH3 -->|Complete| AH5

    style AH4 fill:#e07b53
```

**Note:** Real-time unstructured processing adds significant latency. Consider:
- Return placeholder with processing status
- Async processing with webhook callback
- Pre-process during off-peak hours

### Proposal C Enhancement

```mermaid
flowchart TD
    subgraph "Write Path"
        W1[Clinical App]
        W2[PII Vault Proxy]
        W3[Attachment Processor]
        W4[PII Vault - stores original]
        W5[Aidbox - stores de-id version]
    end

    W1 --> W2
    W2 --> W3
    W3 -->|Original| W4
    W3 -->|De-identified| W5

    subgraph "Attachment Processor Details"
        AP1[Extract attachment]
        AP2[Store original in vault]
        AP3[Run de-id pipeline]
        AP4[Replace in resource]
    end

    AP1 --> AP2 --> AP3 --> AP4
```

---

## Implementation Recommendations

### Recommended Tech Stack

```mermaid
graph TB
    subgraph "Core NLP"
        S[spaCy en_core_web_lg]
        P[Microsoft Presidio]
    end

    subgraph "Document Processing"
        T[Tesseract 5.x OCR]
        PDF[PyMuPDF / pdf2image]
    end

    subgraph "Medical Imaging"
        D[pydicom + deid]
        C[RSNA CTP]
    end

    subgraph "Infrastructure"
        R[Redis - caching]
        PG[PostgreSQL - patterns]
    end

    P --> S
    P --> T
    P --> PDF
```

### Model Sizes vs LLMs

| Model | Size | RAM | Latency | Accuracy |
|-------|------|-----|---------|----------|
| spaCy en_core_web_sm | 12MB | 100MB | 5ms | Good |
| spaCy en_core_web_lg | 560MB | 1GB | 15ms | Better |
| Presidio + spaCy lg | 600MB | 1.2GB | 25ms | Best (no LLM) |
| Clinical BERT | 440MB | 2GB | 100ms | Excellent |
| GPT-4 API | N/A | N/A | 500-3000ms | Excellent |

**Recommendation:** Use `en_core_web_lg` + Presidio for best balance of accuracy and performance without LLMs.

### Processing Time Estimates

| Data Type | Volume | Lightweight | With LLM |
|-----------|--------|-------------|----------|
| Clinical note (1KB) | 1 | 25ms | 800ms |
| Clinical notes | 1000 | 25 sec | 13 min |
| Scanned PDF (5 pages) | 1 | 3 sec | 15 sec |
| DICOM study | 100 images | 30 sec | N/A |
| Full patient record | 1 | 5 sec | 2 min |

---

## Confidence Scoring

```mermaid
flowchart TD
    subgraph "Detection Confidence"
        H[High: >95%]
        M[Medium: 80-95%]
        L[Low: <80%]
    end

    subgraph "Actions"
        A1[Auto-redact]
        A2[Flag for review]
        A3[Human review required]
    end

    H --> A1
    M --> A2
    L --> A3

    subgraph "Confidence Factors"
        F1[Pattern match strength]
        F2[Context validation]
        F3[Multiple detector agreement]
    end

    F1 --> H
    F2 --> M
    F3 --> H
```

### Quality Assurance

| Approach | Effort | Coverage |
|----------|--------|----------|
| **Automated testing** | Low | Regression on known patterns |
| **Sample review** | Medium | Random 5% manual check |
| **Red team testing** | High | Adversarial PHI injection |
| **Dual-pass processing** | Medium | Run 2 tools, compare results |

---

## Configuration Schema

```yaml
unstructured_processing:
  text:
    enabled: true
    engine: presidio
    model: en_core_web_lg
    recognizers:
      - type: pattern
        entities: [SSN, PHONE, EMAIL, IP_ADDRESS]
      - type: ner
        entities: [PERSON, GPE, DATE_TIME, ORG]
      - type: custom
        name: mrn_recognizer
        patterns:
          - regex: 'MRN[\s:]*([A-Z0-9]{8})'
            score: 0.9

    anonymizers:
      PERSON:
        type: replace
        new_value: "[REDACTED]"
      DATE_TIME:
        type: mask
        masking_char: "X"
        chars_to_mask: 10
      SSN:
        type: hash
        hash_type: sha256

    confidence_threshold: 0.7

  pdf:
    enabled: true
    ocr_engine: tesseract
    language: eng
    dpi: 300
    preprocessing:
      - deskew
      - denoise
    output_format: pdf  # or text_only

  dicom:
    enabled: true
    tool: pydicom
    tag_actions:
      PatientName: remove
      PatientID: hash
      PatientBirthDate: dateshift
      StudyDate: dateshift
      InstitutionName: remove
      ReferringPhysicianName: remove
    dateshift_days: 90
    burned_in_text:
      enabled: true
      regions: auto  # or manual coordinates

  audio_video:
    enabled: false  # Requires transcription first
    transcribe_with: whisper_local  # Local Whisper model
    then_apply: text_pipeline
```

---

## FHIR Resource Mapping

| Resource | Field | Type | Handler |
|----------|-------|------|---------|
| DocumentReference | attachment.data | base64 | PDF/Image pipeline |
| DocumentReference | attachment.url | URL | Fetch then process |
| DiagnosticReport | text.div | HTML/XHTML | Text pipeline |
| Media | content.data | base64 | Image pipeline |
| Communication | payload.contentString | string | Text pipeline |
| Observation | note | Annotation[] | Text pipeline |
| Any | text.div | Narrative | Text pipeline |
| ImagingStudy | series.instance | DICOM refs | DICOM pipeline |

---

## References

- [Microsoft Presidio](https://microsoft.github.io/presidio/) - PII detection framework
- [spaCy NER Models](https://spacy.io/models) - Named entity recognition
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) - Open source OCR
- [RSNA Clinical Trial Processor](https://www.rsna.org/practice-tools/clinical-trial-processor) - DICOM de-id
- [pydicom + deid](https://github.com/pydicom/deid) - Python DICOM anonymization
- [John Snow Labs NLP](https://www.johnsnowlabs.com/deidentification/) - Healthcare NLP
- [HHS De-identification Guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html) - HIPAA standards
- [Open Source PHI De-identification Review](https://intuitionlabs.ai/articles/open-source-phi-de-identification-tools) - Tool comparison
