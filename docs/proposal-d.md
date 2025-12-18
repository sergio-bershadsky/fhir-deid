# Proposal D: Aidbox De-identification Extension

## Overview

**Aidbox Extension with Dedicated De-identified Port** - A native Aidbox extension that exposes a secondary FHIR endpoint guaranteeing all responses contain only de-identified data.

```mermaid
graph TB
    subgraph OV_Aidbox["Aidbox Server"]
        subgraph OV_Ports["Dual Port Architecture"]
            OV_P1["Port 8080<br/>Full PHI Access"]
            OV_P2["Port 8443<br/>De-identified Only"]
        end

        subgraph OV_Core["Aidbox Core"]
            OV_DB[(PostgreSQL)]
            OV_FHIR[FHIR Engine]
        end

        subgraph OV_Extension["De-id Extension"]
            OV_INT[Request Interceptor]
            OV_ENG[De-id Engine]
            OV_CACHE[ID Mapping Cache]
        end
    end

    OV_Admin[Admin Users] --> OV_P1
    OV_P1 --> OV_FHIR

    OV_Research[Research Apps] --> OV_P2
    OV_P2 --> OV_INT
    OV_INT --> OV_FHIR
    OV_FHIR --> OV_ENG
    OV_ENG --> OV_CACHE
    OV_ENG --> OV_Research

    OV_FHIR <--> OV_DB
```

## Key Concept

Unlike other proposals that require separate infrastructure, Proposal D embeds de-identification directly into Aidbox as a native extension:

| Aspect | Traditional Approach | Proposal D |
|--------|---------------------|------------|
| Infrastructure | Separate proxy/service | Single Aidbox instance |
| Latency | Additional network hop | In-process transformation |
| Consistency | External ID mapping store | Shared PostgreSQL |
| Deployment | Multiple containers | Single deployment |
| Maintenance | Multiple systems | Unified management |

## Architecture

### Dual-Port Design

```mermaid
graph TB
    subgraph DP_Server["Aidbox Server"]
        subgraph DP_PHI["Port 8080 (PHI)"]
            DP_API1[Standard FHIR API]
        end

        subgraph DP_DEID["Port 8443 (De-identified)"]
            DP_API2[De-id FHIR API]
            DP_INT[Intercept & Transform]
        end

        DP_FHIR[FHIR Engine]
        DP_DB[(PostgreSQL)]

        DP_API2 --> DP_INT
        DP_INT --> DP_FHIR
        DP_API1 --> DP_FHIR
        DP_FHIR --> DP_DB
    end

    DP_Clinical[Clinical Users] --> DP_API1
    DP_Research[Research Apps] --> DP_API2
```

### Extension Components

```mermaid
graph LR
    subgraph EC_Extension["De-id Extension Module"]
        EC_A[Port Listener] --> EC_B[Auth Filter]
        EC_B --> EC_C[Request Router]
        EC_C --> EC_D[Query Executor]
        EC_D --> EC_E[Response Transformer]
        EC_E --> EC_F[ID Remapper]
        EC_F --> EC_G[Response Writer]
    end

    subgraph EC_Storage["Shared Storage"]
        EC_H[(ID Mapping Table)]
        EC_I[(Audit Log)]
    end

    EC_F <--> EC_H
    EC_E --> EC_I
```

## Implementation

### Aidbox Extension Structure

```clojure
;; aidbox-extension/deid-extension.edn
{:ns deid
 :import #{aidbox.rest}

 ;; De-identified endpoint configuration
 deid-server
 {:zen/tags #{aidbox.rest/server}
  :port 8443
  :ssl true
  :middlewares [deid/auth-middleware
                deid/transform-middleware]}

 ;; Response transformation operation
 transform-response
 {:zen/tags #{aidbox.rest/op}
  :engine deid/transform-engine
  :rules deid/hipaa-safe-harbor}}
```

### ID Mapping Schema

```sql
-- Extension adds this table to Aidbox PostgreSQL
CREATE TABLE deid_id_mapping (
    id SERIAL PRIMARY KEY,
    resource_type VARCHAR(64) NOT NULL,
    original_id VARCHAR(256) NOT NULL,
    pseudonym_id VARCHAR(64) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),

    UNIQUE(resource_type, original_id)
);

CREATE INDEX idx_deid_lookup
ON deid_id_mapping(resource_type, original_id);

CREATE INDEX idx_deid_reverse
ON deid_id_mapping(resource_type, pseudonym_id);
```

### Request Flow

```mermaid
sequenceDiagram
    participant App as Research App
    participant Port as Port 8443
    participant Auth as Auth Filter
    participant FHIR as FHIR Engine
    participant DeID as De-id Transform
    participant DB as PostgreSQL

    App->>Port: GET /fhir/Patient/123
    Port->>Auth: Verify de-id credentials
    Auth->>Auth: Check allowed operations
    Auth->>FHIR: Forward request
    FHIR->>DB: Query Patient
    DB-->>FHIR: Patient resource
    FHIR->>DeID: Transform response

    DeID->>DB: Lookup/create pseudonym
    DeID->>DeID: Hash identifiers
    DeID->>DeID: Redact names
    DeID->>DeID: Generalize dates
    DeID->>DeID: Truncate ZIP codes
    DeID->>DeID: Remap references

    DeID-->>Port: De-identified Patient
    Port-->>App: Response (guaranteed de-id)
```

## De-identification Rules

### Transformation Pipeline

```yaml
# Extension configuration
deid_config:
  mode: safe_harbor

  transformations:
    # HIGH tier - demographic resources
    Patient:
      id: hash
      identifier: hash
      name: redact
      birthDate: year_only
      address: zip3_state
      telecom: remove
      photo: remove

    Practitioner:
      id: hash
      identifier: hash
      name: redact
      telecom: remove

    # MIDDLE tier - clinical resources
    Observation:
      id: hash
      subject: remap_reference
      performer: remap_reference
      note: remove

    # Reference remapping
    _references:
      - subject
      - patient
      - performer
      - author
      - recorder
```

### Guaranteed De-identification

The extension ensures **100% de-identification** through:

1. **Interceptor Pattern** - All responses pass through transformer
2. **No Bypass** - Port 8443 has no direct database access
3. **Audit Logging** - Every response logged for compliance
4. **Schema Validation** - Output validated against de-id rules

```mermaid
graph TD
    GD_A[Incoming Request] --> GD_B{Port Check}
    GD_B -->|8080| GD_C[Standard Flow]
    GD_B -->|8443| GD_D[De-id Flow]

    GD_D --> GD_E[Execute Query]
    GD_E --> GD_F[Transform Response]
    GD_F --> GD_G{Validation}
    GD_G -->|Pass| GD_H[Return Response]
    GD_G -->|Fail| GD_I[Block & Alert]

    GD_F --> GD_J[Audit Log]
```

## Access Control

### Separate Authentication

```yaml
# Port 8080 - Full access (clinical users)
auth_phi:
  type: oauth2
  client_id: clinical-app
  scopes:
    - patient/*.read
    - patient/*.write

# Port 8443 - De-identified access (research)
auth_deid:
  type: oauth2
  client_id: research-app
  scopes:
    - deid/patient.read
    - deid/observation.read
  # No write access on de-id port
```

### Role-Based Port Access

```mermaid
graph LR
    subgraph RB_Users["Users"]
        RB_A[Clinician]
        RB_B[Researcher]
        RB_C[Admin]
    end

    subgraph RB_Ports["Ports"]
        RB_D["8080 (PHI)"]
        RB_E["8443 (De-id)"]
    end

    RB_A --> RB_D
    RB_B --> RB_E
    RB_C --> RB_D
    RB_C --> RB_E
```

## Query Capabilities

### Supported Operations

| Operation | Port 8080 | Port 8443 | Notes |
|-----------|-----------|-----------|-------|
| Read | Full PHI | De-identified | IDs remapped |
| Search | Full PHI | De-identified | Results transformed |
| $export | Full PHI | De-identified | Bulk de-id |
| Create | Yes | **No** | Read-only port |
| Update | Yes | **No** | Read-only port |
| Delete | Yes | **No** | Read-only port |

### Search Parameter Handling

```
# Original query on port 8443
GET /fhir/Observation?subject=Patient/123

# Extension intercepts and:
# 1. Looks up original ID for pseudonym "123"
# 2. Executes query with real ID
# 3. Transforms response with pseudonyms
# 4. Returns de-identified bundle
```

### Bulk Export

```bash
# De-identified bulk export
GET https://aidbox:8443/fhir/$export
Accept: application/fhir+ndjson
Prefer: respond-async

# Returns job that produces de-identified NDJSON
```

## Deployment

### Docker Configuration

```yaml
# docker-compose.yaml
services:
  aidbox:
    image: healthsamurai/aidboxone:edge
    ports:
      - "8080:8080"   # PHI port
      - "8443:8443"   # De-identified port
    environment:
      # Standard Aidbox config
      BOX_DB_HOST: postgres
      BOX_FHIR_VERSION: 4.0.1

      # De-id extension config
      BOX_DEID_ENABLED: "true"
      BOX_DEID_PORT: 8443
      BOX_DEID_HASH_KEY: "${DEID_SECRET_KEY}"
      BOX_DEID_MODE: safe_harbor
    volumes:
      - ./deid-extension:/extensions/deid
```

### Kubernetes

```yaml
apiVersion: v1
kind: Service
metadata:
  name: aidbox-deid
spec:
  ports:
    - name: phi
      port: 8080
      targetPort: 8080
    - name: deid
      port: 8443
      targetPort: 8443
  selector:
    app: aidbox
---
# Network policy - restrict de-id port access
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deid-access
spec:
  podSelector:
    matchLabels:
      app: aidbox
  ingress:
    - ports:
        - port: 8443
      from:
        - namespaceSelector:
            matchLabels:
              purpose: research
```

## Advantages

### vs. Proposal A (Batch Pipeline)

| Aspect | Proposal A | Proposal D |
|--------|------------|------------|
| Latency | Minutes-hours | Real-time |
| Data freshness | Stale (batch) | Live |
| Infrastructure | 2 Aidbox + pipeline | 1 Aidbox |
| Complexity | High | Medium |

### vs. Proposal B (Proxy)

| Aspect | Proposal B | Proposal D |
|--------|------------|------------|
| Network hops | +1 | 0 |
| ID consistency | External store | Shared DB |
| Deployment | Separate service | Built-in |
| Maintenance | Two systems | One system |

### vs. Proposal C (PII Vault)

| Aspect | Proposal C | Proposal D |
|--------|------------|------------|
| Architecture | Complex (vault + proxy) | Simple (extension) |
| Data location | Split storage | Single DB |
| Query capability | Limited | Full FHIR |
| Setup effort | High | Low |

## Limitations

1. **Single Instance** - Both ports share resources
2. **No Reverse Lookup** - Cannot query by de-identified ID on PHI port
3. **Extension Dependency** - Requires Aidbox extension support
4. **Memory Overhead** - Transformation happens in-process

## Use Cases

### Ideal For

- **Research Institutions** - Need both clinical and research access
- **Multi-tenant SaaS** - Different access levels per tenant
- **Regulatory Compliance** - Audit trail in single system
- **Development/Testing** - Easy local setup

### Not Ideal For

- **Air-gapped Environments** - Where PHI must be physically separate
- **Multi-region** - Where de-id data must be in different region
- **Extreme Scale** - Where transformation load impacts clinical ops

## Security Considerations

```mermaid
graph TB
    subgraph SC_Security["Security Layers"]
        SC_A[TLS Encryption] --> SC_B[Authentication]
        SC_B --> SC_C[Authorization]
        SC_C --> SC_D[De-id Transform]
        SC_D --> SC_E[Audit Logging]
    end

    subgraph SC_Guarantees["Guarantees"]
        SC_F[No PHI on 8443]
        SC_G[Complete Audit Trail]
        SC_H[Consistent Pseudonyms]
    end

    SC_E --> SC_F
    SC_E --> SC_G
    SC_D --> SC_H
```

### Compliance

- **HIPAA Safe Harbor** - Configurable rules match requirements
- **Audit Trail** - All de-id port access logged
- **Access Control** - Separate credentials per port
- **Encryption** - TLS required on de-id port

## Summary

Proposal D offers a **lightweight, integrated solution** for organizations that need both PHI and de-identified access from a single Aidbox deployment. The dual-port architecture provides clear separation with guaranteed de-identification while minimizing infrastructure complexity.

**Best for**: Organizations wanting real-time de-identified access without deploying additional infrastructure.
