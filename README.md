# Rubin–Fink Astronomy Research

Research archive for extragalactic variability and moving-object recovery using public Rubin/Fink products. Canonical GitHub repository: `black-vajra/rubin-fink-astronomy`.

Start with [current objectives](docs/OBJECTIVES.md), [current status and limitations](docs/STATUS.md), [daily workflow](docs/DAILY-WORKFLOW.md), and the [journal index](journal/README.md).

## Coordinated scientific mission

Established: 2026-12-06.

Rubin Observatory Data Analysis conducts independent,
reproducible scientific research using observational
data acquired from the Vera C. Rubin Observatory
through Fink and associated public astronomical resources.

The project contributes to a coordinated scientific mission
investigating:

- Extraterrestrial life and intelligence.
- SETI, optical SETI and technosignatures.
- Exoplanets, exomoons and potentially habitable worlds.
- Astrobiology and biosignatures.
- Interstellar and potentially intergalactic objects.
- Undiscovered planetary bodies and the outer solar system.
- Icy moons, Titan and extraterrestrial environments.
- Radio and optical astronomy and laser communications.
- Pulsars, astronomical timing and potential navigational
  or communications reference systems.
- Unusual astronomical phenomena.

Rubin's primary responsibilities remain optical observational
acquisition, Fink monitoring, historical archive analysis,
candidate identification, moving-object research, structural
and statistical analysis, observational selection effects,
detection quality and scientific interpretation.

These broader mission objectives do not automatically
authorize new candidate classifications, changes to
screening criteria or expansion of existing restricted
research campaigns.

Scientific conclusions must distinguish confirmed
observations, validated associations, candidates,
interpretations, hypotheses and speculation.

## Coordinated research projects

### Rubin Observatory Data Analysis

Repository:
https://github.com/black-vajra/rubin-fink-astronomy

Independent Rubin/Fink acquisition, optical science,
historical analysis, moving-object research and candidate
investigation.

Operational host: Kubuntu Z890, hostname `pots`.

### Radio Astronomy / Optical SETI Research

Repository:
https://github.com/black-vajra/radio-astronomy

Radio astronomy acquisition, monitoring, SETI research,
external observatory API integration, catalogue indexing
and multi-observatory observational evidence acquisition.

Operational acquisition host: Sable Linux, hostname `sable-hp`.

Rubin consumes relevant independently validated observational
evidence from Radio Astronomy without duplicating its
general-purpose acquisition infrastructure.

### Critical Infrastructure Security Intelligence

Repository:
https://github.com/black-vajra/critical-infrastructure-security-intelligence

Website:
https://bordercybergroup.com

CISI provides specialized defensive cybersecurity research
with ASTROSEC as its central analytical focus.

Rubin consumes relevant scientific infrastructure security,
availability, integrity and provenance intelligence without
duplicating CISI's security research infrastructure.

All three projects retain independent engineering
responsibilities, repositories, databases and services.

## December 6 engineering and scientific checkpoint

- PSA-001 principal investigation completed.
- Historical metadata projection identified as the cause
  of the investigated supplemental metadata deficit.
- Independent provenance-aware enrichment implemented
  and operationally validated.
- Historical acquisition schema safeguards deployed.
- PSA-002 differential quality-screening bias remains
  the next principal structural research investigation.
- Canonical archive: 314,622 detections.
- Active non-conflicting detections: 314,576.
- Existing quarantined conflicts: 46.
- December 5-6 sampled-stream acquisition: 797 unique
  non-conflicting canonical detections.
- All 797 overnight source fingerprints, complete payload
  versions and registered provenance associations verified.
- Canonical, enrichment and Euclid SQLite quick checks passed.
- First unattended Euclid production cycle validated.
- Complete-night acquisition coverage remains unverified.
- Comprehensive independent scientific backup remains
  outstanding.

See:

- [Architecture](docs/ARCHITECTURE.md)
- [Priority structural research](docs/research/PRIORITY_STRUCTURAL_ANALYSIS.md)
- [PSA-001 findings](docs/research/psa001/FINDINGS.md)
- [Acquisition policy](docs/research/psa001/ACQUISITION_POLICY.md)
- [Historical enrichment](src/enrichment/README.md)
- [Euclid integration](docs/research/2026-12-04-euclid-integration.md)
- [December 5 journal](journal/2026/12/2026-12-05-rubin-journal.md)

## Research streams

| Stream | Work demonstrated | Next gate |
|---|---|---|
| Extragalactic | Cumulative quality-filtered triage and four refreshed watchlist histories; PGC template-flux review retained | Source-level errors, image/catalog review and the priority Pavilion radio handoff |
| Named moving objects | Earlier JPL recovery and physical-fit benchmarks for QY297/WV203/CR7/ED138 | Continue uncertainty, dynamics and usable-footprint controls |
| Distant-field pilot | Cumulative month-long field inputs; zero accepted linkages and the same validation-incomplete diagnostic association | Resolve i-band seed exhaustion and missing independent validation epochs |

No unknown-body discovery, Planet Nine identification or mass measurement has been established.

## Contents

| Directory | Purpose |
|---|---|
| `journal/2026/` | Dated journal entries, including same-day suffixes |
| `reports/2026/` | Dated reports, including source reports supplied from Pots |
| `evaluations/` | Retained implementation verification logs |
| `src/` | Collected analysis/collector implementations; installation details vary |
| `data/snapshots/` | Public responses, monthly Parquet products and consistent pilot SQLite backups |
| `data/manifests/` | Checksums, origins and explicit external-data inventory |
| `archive/` | Earlier code versions, generator copies, pilot reports and historical plans |
| `config/examples/` | Non-secret examples |
| `tools/` | Repository validation, local host capture and GitHub publication |

## Latest reports

- [December 1 cumulative results](reports/2026/12/01/research-results.md)
- [December 1 self-contained review and plots](reports/2026/12/01/review.html)
- [December 1 journal](journal/2026/12/2026-12-01-rubin-journal.md)
- [December 1 Pots installation evidence](reports/2026/12/01/host-validation.md)
- [Priority optical/radio handoff for Pavilion](reports/2026/12/01/radio-handoff.md)
- [Catch-up and cumulative coordinator sources](updates/2026-12-01/README.md)

- [November 30 research results and unresolved six-visit association](reports/2026/11/30/research-results.md)
- [November 30 Pots installations and schedule verification](reports/2026/11/30/host-validation.md)
- [November 30 journal](journal/2026/11/2026-11-30-rubin-journal.md)
- [November 30 reviewed update sources](updates/2026-11-30/README.md)

- [November 21 overnight review](reports/2026/11/21/overnight-review.md)
- [November 21 extragalactic report](reports/2026/11/21/2026-11-21-extragalactic-report.md)
- [November 21 moving-object report](reports/2026/11/21/2026-11-21-moving-object-report.md)

- [November 20 restricted-watchlist physical orbit benchmark](reports/2026/11/20/physical-orbit-watchlist/report.md)
- [November 20 QY297 distant-binary investigation](reports/2026/11/20/qy297-investigation/report.md)
- [November 20 extragalactic report](reports/2026/11/20/2026-11-20-extragalactic-report.md)
- [November 20 moving-object report](reports/2026/11/20/2026-11-20-moving-object-report.md)
- [November 19 all-alert control recovery](reports/2026/11/19/slow-control-recovery.md)
- [November 20 journal](journal/2026/11/2026-11-20-rubin-journal.md)
- [November 20 image/reference investigation](reports/2026/11/20/image-reference/report.md)
- [Broader extragalactic scan methodology and run instructions](docs/EXTRAGALACTIC-SCAN.md)

On Pots, `bash tools/run-extragalactic-scan.sh` generates a dated first-pass review list from the full local index. It downloads no data and does not push automatically.

The November 20 refresh made seven successful small Fink queries. The million-alert database on Pots was not present in that reporting workspace. See [external data](data/manifests/external-data.json). An initial commit is an archive of the available work, not proof that every file on Pots has been uploaded.

## Local use

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
python3 tools/verify_archive.py
```

Original scripts are preserved with their original path assumptions. Consult [source and operations notes](docs/OPERATIONS.md) before running them. Merely cloning this repository does not install services or download alerts.

For GitHub publication, run `bash tools/publish-github.sh` from this checkout after authenticating `gh` as `black-vajra`. It creates a private repository if absent and pushes `main` without force. [Publication and large datasets](docs/ARCHIVING.md) explains how to capture the remaining Pots files and upload large raw data as release assets with committed checksums.

Public scientific data retain their upstream terms and attribution. No blanket redistribution license is asserted for third-party data or earlier code of unverified licensing. See [sources](docs/SOURCES.md).

## Coordinated engineering documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Cross-project evidence interfaces](docs/CROSS-PROJECT-EVIDENCE.md)
- [Scientific integrity and recovery](docs/INTEGRITY-AND-RECOVERY.md)
- [ChatGPT project card](chatgpt/PROJECT_CARD.md)
- [Initial engineering continuation prompt](chatgpt/INITIAL_PROMPT.md)
- [December 6 reconciliation journal](journal/2026/12/2026-12-06-rubin-journal.md)
