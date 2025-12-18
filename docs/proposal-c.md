# Proposal C: Zero-Trust Aidbox with PII Vault Proxy

This proposal describes an architecture where **Aidbox stores only de-identified data** (zero-trust zone) while a **trusted proxy server maintains the PII vault**. Data is always research-ready in Aidbox; the proxy re-hydrates PII on demand for authorized clinical access.

## Concept

```mermaid
graph LR
    subgraph "Trusted Zone"
        C[Clinical App]
        P[PII Vault Proxy]
        V[(PII Vault)]
    end

    subgraph "Zero-Trust Zone"
        A[Aidbox]
        D[(De-identified Data)]
    end

    C -->|Full PHI| P
    P -->|De-identified| A
    A --> D
    P --> V

    style P fill:#4a9c4a,stroke:#333,color:#fff
    style V fill:#4a9c4a,stroke:#333,color:#fff
    style A fill:#d95f5f,stroke:#333
    style D fill:#d95f5f,stroke:#333
```

**Key Principle:** Aidbox never sees or stores PII. It's always "clean" and research-ready.

---

## Architecture Overview

### Trust Zones

```mermaid
graph TB
    subgraph "HIGH TRUST - PII Vault Zone"
        direction TB
        P[PII Vault Proxy]
        V[(Encrypted PII Store)]
        K[Key Management HSM]

        P <--> V
        V <--> K
    end

    subgraph "ZERO TRUST - Research Zone"
        direction TB
        A[Aidbox FHIR Server]
        DB[(De-identified FHIR Data)]
        R[Research Apps]
        ML[ML Pipelines]

        A <--> DB
        R --> A
        ML --> A
    end

    subgraph "Clinical Access"
        C1[EHR System]
        C2[Clinical Portal]
    end

    C1 --> P
    C2 --> P
    P <-->|Hashed IDs Only| A

    style P fill:#4a9c4a,color:#fff
    style V fill:#4a9c4a,color:#fff
    style K fill:#9b59b6,color:#fff
    style A fill:#e07b53
    style DB fill:#e07b53
```

### Data Flow - Write Path

```mermaid
sequenceDiagram
    participant C as Clinical App
    participant P as PII Vault Proxy
    participant V as PII Vault
    participant A as Aidbox

    C->>P: POST /fhir/Patient (with PHI)

    rect rgba(74, 156, 74, 0.3)
        Note over P,V: PII Extraction & Storage
        P->>P: Extract PII fields
        P->>P: Generate crypto hash ID
        P->>V: Store PII with hash key
        V-->>P: Confirm stored
    end

    rect rgba(224, 123, 83, 0.3)
        Note over P,A: De-identified to Aidbox
        P->>P: Replace PHI with hash/tokens
        P->>A: POST /fhir/Patient (de-identified)
        A-->>P: 201 Created
    end

    P-->>C: 201 Created (original ID mapped)
```

### Data Flow - Read Path

```mermaid
sequenceDiagram
    participant C as Clinical App
    participant P as PII Vault Proxy
    participant V as PII Vault
    participant A as Aidbox

    C->>P: GET /fhir/Patient/123

    P->>A: GET /fhir/Patient/{hash-id}
    A-->>P: Patient (de-identified)

    rect rgba(74, 156, 74, 0.3)
        Note over P,V: PII Re-hydration
        P->>V: Lookup PII by hash
        V-->>P: Return stored PII
        P->>P: Merge PII into resource
    end

    P-->>C: Patient (full PHI)
```

### Direct Research Access (Bypasses Proxy)

```mermaid
sequenceDiagram
    participant R as Research App
    participant A as Aidbox

    R->>A: GET /fhir/Patient/abc123
    A-->>R: Patient (already de-identified)

    Note over R: No PII ever exposed<br/>Data is research-ready
```

---

## Crypto Design

### Hash-Based ID Generation

```mermaid
flowchart TD
    A[Original Patient ID: 123] --> B[HMAC-SHA256]
    B --> C[Hash: a7f3b2c1e9d8...]
    C --> D[Truncate to 32 chars]
    D --> E[De-identified ID: a7f3b2c1]

    F[Secret Key] --> B

    style F fill:#9b59b6,color:#fff
```

### Field-Level Encryption

```mermaid
flowchart LR
    subgraph "Original Resource"
        A1[name: John Smith]
        A2[birthDate: 1990-05-15]
        A3[SSN: 123-45-6789]
    end

    subgraph "Crypto Operations"
        E1[AES-256-GCM Encrypt]
        H1[HMAC Token]
        E2[AES-256-GCM Encrypt]
    end

    subgraph "PII Vault Storage"
        V1[encrypted_name: x7Hy9...]
        V2[date_token: dt_8f3a]
        V3[encrypted_ssn: mK4p...]
    end

    subgraph "Aidbox Storage"
        B1[name: REDACTED]
        B2[birthDate: 1990-01-01]
        B3[identifier: removed]
    end

    A1 --> E1 --> V1
    A2 --> H1 --> V2
    A3 --> E2 --> V3

    A1 -.-> B1
    A2 -.->|Year only| B2
    A3 -.-> B3
```

### Key Hierarchy

```mermaid
graph TB
    subgraph "Key Management System"
        MK[Master Key - HSM]
        DEK1[Data Encryption Key - Names]
        DEK2[Data Encryption Key - Dates]
        DEK3[Data Encryption Key - IDs]
        HK[HMAC Key - Hashing]
    end

    MK -->|Encrypts| DEK1
    MK -->|Encrypts| DEK2
    MK -->|Encrypts| DEK3
    MK -->|Derives| HK

    DEK1 -->|Encrypts| N[Patient Names]
    DEK2 -->|Encrypts| D[Dates]
    DEK3 -->|Encrypts| I[Identifiers]
    HK -->|Hashes| R[Resource IDs]

    style MK fill:#9b59b6,color:#fff
```

---

## PII Vault Schema

### Database Design

```mermaid
erDiagram
    PII_RECORD {
        uuid id PK
        string resource_hash FK
        string resource_type
        string field_path
        bytea encrypted_value
        bytea iv
        timestamp created_at
        timestamp accessed_at
    }

    RESOURCE_MAPPING {
        string resource_hash PK
        string original_id
        string resource_type
        timestamp created_at
    }

    KEY_VERSION {
        int version PK
        bytea encrypted_dek
        timestamp created_at
        timestamp rotated_at
        boolean active
    }

    ACCESS_LOG {
        uuid id PK
        string resource_hash FK
        string operation
        string client_id
        string ip_address
        timestamp timestamp
    }

    RESOURCE_MAPPING ||--o{ PII_RECORD : contains
    KEY_VERSION ||--o{ PII_RECORD : encrypts
    PII_RECORD ||--o{ ACCESS_LOG : generates
```

### PII Storage Example

```mermaid
graph TB
    subgraph "Original Patient"
        O[Patient/123<br/>John Smith<br/>1990-05-15<br/>SSN: 123-45-6789]
    end

    subgraph "PII Vault"
        V1["resource_hash: a7f3b2c1<br/>field: name<br/>encrypted: x7Hy9Kp..."]
        V2["resource_hash: a7f3b2c1<br/>field: birthDate<br/>encrypted: mN3kL..."]
        V3["resource_hash: a7f3b2c1<br/>field: identifier.ssn<br/>encrypted: qR5tY..."]
        VM["resource_hash: a7f3b2c1<br/>original_id: 123"]
    end

    subgraph "Aidbox (Zero Trust)"
        A["Patient/a7f3b2c1<br/>name: [REDACTED]<br/>birthDate: 1990<br/>identifier: (removed)"]
    end

    O --> V1
    O --> V2
    O --> V3
    O --> VM
    O -.->|De-identified| A

    style A fill:#e07b53
    style V1 fill:#4a9c4a,color:#fff
    style V2 fill:#4a9c4a,color:#fff
    style V3 fill:#4a9c4a,color:#fff
```

---

## Proxy Server Design

### Component Architecture

```mermaid
graph TB
    subgraph "PII Vault Proxy"
        subgraph "Ingress"
            LB[Load Balancer]
            TLS[TLS Termination]
        end

        subgraph "Processing"
            R[Request Router]
            WH[Write Handler]
            RH[Read Handler]
            PE[PII Extractor]
            PM[PII Merger]
            CE[Crypto Engine]
        end

        subgraph "Storage Layer"
            CA[Cache - Redis]
            DB[(PII Vault - PostgreSQL)]
            HSM[HSM / KMS]
        end
    end

    LB --> TLS --> R
    R -->|Write| WH
    R -->|Read| RH
    WH --> PE --> CE --> DB
    RH --> PM
    PM --> CE --> CA
    CA --> DB
    CE <--> HSM

    style CE fill:#9b59b6,color:#fff
    style HSM fill:#9b59b6,color:#fff
```

### Request Routing Logic

```mermaid
flowchart TD
    A[Incoming Request] --> B{Client Type}

    B -->|Clinical/Trusted| C{Method?}
    B -->|Research/Untrusted| D[Reject or Redirect to Aidbox]

    C -->|GET| E[Read Handler]
    C -->|POST/PUT| F[Write Handler]
    C -->|DELETE| G[Delete Handler]

    E --> E1[Fetch from Aidbox]
    E1 --> E2[Lookup PII Vault]
    E2 --> E3[Decrypt & Merge]
    E3 --> E4[Return Full Resource]

    F --> F1[Extract PII]
    F1 --> F2[Encrypt & Store PII]
    F2 --> F3[De-identify Resource]
    F3 --> F4[Forward to Aidbox]

    G --> G1[Delete from Aidbox]
    G1 --> G2[Mark PII as deleted]
    G2 --> G3[Retain for audit period]
```

---

## Security Model

### Access Patterns

```mermaid
graph TB
    subgraph "Clinical Access Path"
        C[Clinical User] -->|Authenticated| P[Proxy]
        P -->|Full PHI| C
    end

    subgraph "Research Access Path"
        R[Researcher] -->|Direct| A[Aidbox]
        A -->|De-identified Only| R
    end

    subgraph "Admin Access"
        AD[Admin] -->|MFA + Approval| V[(PII Vault)]
    end

    style P fill:#4a9c4a,color:#fff
    style A fill:#e07b53
    style V fill:#9b59b6,color:#fff
```

### Authentication & Authorization

```mermaid
sequenceDiagram
    participant C as Clinical App
    participant P as Proxy
    participant IDP as Identity Provider
    participant V as PII Vault

    C->>P: Request + Token
    P->>IDP: Validate Token
    IDP-->>P: Token Valid + Scopes

    alt Has 'pii:read' scope
        P->>V: Fetch PII
        V-->>P: Encrypted PII
        P-->>C: Full Resource
    else No PII scope
        P-->>C: De-identified Only
    end
```

### Encryption at Rest & Transit

```mermaid
flowchart LR
    subgraph "Transit"
        T1[Client ↔ Proxy: TLS 1.3]
        T2[Proxy ↔ Aidbox: mTLS]
        T3[Proxy ↔ Vault: mTLS]
    end

    subgraph "At Rest"
        R1[PII Vault: AES-256-GCM]
        R2[Aidbox: Standard encryption]
        R3[Keys: HSM protected]
    end
```

---

## Deployment Architecture

### Production Setup

```mermaid
graph TB
    subgraph "DMZ"
        LB[Load Balancer]
    end

    subgraph "Trusted Zone - Private Subnet"
        subgraph "Proxy Cluster"
            P1[Proxy 1]
            P2[Proxy 2]
            P3[Proxy 3]
        end

        subgraph "PII Storage"
            PG[(PostgreSQL HA)]
            RD[(Redis Cluster)]
        end

        HSM[CloudHSM]
    end

    subgraph "Zero-Trust Zone - Isolated Subnet"
        A[Aidbox]
        ADB[(Aidbox DB)]
    end

    subgraph "Research Zone"
        R1[Research Portal]
        R2[ML Platform]
    end

    LB --> P1
    LB --> P2
    LB --> P3

    P1 --> PG
    P2 --> PG
    P3 --> PG
    P1 --> RD
    P1 --> HSM

    P1 -->|De-id only| A
    A --> ADB

    R1 -->|Direct| A
    R2 -->|Direct| A

    style P1 fill:#4a9c4a,color:#fff
    style P2 fill:#4a9c4a,color:#fff
    style P3 fill:#4a9c4a,color:#fff
    style A fill:#e07b53
    style ADB fill:#e07b53
```

### Network Segmentation

```mermaid
flowchart TB
    subgraph "Internet"
        I[Users]
    end

    subgraph "VPC"
        subgraph "Public Subnet"
            ALB[Application LB]
        end

        subgraph "Private Subnet A - Trusted"
            P[Proxy Cluster]
            V[(PII Vault)]
        end

        subgraph "Private Subnet B - Zero Trust"
            A[Aidbox]
            note[No inbound from Internet<br/>No PII ever stored here]
        end
    end

    I --> ALB
    ALB --> P
    P <--> V
    P -->|De-identified traffic only| A

    style P fill:#4a9c4a,color:#fff
    style V fill:#4a9c4a,color:#fff
    style A fill:#e07b53
    style note fill:#e6c84a,stroke:#333
```

---

## Configuration

### Proxy Configuration

```yaml
proxy:
  listen: 0.0.0.0:443
  tls:
    cert: /certs/server.crt
    key: /certs/server.key

  upstream:
    aidbox:
      url: https://aidbox.internal:8080
      mtls:
        cert: /certs/client.crt
        key: /certs/client.key

pii_vault:
  database:
    url: postgresql://vault:5432/pii
    pool_size: 20
  cache:
    url: redis://cache:6379
    ttl: 300

crypto:
  kms:
    provider: aws-kms  # or hashicorp-vault, gcp-kms
    key_id: alias/pii-master-key
  algorithm: AES-256-GCM
  hash_algorithm: HMAC-SHA256

extraction:
  resources:
    Patient:
      pii_fields:
        - name
        - birthDate
        - address
        - telecom
        - identifier
        - photo
      retain_in_aidbox:
        - gender
        - birthDate.year
        - address.state
        - active

    Practitioner:
      pii_fields:
        - name
        - telecom
        - address
        - identifier
        - photo

audit:
  enabled: true
  retention_days: 2555  # 7 years for HIPAA
```

### Field Extraction Rules

```mermaid
classDiagram
    class ExtractionRule {
        +resourceType: string
        +piiFields: FieldRule[]
        +retainFields: string[]
    }

    class FieldRule {
        +path: string
        +extractionMode: Mode
        +aidboxReplacement: string
    }

    class Mode {
        <<enumeration>>
        EXTRACT_FULL
        EXTRACT_PARTIAL
        HASH_ONLY
        REMOVE
    }

    ExtractionRule --> FieldRule
    FieldRule --> Mode
```

---

## Comparison: All Proposals

```mermaid
graph TB
    subgraph "Proposal A: Batch"
        A1[Aidbox PHI] -->|Batch Job| A2[De-id Aidbox]
    end

    subgraph "Proposal B: Proxy Rewrite"
        B1[Aidbox PHI] -->|Real-time| B2[Proxy] -->|Swapped| B3[Client]
    end

    subgraph "Proposal C: PII Vault"
        C1[Client PHI] --> C2[Proxy + Vault]
        C2 -->|De-identified| C3[Aidbox Clean]
        C2 -->|PHI| C4[Vault]
    end

    style A1 fill:#d95f5f
    style A2 fill:#6fbf6f
    style B1 fill:#d95f5f
    style B3 fill:#6fbf6f
    style C3 fill:#6fbf6f
    style C4 fill:#5b8ed4
```

| Aspect | Proposal A | Proposal B | Proposal C |
|--------|-----------|-----------|-----------|
| **Aidbox data** | PHI stored | PHI stored | Never PHI |
| **De-id timing** | Batch export | Read-time | Write-time |
| **Research access** | Separate DB | Via proxy | Direct to Aidbox |
| **Re-identification** | Optional | Dictionary | PII Vault |
| **Complexity** | Low | Medium | High |
| **Security model** | Trust Aidbox | Trust Aidbox + Proxy | Trust only Proxy |
| **Best for** | Periodic exports | Live de-id reads | Zero-trust architecture |

---

## Use Case Fit

```mermaid
flowchart TD
    A[Requirements] --> B{Where can PHI live?}

    B -->|Anywhere secured| C[Proposal A or B]
    B -->|Only in trusted enclave| D[Proposal C]

    C --> E{Real-time needed?}
    E -->|No| F[Proposal A: Batch]
    E -->|Yes| G[Proposal B: Proxy Rewrite]

    D --> H{Research is primary?}
    H -->|Yes| I[Proposal C: Zero-Trust Aidbox]
    H -->|No| J[Consider A or B]

    style I fill:#4a9c4a,color:#fff
```

### Proposal C Best For:

- **Multi-tenant research platforms** - Aidbox can be shared safely
- **Cloud-averse PHI storage** - Keep PII on-premises, Aidbox in cloud
- **Regulatory sandboxes** - Aidbox in less-secured research environment
- **Third-party Aidbox hosting** - Don't trust the host with PHI

---

## Implementation Phases

```mermaid
gantt
    title Proposal C Implementation
    dateFormat YYYY-MM-DD

    section Phase 1: Foundation
    Proxy skeleton            :p1, 2025-01-01, 14d
    PII Vault schema          :p2, 2025-01-01, 10d
    Crypto engine (KMS)       :p3, after p2, 14d

    section Phase 2: Core Flow
    Write path extraction     :p4, after p1, 14d
    Read path re-hydration    :p5, after p4, 14d
    Patient resource          :p6, after p3, 7d

    section Phase 3: Complete Resources
    All HIGH tier resources   :p7, after p6, 21d
    Reference handling        :p8, after p5, 14d

    section Phase 4: Production
    HSM integration           :p9, after p7, 14d
    Audit logging             :p10, after p8, 10d
    HA deployment             :p11, after p9, 14d
    Penetration testing       :p12, after p11, 14d
```

---

## API Behavior

### Clinical App (via Proxy) - Sees Full PHI

```http
GET https://proxy.example.com/fhir/Patient/123
Authorization: Bearer <clinical-token>
```

```json
{
  "resourceType": "Patient",
  "id": "123",
  "name": [{"family": "Smith", "given": ["John"]}],
  "birthDate": "1990-05-15",
  "address": [{"line": ["123 Main St"], "city": "Boston"}],
  "telecom": [{"system": "phone", "value": "555-123-4567"}]
}
```

### Research App (Direct to Aidbox) - Sees De-identified

```http
GET https://aidbox.example.com/fhir/Patient/a7f3b2c1
Authorization: Bearer <research-token>
```

```json
{
  "resourceType": "Patient",
  "id": "a7f3b2c1",
  "name": [{"family": "[REDACTED]", "given": ["[REDACTED]"]}],
  "birthDate": "1990",
  "gender": "male",
  "address": [{"state": "MA"}]
}
```

---

## Summary

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Proxy** | Go / Rust | High-security gateway |
| **PII Vault** | PostgreSQL + Encryption | Secure PII storage |
| **Crypto** | AWS KMS / HashiCorp Vault | Key management |
| **Cache** | Redis | Performance optimization |
| **Aidbox** | Standard deployment | Zero-trust FHIR store |

### Key Benefits

```mermaid
mindmap
  root((Proposal C<br/>Benefits))
    Security
      PHI never in Aidbox
      Encrypted at rest
      HSM key protection
    Research
      Always ready data
      No export needed
      Direct access
    Compliance
      Clear data boundaries
      Audit trail
      HIPAA aligned
    Flexibility
      Cloud Aidbox OK
      On-prem PII vault
      Hybrid deployment
```
