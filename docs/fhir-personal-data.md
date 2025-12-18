# FHIR Personal Data Locations

This page identifies where personal data (PHI/PII) can be held in FHIR R4 resources, ranked by likelihood of containing such data.

## High - Almost Always Contains PII <Badge type="danger" text="90-100%" />

Resources that almost always contain direct personal identifiers.

### Patient

| Field | Data Type |
|-------|-----------|
| `identifier` | SSN, MRN, insurance numbers |
| `name` | Full name(s) |
| `telecom` | Phone, email, fax |
| `birthDate` | Date of birth |
| `address` | Street, city, state, postal code |
| `photo` | Photograph |
| `contact` | Emergency contacts with name, phone, address |
| `gender` | Administrative gender |
| `maritalStatus` | Marital/civil status |

### Practitioner

| Field | Data Type |
|-------|-----------|
| `identifier` | License numbers, DEA numbers |
| `name` | Full name(s) |
| `telecom` | Phone, email |
| `birthDate` | Date of birth |
| `address` | Professional/home address |
| `photo` | Photograph |
| `qualification` | Certifications, credentials |

### RelatedPerson

| Field | Data Type |
|-------|-----------|
| `identifier` | Personal identifiers |
| `name` | Full name(s) |
| `telecom` | Phone, email |
| `birthDate` | Date of birth |
| `address` | Home address |
| `photo` | Photograph |
| `relationship` | Relationship to patient |

### Organization

| Field | Data Type |
|-------|-----------|
| `name` | Organization name |
| `alias` | Alternative names |
| `telecom` | Phone, email, fax |
| `address` | Physical/mailing address |
| `contact` | Named contacts with roles |

### Location

| Field | Data Type |
|-------|-----------|
| `name` | Facility name |
| `address` | Street address |
| `telecom` | Phone, fax, email |
| `contact` | Contact person details |

---

## Middle - Often Contains Personal/Medical Data <Badge type="warning" text="50-80%" />

Resources that frequently contain personal data but may not always.

### Encounter

| Field | Data Type |
|-------|-----------|
| `subject` | Reference to Patient |
| `participant` | Healthcare providers involved |
| `diagnosis` | Diagnoses relevant to encounter |
| `hospitalization` | Admission details, special needs |
| `reasonCode` | Why encounter occurred |

### Observation

| Field | Data Type |
|-------|-----------|
| `subject` | Reference to Patient |
| `performer` | Who performed observation |
| `value` | Measurement/result (may be sensitive: HIV, pregnancy) |
| `interpretation` | Clinical interpretation |

### Condition

| Field | Data Type |
|-------|-----------|
| `subject` | Reference to Patient |
| `code` | Diagnosis (ICD-10, SNOMED) |
| `onsetDate` | When condition started |
| `stage` | Disease progression |

### DiagnosticReport

| Field | Data Type |
|-------|-----------|
| `subject` | Reference to Patient |
| `performer` | Who performed test |
| `presentedForm` | Formatted report with narrative |
| `result` | References to Observations |

### MedicationRequest

| Field | Data Type |
|-------|-----------|
| `subject` | Reference to Patient |
| `medication` | Drug being prescribed |
| `dosageInstruction` | How to take medication |
| `reasonCode` | Why prescribed (indicates condition) |

### Procedure

| Field | Data Type |
|-------|-----------|
| `subject` | Reference to Patient |
| `code` | What procedure performed |
| `performer` | Who performed it |
| `reasonCode` | Why needed |
| `complication` | Adverse outcomes |

### AllergyIntolerance

| Field | Data Type |
|-------|-----------|
| `patient` | Reference to Patient |
| `substance` | Allergen |
| `reaction` | Symptoms experienced |
| `severity` | Mild, moderate, severe |

### CarePlan

| Field | Data Type |
|-------|-----------|
| `subject` | Reference to Patient |
| `activity` | Planned interventions |
| `goal` | Patient objectives |
| `addresses` | Conditions being addressed |

### Coverage

| Field | Data Type |
|-------|-----------|
| `subscriber` | Policyholder information |
| `subscriberId` | Insurance member ID |
| `beneficiary` | Person covered |
| `payor` | Insurance company |

### Appointment

| Field | Data Type |
|-------|-----------|
| `participant` | Patient, Practitioner references |
| `reasonReference` | Reason (may reference Condition) |
| `description` | Appointment description |
| `patientInstruction` | Personal guidance |

---

## Low - Rarely Contains Direct PII <Badge type="tip" text="10-30%" />

Resources that rarely contain personal data directly but could have it in specific fields.

### Device

| Field | Notes |
|-------|-------|
| `patient` | Only if device affixed to person (implants) |
| `serialNumber` | Device tracking |

### Goal

| Field | Notes |
|-------|-------|
| `subject` | Reference to Patient |
| `description` | Usually non-identifying |

### Task

| Field | Notes |
|-------|-------|
| `for` | Optional Patient reference |
| `description` | Workflow data |

### Consent

| Field | Notes |
|-------|-------|
| `patient` | Reference to Patient |
| `sourceAttachment` | May contain consent document |

### DocumentReference

| Field | Notes |
|-------|-------|
| `subject` | Reference to Patient |
| `description` | Document metadata only |

### Specimen

| Field | Notes |
|-------|-------|
| `subject` | Reference to Patient |
| `type` | Sample type |

### Bundle

| Field | Notes |
|-------|-------|
| (container) | PHI depends on contained resources |

### Immunization

| Field | Notes |
|-------|-------|
| `patient` | Reference to Patient |
| `vaccineCode` | Vaccine given |

### ServiceRequest

| Field | Notes |
|-------|-------|
| `subject` | Reference to Patient |
| `code` | Service requested |

### PractitionerRole

| Field | Notes |
|-------|-------|
| `practitioner` | Reference only |
| `telecom` | Work contact (not personal) |

---

## Privacy Considerations

::: warning Sensitive Data
- **Medications** can reveal mental health, HIV status, addiction treatment
- **Observations** may contain sensitive test results (pregnancy, STI, genetic)
- **Conditions** expose diagnoses that patients may want private
:::

::: tip De-identification
When de-identifying FHIR data:
1. **HIGH tier** resources require full field-level redaction
2. **MIDDLE tier** resources need patient reference anonymization + sensitive value handling
3. **LOW tier** resources primarily need reference updates to anonymized IDs
:::

## References

- [FHIR R4 Patient](https://hl7.org/fhir/R4/patient.html)
- [FHIR R4 Practitioner](https://hl7.org/fhir/R4/practitioner.html)
- [FHIR R4 Observation](https://hl7.org/fhir/R4/observation.html)
- [FHIR R4 Condition](https://hl7.org/fhir/R4/condition.html)
- [FHIR R4 Resource List](https://hl7.org/fhir/R4/resourcelist.html)
