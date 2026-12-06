# Cross-project scientific evidence interfaces

Established: 2026-12-06.
Specification version: 0.1.
Status: Proposed; implementation pending.

## 1. Purpose

Define independently validated evidence exchange
between Rubin Observatory Data Analysis,
Radio Astronomy and Critical Infrastructure
Security Intelligence (CISI).

Preserve independent operational environments.

This specification does not authorize implementation,
database migration, automatic acquisition changes
or cross-project infrastructure modifications.

## 2. Participating projects

Rubin Observatory Data Analysis:
https://github.com/black-vajra/rubin-fink-astronomy

Radio Astronomy / Optical SETI Research:
https://github.com/black-vajra/radio-astronomy

Critical Infrastructure Security Intelligence:
https://github.com/black-vajra/critical-infrastructure-security-intelligence

Rubin consumes relevant external evidence while
retaining responsibility for its own scientific
interpretations and candidate investigations.

## 3. Initial exchange mechanism

Use versioned, independently transferable
evidence packages.

The proposed initial interchange format is JSON,
accompanied by a manifest and SHA-256 fingerprints.

Evidence exchange must not require shared live
databases or continuous connectivity.

The transport mechanism remains unspecified.
Manual transfer is acceptable for initial validation.

Future automated transport requires a separate
engineering and security assessment.

## 4. Common evidence envelope

Each evidence record should provide:

- schema_version
- evidence_id
- evidence_type
- producer_project
- source_namespace
- source_record_id
- source_url
- created_utc
- retrieved_utc
- observation_time, where applicable
- native_time_scale, where applicable
- target_identifiers, where applicable
- payload
- measurement_uncertainty, where applicable
- evidence_status
- confidence_assessment
- limitations
- provenance
- revision
- supersedes, where applicable

Required and optional fields must be established
by the eventual machine-readable schema.

Identifiers must preserve their original precision.
Large astronomical identifiers must use strings.

Observation epochs, retrieval timestamps,
processing timestamps and publication timestamps
must remain distinguishable.

Do not silently treat TAI, TT, TDB or native
astronomical time scales as UTC.

## 5. Evidence package manifest

The package manifest should identify:

- Package identifier.
- Producer project.
- Creation timestamp in UTC.
- Schema version.
- Included evidence files.
- File lengths in bytes.
- SHA-256 fingerprints.
- Record counts.
- Upstream source references.
- Relevant access or redistribution restrictions.

Fingerprint verification establishes consistency
with the supplied manifest.

SHA-256 alone does not authenticate the producer
or establish the scientific validity of evidence.

Future producer-authentication mechanisms require
separate validation.

## 6. Radio Astronomy evidence

Supported scientific evidence categories:

- Catalogue crossmatch.
- Astrometric measurement.
- Photometric measurement.
- Radio measurement.
- Optical measurement.
- Historical observation.
- Observatory coverage.
- Sensitivity assessment.
- Qualified non-detection.
- Candidate association assessment.

Where applicable, preserve:

- Observatory and instrument.
- Catalogue name and release.
- Native source identifiers.
- Coordinate reference frame.
- Observation epoch.
- Right ascension and declination.
- Positional uncertainties.
- Angular separation.
- Search radius.
- Frequency or optical passband.
- Measurement units.
- Flux and measurement uncertainty.
- Angular resolution.
- Survey coverage and sensitivity.
- Quality and blending flags.
- Association method.
- Known scientific limitations.

A positional coincidence is not automatically
a validated astronomical association.

Preserve alternative associations and conflicting
catalogue evidence.

## 7. CISI / ASTROSEC evidence

Supported defensive evidence categories:

- Observatory cybersecurity incident.
- Scientific archive or API disruption.
- Research software vulnerability.
- Instrumentation security concern.
- Scientific data integrity concern.
- Provenance or authenticity assessment.
- Infrastructure dependency assessment.
- Defensive mitigation advisory.
- Incident resolution or correction.

Where applicable, preserve:

- Advisory or incident identifier.
- Affected organization.
- Affected service or software.
- Affected versions.
- Incident time window.
- Publication and retrieval timestamps.
- Primary evidence sources.
- Verification status.
- Potential scientific relevance.
- Known impact and uncertainty.
- Defensive recommendations.

Do not include credentials, exploit payloads,
private infrastructure details or unnecessary
personal information in exchanged evidence.

A reported security incident does not establish
corruption of particular scientific observations.

Any claimed scientific impact requires independent
supporting evidence and explicit scope.

## 8. Scientific evidence classification

Evidence availability and scientific interpretation
are separate dimensions.

Availability states should distinguish:

- Available evidence.
- Unavailable coverage.
- Unavailable metadata.
- Acquisition failure.
- Qualified non-detection.
- Conflicting evidence.

Scientific interpretation should distinguish:

- Confirmed observation.
- Validated association.
- Candidate.
- Scientific interpretation.
- Hypothesis.
- Speculation.

Missing fields and failed queries must not be
interpreted as negative astronomical results.

Non-detection requires documented observing
conditions, relevant coverage and sensitivity.

Confidence assessments must identify their basis.
Do not invent numerical probabilities.

## 9. Rubin consumption architecture

Preserve canonical Rubin observations.

The existing PSA-001 enrichment database supports
historical ssSource and xm recovery.

Its current schema must not be repurposed for
unrelated external astronomical or security records.

A future supplemental evidence store may adopt
the established PSA-001 architectural principles:

- Independent storage.
- Version-aware association.
- Cryptographic fingerprints.
- Conflict isolation.
- Idempotent imports.
- Read-time validation.
- Preservation of original evidence.

External evidence must not silently overwrite
canonical Rubin measurements or classifications.

Unavailable external evidence must not prevent
Rubin/Fink acquisition.

## 10. Validation requirements

Before any operational implementation, establish
tests covering:

- Valid evidence packages.
- Unsupported schema versions.
- Missing required metadata.
- Incorrect file fingerprints.
- Duplicate evidence imports.
- Identifier precision.
- Conflicting evidence.
- Revised and superseded records.
- Observation time-scale handling.
- Failed and unavailable acquisitions.
- Coverage-qualified non-detections.
- Unauthenticated producer assertions.
- Interrupted or incomplete imports.
- Preservation of canonical Rubin data.

Invalid evidence should be quarantined with
recorded rejection reasons.

No automatic scientific reclassification is
authorized by evidence import alone.

## 11. Transitional Euclid subsystem

The existing Rubin-Euclid acquisition subsystem
remains operational on pots.

Future transfer of general-purpose external
observatory acquisition to Radio Astronomy
requires a separately reviewed migration plan.

Preserve accumulated Euclid observations,
catalogue evidence, coverage maps, query history,
raw responses and provenance.

No transfer or service interruption is authorized
by this specification.

## 12. Implementation status

This document defines proposed requirements only.

Not yet implemented:

- Machine-readable interchange schemas.
- Evidence package exporters.
- General external evidence importer.
- Dedicated external evidence database.
- Automated transport.
- Producer authentication.
- Production scanner integration.

Implementation requires separately reviewed
engineering objectives and validation.

## References

- [Rubin architecture](ARCHITECTURE.md)
- [Scientific objectives](OBJECTIVES.md)
- [Acquisition policy](research/psa001/ACQUISITION_POLICY.md)
- [Historical enrichment](../src/enrichment/README.md)
