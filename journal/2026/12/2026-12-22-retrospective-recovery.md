# December 22, 2026 — Retrospective scientific recovery

## Operational context

The Z890 SableLinux installation was offline during part
of the December 21–22 observing window while independent
system recovery imaging was undertaken from Kubuntu.

Following restoration of SableLinux, research storage was
confirmed mounted read/write at /srv/research.

General, quasar and solar-system collectors were running.
All ten Rubin operational timers were present.

Kubuntu's retired astronomical infrastructure was verified
inactive. No changes to Kubuntu acquisition were necessary.

## Initial evening scientific report

The scheduled December 22 evening summary completed
at 18:15 Eastern.

- Cumulative canonical detections: 608001.
- Active canonical detections: 607955.
- Quarantined historical conflicts: 46.
- Overnight non-conflicting detections: 30554.
- Distinct overnight DIA objects: 26868.
- Distinct represented science visits: 158.
- Official scientific exposures: 413.
- Official total exposures: 508.
- Overnight provenance failures: 0.
- Invalid overnight records: 0.
- Unclassified candidate objects: 913.
- Accepted distant-object proposals: 0.

Between the afternoon and evening population snapshots,
30172 previously observed records entered the current
canonical population.

Exact receipt timestamps remain unavailable.

The integrated interpretation correctly withheld its
scientific synthesis because independent meteorological
evidence was unavailable.

Initial evening evidence SHA256:
da212acb065a2a278955bc06b06e3ce57905d9b522ab43a1c63be6d25832e555

## Historical Fink recovery

Recovery topic: ftransfer_lsst_2026-12-22_224629

Requested observation window, UTC:

- Start: 2026-12-21T22:00:00Z.
- End: 2026-12-22T14:00:00Z, exclusive.

Requested fields: diaSource, ssSource and xm.

The initial download attempt encountered
UNKNOWN_TOPIC_OR_PART before the transfer topic became
available. Retrying after job completion succeeded.

Transfer results:

- Avro files: 1677.
- Readable packets: 167239.
- Distinct source identities: 167239.
- Within requested window: 167239.
- Outside requested window: 0.
- File errors: 0.
- i-band measurements: 63373.
- z-band measurements: 99570.
- y-band measurements: 4296.
- Transfer duration: approximately 130 seconds.

Submitted configuration SHA256:
3d7e4e6cb253d71ebba288d8f4d3ff41d9879769782cbf98b391e921912aaacd

The recovered population is approximately 5.47 times
the size of the initial nightly sampled population.

Independent upstream final packet-count reconciliation
remains outstanding.

The exact number of new canonical detections remains
pending automated cumulative ingestion and reconciliation.

No manual database changes were undertaken.

## Independent meteorology

The persistent morning meteorology service encountered
a DMC connection failure following restoration.

The GOES-19 archive failed because of an incomplete
ACMF nightly inventory.

A subsequent manual DMC acquisition succeeded:

- Station: 300034.
- Measurements: 1902.
- Earliest UTC: 2026-12-01 00:00:00.
- Latest UTC: 2026-12-22 15:45:00.
- Acquisition validation: PASS.

DMC evidence SHA256:
37d20fa32a78b39486f4834cd4b8975513564d8613203356f960881f2c912f5b

The GOES-19 retrospective acquisition remains pending.

## Optical-radio research opportunities

The initial evening report identified three candidates
for human review:

- 171194030183415819
- 313985345706262538
- 313853533153132568

Candidate 313853533153132568 warrants particular review
because of recurring measurements across multiple
photometric bands and observing dates.

No radio counterpart, technosignature or astronomical
discovery has been established.

Candidate priorities must be reassessed following
historical ingestion.

## Overnight disposition

Leave all currently scheduled acquisition and processing
infrastructure operating overnight.

No acceptance criteria, production configuration or
scientific objectives were changed.

## Next session

1. Verify automated ingestion of the historical transfer.
2. Reconcile new, overlapping and conflicting identities.
3. Inspect the new cumulative publication.
4. Recover missing GOES-19 meteorological observations.
5. Regenerate the December 22 retrospective weather report.
6. Regenerate the consolidated evening scientific summary.
7. Review the December 23 morning briefing.
8. Reassess optical-radio candidate priorities.
9. Record human-reviewed scientific interpretation.

Scientific completeness and discovery claims remain
unverified pending supporting evidence.
