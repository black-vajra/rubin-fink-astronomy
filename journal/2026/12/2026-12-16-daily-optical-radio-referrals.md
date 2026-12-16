# 2026-12-16 — Morning review, reconciliation and optical–radio referral objective

Host: Z890 Kubuntu, pots. Scientific generation: 20261216T141614703029Z.
Status: morning publication complete; meteorological assessment and reconciliation pending operator evidence.

## Operational checkpoint

- 350,908 canonical detections; 350,862 non-conflicting; 46 conflicts.
- Astronomical darkness 01:17:44–07:59:07 UTC on December 16; 173 non-conflicting, non-withdrawn detections, 47 visits, 114 distinct DIA objects and 17 distinct SSO identifiers. No supplementary detections outside darkness within the wider weather window.
- Archive-selection packets unchanged at 356,021; sampled-stream packets 13,274.
- Native cumulative execution succeeded; selected manifest fingerprint passed.
- One catch-up receipt (/home/pepper/rubin-live/catchup/2026-12-11/ftransfer_lsst_2026-12-12_488363/report.json) reports permission denied.
- Publication reports 19,220 inspected paths versus 19,539 indexed paths. Source inspection confirms the former is current discovery count and the latter the persistent files table. Actual set reconciliation and targeted permission correction are pending local evidence. No deletion, database mutation or permissions change is claimed.

## Standing reporting objective

Added daily optical–radio follow-up assessment to docs/OBJECTIVES.md. Every morning, afternoon and evening interpretation must include specific scientifically justified target referrals or explicitly record none. Provide target IDs, provenance, optical question, required reference coordinates and uncertainties, plausible provider/collection, evidence status, bounded evaluation and acceptance criteria. Preserve the existing cross-project evidence model and project independence. Future local inference can synthesize these records under human review.

## Initial referrals for Radio Astronomy consideration

These are proposed evaluations only, not confirmed associations or authorization to initiate acquisitions.

1. **171193975370678326 (g)** — existing Pavilion priority from December 1, retained rather than duplicated. Today remains ninth in archive variability triage (3 nights, 3 visits, difference-flux range 18,758.4 nJy). Retrieve original optical quality, errors, astrometric identity and images; then consult available radio continuum archive/catalog metadata such as ASKAP/CASDA and NRAO as appropriate to verified position and sky coverage. The evaluation must record epoch, frequency, beam, uncertainty, sensitivity and alternative associations. No radio detection established.
2. **170666303755911200 (i)** — existing target with documented December 5 Radio Astronomy provider discovery. Current rank eight (4 nights, 6 visits, difference-flux range 7,673.7 nJy). Historical ALMA metadata returned four products, including Band 7; ASKAP catalog search within 60 arcsec returned no matches. Verify exact optical identity, ALMA footprint, science-product availability and sensitivity before selecting a bounded, relevant millimetre counterpart evaluation. Catalog no-match is not a qualified non-detection; metadata is not science-data ingestion.
3. **313853517411385444** — new proposed cross-project review lead, not a new acquisition campaign. Four detections last night; historical u-band rank four (3 nights, 10 visits, difference-flux range 18,001.6 nJy) and i-band shortlist (3 nights, 8 visits, range 75,513.6 nJy). Validate photometry, identity and coordinates, then screen radio continuum archive coverage only if physically appropriate; first use existing provider registry. No association, classification or technosignature established.

Optical variability heuristic is not statistical significance or proof of extragalactic identity. No coordinates are inferred from IDs. Radio Astronomy journal will retain proposals and engineering/evaluation requirements; target acquisition remains separately authorized. Existing named moving-object campaign unchanged. No new timers, services, provider adapters or reverse migration authorized.
