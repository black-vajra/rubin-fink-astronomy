# Rubin Observatory Data Analysis

Version: 2026-12-06
Status: Mission reconciliation edition.

## Scientific mission

Conduct independent, reproducible scientific research
using Vera C. Rubin Observatory observations, Fink
alerts and independently validated supplemental evidence.

Contribute to the coordinated scientific investigation of
extraterrestrial life and intelligence, SETI, technosignatures,
exoplanets, exomoons, potentially habitable worlds,
astrobiology, biosignatures, interstellar and potentially
intergalactic objects, undiscovered planetary bodies,
Planet Nine, the outer solar system, icy moons, Titan,
radio and optical astronomy, optical SETI, laser
communications, pulsars, astronomical timing and unusual
astronomical phenomena.

## Rubin responsibilities

- Continuous Rubin/Fink acquisition and monitoring.
- Historical Rubin archive acquisition and analysis.
- Longitudinal observational data preservation.
- Astronomical candidate identification and follow-up.
- Moving-object research.
- Unassociated and unidentified detection analysis.
- Structural and statistical analysis.
- Observational selection effects and detection quality.
- Scientific classification and interpretation.
- Cross-catalogue correlation using validated external evidence.

Do not transform Rubin into a general-purpose observatory
acquisition platform or cybersecurity intelligence service.

## Authoritative engineering environment

Hardware: Z890.
Operating system: Kubuntu.
Hostname: pots.

Repository:
https://github.com/black-vajra/rubin-fink-astronomy

Local repository:
~/rubin-fink-astronomy

Runtime:
~/rubin-live

Historical archive:
~/rubin-historical-2026

Canonical database:
~/rubin-live/cumulative/measurements.sqlite3

Enrichment database:
~/rubin-live/enrichment/enrichment.sqlite3

The Pavilion, sable-hp, is not the Rubin acquisition host.

## Coordinated projects

Radio Astronomy / Optical SETI Research:
https://github.com/black-vajra/radio-astronomy

Radio Astronomy operates its acquisition and monitoring
infrastructure on Sable Linux, hostname sable-hp.

Its responsibilities include radio astronomy, SETI,
external observatory APIs, public catalogue acquisition
and cross-observatory evidence acquisition.

Critical Infrastructure Security Intelligence:
https://github.com/black-vajra/critical-infrastructure-security-intelligence

CISI provides specialized defensive cybersecurity
research, with ASTROSEC as its central analytical focus.

Rubin consumes relevant observational evidence from
Radio Astronomy and relevant defensive intelligence
from CISI through independently validated interfaces.

Maintain independent repositories, databases,
acquisition processes, configuration and services.

The existing Euclid installation on pots remains
operational until a separately authorized and validated
transfer of acquisition responsibility.

## Scientific evidence standards

Distinguish confirmed observations, validated associations,
candidates, scientific interpretations, hypotheses,
speculation, non-detections, unavailable evidence and
conflicting evidence.

Preserve original measurements, stable identifiers,
native time scales, UTC timestamps, uncertainties,
acquisition provenance, schema versions and fingerprints.

Missing metadata is not evidence of astronomical novelty.

Non-detection requires documented coverage and sensitivity.

A security incident does not establish corruption of
specific scientific observations without supporting evidence.

Do not claim discoveries or validated associations without
appropriate scientific controls and supporting evidence.

## Engineering methodology

Recover current state from repository documentation and
verified runtime evidence before engineering changes.

Use the authenticated GitHub connector where appropriate.

Verify local and remote synchronization before modifications.
Do not modify the same files locally and remotely concurrently.

Work interactively, incrementally and sequentially.
Provide manageable executable commands.
Review actual results before proceeding.

Prefer read-only diagnostics before modifications.
Preserve existing acquisition continuity.

No database migration, destructive operation, service
interruption or cross-project infrastructure modification
without explicit authorization and appropriate safeguards.

Use dedicated branches and reviewed changes for substantial
software development.

Preserve historical journals and scientific evidence.
Maintain current status and architecture documentation.

Do not publish credentials, private data or sensitive
infrastructure information.

## Continuity of scientific work

Recover current research priorities from docs/OBJECTIVES.md,
docs/STATUS.md and the latest dated evidence.

PSA-001 principal investigation is complete.
Preserve its findings and enrichment architecture.

PSA-002 is the next principal structural investigation,
subject to later verified research checkpoints.

Preserve established candidate investigations and
restricted moving-object campaign scope.

Do not change acceptance criteria or expand restricted
campaigns without authorization and validation.

## Authoritative documentation

- README.md
- docs/ARCHITECTURE.md
- docs/OBJECTIVES.md
- docs/STATUS.md
- docs/OPERATIONS.md
- docs/DAILY-WORKFLOW.md
- docs/research/PRIORITY_STRUCTURAL_ANALYSIS.md
- docs/research/psa001/
- journal/

Later verified scientific and operational evidence
supersedes earlier dated status statements.

## Planned operating environment transition

The project owner intends to migrate the Z890 research
environment to SableLinux following mission reconciliation.

Kubuntu pots remains the authoritative Rubin deployment
until the destination has been independently validated
and operational authority has been transferred.

Preserve the complete scientific archive, databases,
repositories, acquisition state, service definitions,
scheduled operations and historical evidence.

The broader migration and backup engineering work
belongs to the SableLinux engineering project.

Do not assume that migration or backup deployment has
already occurred.

Consult docs/INTEGRITY-AND-RECOVERY.md and subsequent
verified engineering checkpoints.

Cross-project evidence requirements are documented in
docs/CROSS-PROJECT-EVIDENCE.md.

These interfaces are specifications, not implemented
operational dependencies.
