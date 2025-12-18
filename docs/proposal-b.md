# Proposal B: Real-Time Proxy De-identification

This proposal describes a **transparent proxy server** that de-identifies FHIR data in real-time by intercepting traffic and rewriting responses using deterministic dictionary-based substitution.

## Overview

```mermaid
graph LR
    C[Client App] -->|Request| P[De-id Proxy]
    P -->|Request| A[Aidbox]
    A -->|PHI Response| P
    P -->|De-identified| C

    P --- D[(Swap Dictionary)]

    style P fill:#e07b53,stroke:#333
    style D fill:#5b8ed4,stroke:#333
```

**Key Characteristics:**
- **Real-time** - No batch processing, immediate response
- **Transparent** - Clients unaware of proxy, standard FHIR API
- **Deterministic** - Same input always produces same output
- **One-way** - Cannot reverse without dictionary access
- **Repeatable** - Consistent across requests and sessions

---

## Architecture

### Component Diagram

```mermaid
graph TB
    subgraph "Client Layer"
        C1[Research App]
        C2[Analytics Tool]
        C3[External Partner]
    end

    subgraph "De-identification Proxy"
        LB[Load Balancer]
        P1[Proxy Instance 1]
        P2[Proxy Instance 2]

        subgraph "Processing Pipeline"
            I[Request Interceptor]
            R[Response Rewriter]
            S[Swap Engine]
        end
    end

    subgraph "Storage"
        D[(Swap Dictionary)]
        L[(Audit Log)]
    end

    subgraph "Backend"
        A[Aidbox FHIR Server]
    end

    C1 --> LB
    C2 --> LB
    C3 --> LB
    LB --> P1
    LB --> P2
    P1 --> I
    P2 --> I
    I --> A
    A --> R
    R --> S
    S <--> D
    S --> L
    R --> LB

    style D fill:#5b8ed4
    style S fill:#e07b53
```

### Request/Response Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant S as Swap Engine
    participant D as Dictionary
    participant A as Aidbox

    C->>P: GET /fhir/Patient/123
    P->>A: GET /fhir/Patient/123
    A-->>P: Patient Resource (PHI)

Pr    rect rgba(224, 123, 83, 0.3)
        Note over P,D: De-identification Phase
        P->>S: Process Response

        loop Each PHI Field
            S->>D: Lookup "John Smith"
            alt Exists in Dictionary
                D-->>S: Return "Alex Johnson"
            else New Value
                S->>S: Generate Swap Value
                S->>D: Store Mapping
                D-->>S: Confirm
            end
        end

        S-->>P: Rewritten Resource
    end

    P-->>C: Patient Resource (De-identified)
```

---

## Swap Dictionary Design

### Dictionary Structure

```mermaid
erDiagram
    SWAP_DICTIONARY {
        string id PK
        string field_type
        string original_hash
        string swapped_value
        timestamp created_at
        int use_count
    }

    FIELD_TYPE {
        string type PK
        string generator
        json config
    }

    AUDIT_LOG {
        string id PK
        string dictionary_id FK
        string operation
        timestamp timestamp
        string client_id
    }

    SWAP_DICTIONARY ||--o{ AUDIT_LOG : generates
    FIELD_TYPE ||--o{ SWAP_DICTIONARY : defines
```

### Field Type Generators

```mermaid
flowchart LR
    subgraph "Input (PHI)"
        A1[John Smith]
        A2[1990-05-15]
        A3[123 Main St]
        A4[555-123-4567]
        A5[john@email.com]
    end

    subgraph "Generators"
        G1[Name Generator]
        G2[Date Shifter]
        G3[Address Generator]
        G4[Phone Generator]
        G5[Email Generator]
    end

    subgraph "Output (Swapped)"
        B1[Maria Garcia]
        B2[1990-08-22]
        B3[456 Oak Ave]
        B4[555-987-6543]
        B5[user_7f3a@example.com]
    end

    A1 --> G1 --> B1
    A2 --> G2 --> B2
    A3 --> G3 --> B3
    A4 --> G4 --> B4
    A5 --> G5 --> B5
```

### Deterministic Swap Process

```mermaid
flowchart TD
    A[Input Value] --> B[Compute HMAC-SHA256]
    B --> C{Exists in Dictionary?}

    C -->|Yes| D[Return Cached Swap]
    C -->|No| E[Generate New Swap]

    E --> F[Validate Uniqueness]
    F --> G{Unique?}
    G -->|No| E
    G -->|Yes| H[Store in Dictionary]
    H --> I[Return New Swap]

    D --> J[Output Value]
    I --> J

    style B fill:#5b8ed4
    style H fill:#e07b53
```

**Key:** Original value is never stored - only its hash. This ensures:
- Same input → Same hash → Same output (deterministic)
- Cannot reverse hash to get original (one-way)

---

## Processing Pipeline

### Resource Processing Flow

```mermaid
flowchart TD
    A[Incoming Response] --> B[Parse FHIR Resource]
    B --> C{Resource Type}

    C -->|Patient| D[Patient Processor]
    C -->|Practitioner| E[Practitioner Processor]
    C -->|Observation| F[Observation Processor]
    C -->|Other| G[Generic Processor]

    D --> H[Field Iterator]
    E --> H
    F --> H
    G --> H

    H --> I{Field Type?}

    I -->|identifier| J[Swap ID]
    I -->|name| K[Swap Name]
    I -->|address| L[Swap Address]
    I -->|telecom| M[Swap Contact]
    I -->|date| N[Shift Date]
    I -->|reference| O[Swap Reference]
    I -->|narrative| P[Scrub Text]

    J --> Q[Assemble Response]
    K --> Q
    L --> Q
    M --> Q
    N --> Q
    O --> Q
    P --> Q

    Q --> R[Return De-identified]
```

### Reference Consistency

```mermaid
graph TB
    subgraph "Original References"
        P1[Patient/123]
        O1[Observation.subject → Patient/123]
        C1[Condition.subject → Patient/123]
    end

    subgraph "Dictionary Lookup"
        D[Hash: abc123... → Patient/xyz789]
    end

    subgraph "Swapped References"
        P2[Patient/xyz789]
        O2[Observation.subject → Patient/xyz789]
        C2[Condition.subject → Patient/xyz789]
    end

    P1 --> D
    O1 --> D
    C1 --> D
    D --> P2
    D --> O2
    D --> C2
```

All references to `Patient/123` consistently become `Patient/xyz789` across all resources and requests.

---

## Proxy Implementation

### Technology Stack

```mermaid
graph TB
    subgraph "Proxy Server"
        N[Node.js / Go / Rust]

        subgraph "Components"
            H[HTTP Server]
            M[FHIR Parser]
            R[Rewriter Engine]
            C[Cache Layer]
        end
    end

    subgraph "Storage"
        RD[(Redis - Hot Cache)]
        PG[(PostgreSQL - Dictionary)]
    end

    H --> M
    M --> R
    R --> C
    C <--> RD
    RD <--> PG

    style N fill:#4a9c4a
    style RD fill:#d95f5f
    style PG fill:#4a7fd4
```

### Proxy Modes

```mermaid
flowchart LR
    subgraph "Mode: Intercept All"
        A1[All Requests] --> B1[Proxy] --> C1[All De-identified]
    end

    subgraph "Mode: Selective"
        A2[Request + Header] --> B2{X-DeIdentify?}
        B2 -->|Yes| C2[De-identify]
        B2 -->|No| D2[Pass Through]
    end

    subgraph "Mode: Allowlist"
        A3[Request] --> B3{Client Allowed?}
        B3 -->|Research Client| C3[De-identify]
        B3 -->|Clinical Client| D3[Full PHI]
    end
```

---

## Configuration

### Proxy Configuration Schema

```yaml
proxy:
  listen: 0.0.0.0:8081
  target: http://aidbox:8080
  mode: intercept_all  # intercept_all | selective | allowlist

dictionary:
  type: postgresql
  connection: postgresql://user:pass@db:5432/swapdict
  cache:
    type: redis
    url: redis://cache:6379
    ttl: 3600

processing:
  resources:
    Patient:
      fields:
        - path: name
          type: name
          generator: realistic
        - path: birthDate
          type: date
          shift_days: 180
        - path: address
          type: address
          generator: same_state
        - path: telecom
          type: contact
          generator: random
        - path: identifier
          type: identifier
          generator: uuid

    Practitioner:
      fields:
        - path: name
          type: name
        - path: identifier
          type: identifier

  references:
    strategy: consistent_hash

  narrative:
    strategy: scrub  # scrub | remove | passthrough

audit:
  enabled: true
  storage: postgresql
  retention_days: 365
```

### Field Generator Options

```mermaid
classDiagram
    class Generator {
        <<interface>>
        +generate(original: string): string
        +isValid(value: string): boolean
    }

    class NameGenerator {
        +locale: string
        +preserveGender: boolean
        +generate()
    }

    class DateShifter {
        +minDays: number
        +maxDays: number
        +preserveYear: boolean
        +generate()
    }

    class AddressGenerator {
        +preserveState: boolean
        +preserveZip3: boolean
        +generate()
    }

    class IdentifierGenerator {
        +format: string
        +prefix: string
        +generate()
    }

    class ContactGenerator {
        +type: phone|email|fax
        +generate()
    }

    Generator <|-- NameGenerator
    Generator <|-- DateShifter
    Generator <|-- AddressGenerator
    Generator <|-- IdentifierGenerator
    Generator <|-- ContactGenerator
```

---

## Deployment

### Docker Compose Setup

```mermaid
graph TB
    subgraph "Docker Network"
        subgraph "Frontend"
            P[De-id Proxy :8081]
        end

        subgraph "Backend"
            A[Aidbox :8080]
            DB1[(Aidbox PostgreSQL)]
        end

        subgraph "Dictionary Services"
            R[(Redis Cache)]
            DB2[(Dictionary PostgreSQL)]
        end
    end

    Client --> P
    P --> A
    A --> DB1
    P --> R
    R --> DB2

    style P fill:#e07b53
```

### Kubernetes Deployment

```mermaid
graph TB
    subgraph "Ingress"
        I[Ingress Controller]
    end

    subgraph "De-id Namespace"
        subgraph "Proxy Deployment"
            P1[Pod 1]
            P2[Pod 2]
            P3[Pod 3]
        end
        SVC1[Proxy Service]
        HPA[HorizontalPodAutoscaler]
    end

    subgraph "Data Namespace"
        A[Aidbox StatefulSet]
        SVC2[Aidbox Service]
    end

    subgraph "Storage"
        PVC1[(Dictionary PVC)]
        PVC2[(Redis PVC)]
    end

    I --> SVC1
    SVC1 --> P1
    SVC1 --> P2
    SVC1 --> P3
    P1 --> SVC2
    P2 --> SVC2
    P3 --> SVC2
    SVC2 --> A
    HPA --> P1
    HPA --> P2
    HPA --> P3
    P1 --> PVC1
    P1 --> PVC2

    style P1 fill:#e07b53
    style P2 fill:#e07b53
    style P3 fill:#e07b53
```

---

## Security Model

### Data Flow Security

```mermaid
flowchart TB
    subgraph "Trust Boundary"
        C[Client] -->|TLS| P[Proxy]
        P -->|Internal TLS| A[Aidbox]
    end

    subgraph "Secure Storage"
        P --> D[(Encrypted Dictionary)]
        D --> K[Encryption Key in KMS]
    end

    subgraph "Audit"
        P --> L[(Tamper-proof Log)]
    end

    style D fill:#5b8ed4
    style K fill:#d95f5f
```

### Access Control

```mermaid
flowchart TD
    A[Request] --> B{Authentication}
    B -->|Invalid| C[401 Unauthorized]
    B -->|Valid| D{Authorization}

    D -->|No Access| E[403 Forbidden]
    D -->|Read Only| F[GET Methods Only]
    D -->|Full Access| G[All Methods]

    F --> H[Process & De-identify]
    G --> H

    H --> I[Response]
```

### Dictionary Protection

| Threat | Mitigation |
|--------|------------|
| Dictionary theft | Encryption at rest (AES-256) |
| Memory dump | Secure enclave / HSM for keys |
| Unauthorized access | RBAC + audit logging |
| Backup exposure | Encrypted backups, separate keys |

---

## Performance Considerations

### Latency Impact

```mermaid
graph LR
    subgraph "Without Proxy"
        A1[Client] -->|50ms| B1[Aidbox]
    end

    subgraph "With Proxy"
        A2[Client] -->|5ms| P[Proxy]
        P -->|50ms| B2[Aidbox]
        P -->|2ms| C[Cache Hit]
        P -->|10ms| D[Cache Miss + DB]
    end
```

| Scenario | Added Latency |
|----------|---------------|
| Cache hit (95%) | ~5-10ms |
| Cache miss | ~15-25ms |
| Large Bundle | ~50-100ms |

### Scaling Strategy

```mermaid
graph TB
    subgraph "Horizontal Scaling"
        LB[Load Balancer]
        P1[Proxy 1]
        P2[Proxy 2]
        P3[Proxy N]
    end

    subgraph "Shared State"
        R[(Redis Cluster)]
        DB[(PostgreSQL)]
    end

    LB --> P1
    LB --> P2
    LB --> P3
    P1 --> R
    P2 --> R
    P3 --> R
    R --> DB
```

**Stateless proxies** - All state in shared Redis/PostgreSQL, enabling horizontal scaling.

---

## Comparison: Proposal A vs B

| Aspect | Proposal A (Batch) | Proposal B (Proxy) |
|--------|-------------------|-------------------|
| **Latency** | High (batch job) | Low (real-time) |
| **Data freshness** | Stale (periodic) | Current (live) |
| **Storage** | Duplicate FHIR store | Dictionary only |
| **Complexity** | Lower | Higher |
| **Consistency** | Point-in-time | Always consistent |
| **Use case** | Research exports | Live analytics |

### When to Use Proposal B

```mermaid
flowchart TD
    A[Requirements] --> B{Real-time needed?}
    B -->|No| C[Use Proposal A]
    B -->|Yes| D{Data volume?}

    D -->|Low-Medium| E[Proposal B: Single Proxy]
    D -->|High| F{Budget?}

    F -->|Limited| G[Proposal A + Caching]
    F -->|Available| H[Proposal B: Scaled Cluster]

    style E fill:#9f9
    style H fill:#9f9
    style C fill:#ff9
    style G fill:#ff9
```

---

## Implementation Phases

```mermaid
gantt
    title Proposal B Implementation
    dateFormat  YYYY-MM-DD

    section Phase 1: Core
    Proxy skeleton           :p1, 2025-01-01, 14d
    Dictionary storage       :p2, after p1, 10d
    Basic field swapping     :p3, after p1, 14d

    section Phase 2: Processing
    Patient resource         :p4, after p3, 7d
    All HIGH tier resources  :p5, after p4, 14d
    Reference consistency    :p6, after p4, 10d

    section Phase 3: Production
    Redis caching            :p7, after p5, 7d
    Audit logging            :p8, after p6, 7d
    Load testing             :p9, after p7, 7d

    section Phase 4: Advanced
    Narrative scrubbing      :p10, after p9, 14d
    Kubernetes deployment    :p11, after p9, 10d
    Monitoring & alerts      :p12, after p11, 7d
```

---

## API Examples

### Standard Request (Transparent)

```http
GET /fhir/Patient/123
Host: deid-proxy.example.com
Authorization: Bearer <token>
```

**Response (De-identified):**
```json
{
  "resourceType": "Patient",
  "id": "a7f3b2c1",
  "name": [{
    "family": "Garcia",
    "given": ["Maria", "Elena"]
  }],
  "birthDate": "1990-08-22",
  "address": [{
    "line": ["456 Oak Avenue"],
    "city": "Springfield",
    "state": "IL",
    "postalCode": "627**"
  }]
}
```

### Selective De-identification

```http
GET /fhir/Patient/123
Host: deid-proxy.example.com
X-DeIdentify: true
X-DeIdentify-Profile: research
```

### Bundle Processing

```http
GET /fhir/Patient?_include=Patient:organization
Host: deid-proxy.example.com
```

All resources in Bundle are consistently de-identified with reference integrity maintained.

---

## Summary

| Component | Technology | Purpose |
|-----------|------------|---------|
| Proxy Server | Go / Node.js | Request interception |
| Dictionary | PostgreSQL | Persistent swap mappings |
| Cache | Redis | Low-latency lookups |
| Generators | Faker libraries | Realistic swap values |
| Audit | PostgreSQL + Timestamps | Compliance trail |

### Recommended Stack

```
Go (high performance) + PostgreSQL + Redis + Docker/K8s
```
