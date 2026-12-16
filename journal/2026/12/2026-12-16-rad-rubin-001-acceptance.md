# 2026-12-16 — RAD-RUBIN-001 live coordination acceptance

Status: PASS — manual engineering pilot; scientific interpretation remains limited.
Completion: 2026-12-16T17:25:47.692272Z.
Parent referral generation: 20261216T141614703029Z.
Reused optical snapshot: 2026-12-16T17:16:09.901697Z.
Evidence source: operator-supplied live terminal report. This entry records that report; the raw science evidence remains on the research hosts.

## Acceptance

| Stage | Result |
|---|---|
| Pavilion inventory | PASS |
| Rubin provenance and astrometry | PASS |
| Target selection and archive metadata | PASS |
| Continuum image with positive control | PASS |
| Evidence package | PASS |
| Adapter replay | PASS |

Pavilion: 5,045 observation rows; eight candidate references; ten filterbank and eight optical headers decoded. Rubin: 56 eligible represented measurements across three referrals. These are measurements eligible under the implemented pilot filters, not an independent image-level classification. The initial execution was PARTIAL due to missing local Astropy, remote h5py and an invalid FITS response for the positive control. Recovery used an existing Rubin virtual environment and a Pavilion restoration-test Python environment with h5py 3.16.0. Successful response cache and optical snapshot were reused; the invalid control response was retried. The restoration-test environment is temporary and must not become a production dependency. No database migration or service interruption was initiated. The initial report was preserved.

## Scientific evidence

| DIA object ID (string) | RA deg | Dec deg | Used/total | Visits | Maximum position offset (arcsec) |
|---|---:|---:|---:|---:|---:|
| 170666303755911200 | 34.43816670 | -5.49798059 | 8/8 | 8 | 0.395 |
| 313853517411385444 | 150.81219487 | +2.90048439 | 42/42 | 42 | 0.349 |
| 171193975370678326 | 10.01738722 | -43.80785667 | 6/6 | 6 | 0.101 |

Median Rubin coordinates treated as ICRS; offsets are observed positional scatter, not formal astrometric errors. Native errors remain in the optical evidence. No missing axis errors in these rows. The new referral 313853517411385444 had same-filter historical ranges (nJy): u 18001.60 (3 nights), g 49657.65 (2), r 723.14 (2), i 75513.55 (3), z 5854.49 (2). The values are not simultaneous spectra or formal variability significance.

Selected 170666303755911200 based on the earlier ALMA metadata lead. Local Breakthrough Listen header screening yielded no pointing lead for any of the three targets; public Listen archive outside local holdings was not screened. Local beam approximation and optical pointing thresholds are screening heuristics. No spectral signal analysis was performed.

- ALMA footprint query returned zero rows (cap 20). Earlier December 5 four-product metadata remains a lead requiring footprint/product reconciliation; this is neither absence of all ALMA coverage nor a non-detection.
- Gaia DR3 2487955395000414464, catalog epoch 2016.0; nearest returned source, separation 0.1845 arcsec before proper-motion propagation. Parallax 0.2999227237522394 +/- 0.47374862 mas, insufficient for a secure distance. Physical association remains unvalidated.
- NVSS SkyView 1.4 GHz image, 120 x 120, target pixel [59,59]: -0.00009999999747378752 Jy/beam; background median 0; robust annular scatter 0.0005930399850185494 Jy/beam; central contrast -0.1686226898691488; 2368 valid background pixels.
- Positive control 3C 273 returned central contrast 11172.73 local scatter units. This is a pipeline sanity check, not a calibrated independent-pixel SNR. Target beam and epoch fields were missing; no calibrated sensitivity, upper limit, qualified non-detection, physical association, transient coincidence or technosignature established.

## Reproducibility

Evidence manifest SHA-256: `b4b282337520beb11a82e45df6b143a145fa630a1e931c264f185a1bb66ffde2`.
Replay passed for ALMA.csv, Gaia.csv, NVSS-control.fits and NVSS.fits from preserved bytes. Runner SHA-256: `be631bf61a91ba5a201d2628657e27a2ec6a15d28cdc4d6f7551319077c3a660`. This is the exact experimental runner reported verified by the operator. Manifest and raw files were verified by the runner on the host; this journal does not assert an independent byte-level verification by GitHub or publication of provider payloads.

## Standing daily scientific objective

The owner directed on 2026-12-16 that the joint investigation be performed daily and continuously refined toward unified optical/radio scientific objectives. Each day's manual review selects a small bounded set of new or materially changed referrals, prioritizing justified Breakthrough Listen coverage, with an explicit no-target/no-coverage disposition where appropriate. Preserve publication IDs, immutable inputs, provenance, provider maturity, controls, failures, recovery instructions, interpretation limits and hashes; do not re-query unchanged referrals unnecessarily. Maintain one coordinated report per run and version any revisions. Treat the runner's fixed original queue as a pilot; replace it with a validated versioned referral manifest before day-to-day reuse. Reconfirm coordinates/epochs, eligibility and resource limits before new acquisition. Shared evidence specifications and separate databases remain authoritative. No new automatic schedule or production acquisition is installed or authorized by this entry.

## Convergence roadmap

The owner intends eventually to merge the projects after a unified objective is demonstrated. This is a future design goal, not an immediate repository or runtime migration. Continue Pavilion independent acquisition (especially scientifically justified live or near-real-time collections where provider access, rate limits, completeness and recovery are validated), with Z890 as higher-computation analysis host. Preserve roles, independent operation during outages, provider payloads, original histories, stable identifiers and recovery paths. Evaluate architecture and schema compatibility, source ownership, deduplication, reproducible exports and verified backups before any separately approved merger. Preserve existing CHIME monitor and Euclid transitional deployment; do not broaden the restricted moving-object campaign. The canonical integration and recurring non-CHIME acquisition gates remain unfinished.

Next: create a stable Pavilion scientific environment; implement portable referral input and reporting; reconcile ALMA metadata, check Gaia motion/identity, prioritize public Listen archive coverage and the new five-filter optical referral; validate calibration/beam and a non-CHIME provider end-to-end before any production deployment.

The experimental runner is maintained in the Radio Astronomy repository on the corresponding review branch. Rubin retains authority for optical input and interpretation.
