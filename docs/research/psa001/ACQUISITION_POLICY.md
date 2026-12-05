# Rubin Scientific Acquisition Policy

Established: 2026-12-05
Investigation: PSA-001

## Continuous acquisition

Preserve complete delivered Avro alert packets.

Retain observational histories, image cutouts,
classification metadata, orbital information,
catalog associations and schema provenance
when supplied by Fink.

## Routine historical acquisition

Required root Avro structures:

- diaSource
- ssSource
- xm

Additional structures may be requested according
to specific scientific requirements.

Missing required writer-schema structures must
prevent successful catch-up validation.

Null supplemental values remain acceptable.
Metadata availability is distinct from positive
astronomical identification.

## Evidence preservation

Rejected acquisition files must remain preserved
for forensic inspection and possible recovery.

Intentionally reduced scientific acquisitions
must be explicitly documented.

## Historical enrichment

Use independently validated supplemental storage
rather than overwriting canonical observations.

Preserve exact observation-version associations
and raw acquisition provenance.

## Regression validation

2026-12-05: 16/16 catch-up tests passed.

All eleven existing regression tests retained.
Five schema-integrity regression tests added.

## Remaining limitations

Continuous collector schemas were sampled, not
guaranteed for all future broker versions.

Historical archive availability is not guaranteed.

Bulk historical metadata recovery remains deferred.

Production scientific scanners do not yet consume
the independent enrichment database.
