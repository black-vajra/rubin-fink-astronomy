# Rubin identity contract

`rubin_identity.py` is the canonical implementation of Rubin/Fink identifier
validation and positive Solar System association classification.

The byte-identical copies beside the standalone distant-watch, public-watch,
cumulative, and extragalactic scanner applications are deployment mirrors.
Do not edit those copies independently; regenerate them from
`src/shared/rubin_identity.py`.

Contract:
- `sid` identifies one detection (`diaSourceId`).
- `oid` identifies one Fink object (`diaObjectId`).
- `known_sso` is true only with a valid positive `ssObjectId` or a nonblank
  string designation supplied by `ssSource`.
- Missing/invalid SSO evidence is not proof of an extragalactic identity.
- Missing/invalid `oid` values are never grouped together.
- Rubin Avro long identifiers are validated as positive signed-64-bit values.
  Booleans and floating-point values are rejected to prevent accidental ID
  coercion or precision loss.

Run the shared tests with:
`python3 src/shared/test_rubin_identity.py`
