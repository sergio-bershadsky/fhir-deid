# De-identification Service Proposal

This document outlines the architecture and implementation proposal for a FHIR de-identification service for Aidbox.

## Overview

The service will provide configurable de-identification of FHIR resources, supporting both **pseudonymization** (reversible) and **anonymization** (irreversible) modes.

```mermaid
graph LR
    A[Source Aidbox] --> B[De-identification Service]
    B --> C[De-identified Aidbox]
    B --> D[(Key Vault)]

    style B fill:#e07b53,stroke:#333
    style D fill:#5b8ed4,stroke:#333
```

## Architecture

### High-Level Components

```mermaid
graph TB
    subgraph Input
        A1[FHIR API]
        A2[Bulk Export ndjson]
        A3[Bundle Upload]
    end

    subgraph "De-identification Service"
        B1[Resource Router]
        B2[Field Processor]
        B3[Reference Resolver]
        B4[Audit Logger]
    end

    subgraph Storage
        C1[(Target FHIR Server)]
        C2[(Key Vault)]
        C3[(Audit Log)]
    end

    A1 --> B1
    A2 --> B1
    A3 --> B1
    B1 --> B2
    B2 --> B3
    B3 --> C1
    B2 <--> C2
    B4 --> C3
    B1 --> B4
```

### Data Flow

```mermaid
sequenceDiagram
    participant S as Source
    participant R as Router
    participant P as Processor
    participant K as Key Vault
    participant T as Target

    S->>R: FHIR Resource
    R->>R: Identify Resource Type
    R->>P: Route to Processor

    alt Pseudonymization Mode
        P->>K: Get/Create Pseudonym
        K-->>P: Return Pseudonym
    else Anonymization Mode
        P->>P: Generate Random ID
    end

    P->>P: Process Fields
    P->>P: Update References
    P->>T: Store De-identified Resource
    T-->>S: Confirmation
```

## Processing Pipeline

### Resource Processing Flow

```mermaid
flowchart TD
    A[Incoming Resource] --> B{Resource Type?}

    B -->|HIGH tier| C[Full De-identification]
    B -->|MIDDLE tier| D[Reference + Sensitive Fields]
    B -->|LOW tier| E[Reference Update Only]

    C --> F[Process Identifiers]
    F --> G[Process Demographics]
    G --> H[Process Dates]

    D --> I[Process Patient Reference]
    I --> J[Process Sensitive Values]

    E --> K[Update Resource References]

    H --> L[Update All References]
    J --> L
    K --> L

    L --> M[Apply Security Labels]
    M --> N[Output Resource]
```

### Field Processing Rules

```mermaid
flowchart LR
    subgraph "Field Types"
        A1[Identifier]
        A2[Name]
        A3[Address]
        A4[Date]
        A5[Reference]
        A6[Narrative]
    end

    subgraph "Actions"
        B1[Hash/Pseudonymize]
        B2[Remove/Mask]
        B3[Generalize]
        B4[Shift]
        B5[Remap]
        B6[NLP Scrub]
    end

    A1 --> B1
    A2 --> B2
    A3 --> B3
    A4 --> B4
    A5 --> B5
    A6 --> B6
```

## Reference Integrity

### Cross-Resource Reference Handling

```mermaid
graph TB
    subgraph "Original Data"
        P1[Patient/123]
        O1[Observation]
        C1[Condition]
        O1 -->|subject| P1
        C1 -->|subject| P1
    end

    subgraph "Hash Function"
        H[HMAC-SHA256<br/>with secret key]
    end

    subgraph "De-identified Data"
        P2[Patient/a3c024f...]
        O2[Observation]
        C2[Condition]
        O2 -->|subject| P2
        C2 -->|subject| P2
    end

    P1 --> H
    H --> P2
```

### Reference Resolution Process

```mermaid
sequenceDiagram
    participant R as Resource
    participant M as ID Mapper
    participant K as Key Store

    R->>M: Original Reference (Patient/123)
    M->>K: Lookup existing mapping

    alt Mapping exists
        K-->>M: Return cached pseudonym
    else New ID
        M->>M: Generate HMAC-SHA256
        M->>K: Store mapping
        K-->>M: Confirm stored
    end

    M-->>R: Pseudonymized Reference (Patient/a3c024f...)
```

## Configuration

### Processing Modes

```mermaid
graph TD
    subgraph "Mode Selection"
        A{Use Case?}
    end

    A -->|Research Export| B[Anonymization]
    A -->|Clinical Follow-up| C[Pseudonymization]
    A -->|Regulatory Audit| D[Safe Harbor]

    B --> B1[Irreversible]
    B --> B2[No Key Storage]
    B --> B3[Maximum Privacy]

    C --> C1[Reversible]
    C --> C2[Secure Key Vault]
    C --> C3[Re-identification Possible]

    D --> D1[Remove 18 Identifiers]
    D --> D2[HIPAA Compliant]
    D --> D3[Date Generalization]
```

### Configuration Schema

```mermaid
classDiagram
    class Config {
        +mode: Mode
        +dateShift: DateShiftConfig
        +geographic: GeoConfig
        +resources: ResourceConfig[]
    }

    class Mode {
        <<enumeration>>
        ANONYMIZE
        PSEUDONYMIZE
        SAFE_HARBOR
    }

    class DateShiftConfig {
        +enabled: boolean
        +minDays: number
        +maxDays: number
        +preserveYear: boolean
    }

    class GeoConfig {
        +zipCodeDigits: number
        +removeStreet: boolean
        +removeCity: boolean
    }

    class ResourceConfig {
        +resourceType: string
        +fields: FieldRule[]
    }

    class FieldRule {
        +path: string
        +action: Action
    }

    Config --> Mode
    Config --> DateShiftConfig
    Config --> GeoConfig
    Config --> ResourceConfig
    ResourceConfig --> FieldRule
```

## Deployment Options

### Option 1: Sidecar Proxy

```mermaid
graph LR
    subgraph "Client"
        A[Application]
    end

    subgraph "De-id Layer"
        B[Proxy Service]
    end

    subgraph "Backend"
        C[Aidbox]
    end

    A -->|Request| B
    B -->|De-identified| A
    B <-->|Original| C

    style B fill:#e07b53
```

**Pros:** Transparent, no client changes
**Cons:** Latency, single point of failure

### Option 2: Batch Export Pipeline

```mermaid
graph LR
    subgraph "Source"
        A[Aidbox Primary]
    end

    subgraph "Pipeline"
        B[Bulk Export]
        C[De-id Service]
        D[Bulk Import]
    end

    subgraph "Target"
        E[Aidbox Research]
    end

    A --> B
    B --> C
    C --> D
    D --> E

    style C fill:#e07b53
```

**Pros:** Scalable, isolated
**Cons:** Not real-time, storage overhead

### Option 3: Aidbox Integration

```mermaid
graph TB
    subgraph "Aidbox"
        A[FHIR API]
        B[De-id Module]
        C[Storage]

        A --> B
        B --> C
    end

    D[Client] --> A

    style B fill:#e07b53
```

**Pros:** Native integration, best performance
**Cons:** Requires Aidbox customization

## Security Model

### Key Management

```mermaid
graph TB
    subgraph "Security Boundary"
        A[De-id Service]
        B[(Key Vault)]
        C[HSM]
    end

    subgraph "Audit"
        D[(Audit Log)]
    end

    A <-->|Encrypt/Decrypt| B
    B <-->|Key Storage| C
    A -->|Log Access| D

    style B fill:#5b8ed4
    style C fill:#d95f5f
```

### Access Control

```mermaid
flowchart TD
    A[Request] --> B{Authenticated?}
    B -->|No| C[Reject]
    B -->|Yes| D{Authorized Role?}
    D -->|No| C
    D -->|Yes| E{Operation Type?}

    E -->|De-identify| F[Process]
    E -->|Re-identify| G{Has Re-id Permission?}
    E -->|Export Keys| H{Is Admin?}

    G -->|Yes| I[Reverse Lookup]
    G -->|No| C
    H -->|Yes| J[Export]
    H -->|No| C
```

## Implementation Phases

```mermaid
gantt
    title Implementation Roadmap
    dateFormat  YYYY-MM-DD
    section Phase 1
    Core Engine           :p1, 2025-01-01, 30d
    Patient Resource      :p2, after p1, 14d
    Reference Handling    :p3, after p1, 14d

    section Phase 2
    All HIGH Resources    :p4, after p2, 21d
    Date Shifting         :p5, after p3, 14d
    Geographic Gen.       :p6, after p5, 7d

    section Phase 3
    MIDDLE Resources      :p7, after p4, 21d
    Batch Pipeline        :p8, after p6, 14d

    section Phase 4
    NLP Free-text         :p9, after p7, 30d
    Audit System          :p10, after p8, 14d
    Production Deploy     :p11, after p10, 7d
```

## API Design

### Endpoints

```mermaid
graph LR
    subgraph "De-identification API"
        A[POST /deidentify]
        B[POST /deidentify/batch]
        C[GET /deidentify/status/:id]
        D[POST /reidentify]
    end

    subgraph "Admin API"
        E[GET /config]
        F[PUT /config]
        G[GET /audit]
    end
```

### Request/Response Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant E as Engine
    participant S as Storage

    C->>A: POST /deidentify/batch
    A->>A: Validate Request
    A->>E: Queue Job
    A-->>C: 202 Accepted {jobId}

    loop Process Resources
        E->>E: De-identify Resource
        E->>S: Store Result
    end

    C->>A: GET /deidentify/status/{jobId}
    A-->>C: 200 {status: complete, count: 1000}
```

## Summary

| Component | Technology | Purpose |
|-----------|------------|---------|
| Core Engine | Python/Go | Resource processing |
| Key Vault | HashiCorp Vault | Pseudonym mapping |
| Queue | Redis/RabbitMQ | Batch job management |
| Storage | PostgreSQL | Audit logs |
| API | REST/gRPC | Service interface |

### Recommended Approach

1. **Start with Batch Pipeline** (Option 2) for initial implementation
2. **Use Pseudonymization** as default mode with HMAC-SHA256
3. **Implement HIGH tier resources first** (Patient, Practitioner, RelatedPerson)
4. **Add NLP processing** in later phase for narrative fields
