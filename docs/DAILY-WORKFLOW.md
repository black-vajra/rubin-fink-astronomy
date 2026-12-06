# Scientific workflow reconciliation - December 6, 2026

## Scientific acquisition requirements

1. Verify collector health and actual observation freshness.
2. Distinguish sampled-stream receipt from complete archival
   acquisition.
3. Apply the current historical acquisition schema policy.
4. Preserve raw acquisition evidence and original metadata.
5. Validate canonical identity, observation versions and
   acquisition provenance using the correct fingerprint
   semantics.
6. Preserve observation time scales and record acquisition,
   processing and report-generation timestamps separately.
7. Retain conflicts, unavailable metadata and rejected
   observations for appropriate scientific investigation.
8. Validate supplemental evidence independently before
   incorporating it into scientific analysis.

See:

- [Architecture](ARCHITECTURE.md)
- [Acquisition policy](research/psa001/ACQUISITION_POLICY.md)
- [Structural research](research/PRIORITY_STRUCTURAL_ANALYSIS.md)

## Scientific interpretation requirements

Distinguish confirmed observations, validated associations,
candidates, interpretations, hypotheses and speculation.

Missing metadata is not a negative catalogue match.

Unavailable coverage is not an astronomical non-detection.

Non-detection claims require documented coverage,
sensitivity and relevant observational limitations.

Security incidents are not evidence of corrupted scientific
measurements without independently supporting evidence.

## Engineering coordination

Use authenticated GitHub retrieval for repository inspection
where appropriate.

Verify local and remote synchronization before modifications.
Do not modify the same files locally and remotely concurrently.

Maintain independent Rubin, Radio Astronomy and CISI
operational environments.

Do not publish private data, credentials or sensitive
infrastructure information.

Record scientific and engineering timestamps in UTC.
Existing local journal-day naming conventions may remain
in use with explicit UTC event timestamps.

Comprehensive independent backup verification remains
an outstanding engineering requirement.

---

The earlier daily workflow remains preserved below.

---

# Daily research record

Current December 1 additions: the installed cumulative user timer imports newly received local data automatically. Review `~/rubin-live/cumulative/latest.html` and export with `~/rubin-live/operations/rubin-cumulative --export-review`. The catch-up portal request is still manual; preserve the submitted configuration, actual topic, final job count/status where available and verification receipt. The cumulative store retains older observations and reuses a 90-observed-day window, rather than resetting science to one topic/night. Keep data freshness, completeness, computation-budget exhaustion and scientific validation separate. See [December 1 operations](OPERATIONS.md) and [host evidence](../reports/2026/12/01/host-validation.md).

1. Verify job completion and observation freshness separately. Record observing epochs, API query time, generation time, host, source selection and errors.
2. Save new reports under `reports/YYYY/MM/DD/`. Preserve supplied originals and identify fresh computations versus carried-forward results.
3. Save query responses in a dated `data/snapshots/YYYY-MM-DD/` directory. Keep large raw packets outside Git history, with a committed inventory and a verified durable archive.
4. Write only new journal material to `journal/YYYY/MM/YYYY-MM-DD-rubin-journal.md`. The second entry is `YYYY-MM-DDb-rubin-journal.md`, then `c`, and so on. Use America/New_York for the journal day and UTC for observation epochs. Never put a new day's entry into an older date's file.
5. Describe accomplishments, failed tests, interpretation, remaining uncertainty and next objectives. Link evidence. Update the status/objective pages when evidence changes them.
6. Run `python3 tools/verify_archive.py`, inspect `git diff --stat` and `git diff`, then commit and push explicitly.

Suggested commit title: `Record YYYY-MM-DD reports, findings and research objectives`.

No automatic GitHub pushes or new scheduled tasks are installed by this archive. The nightly scientific jobs and explicit version-control publication are separate operations.

Original reports retain original relative data paths. Their corresponding snapshots now live in `data/snapshots/`; use the import manifest to resolve moved evidence. Older reports may contain superseded conclusions or stale instructions. Current status pages and later journal entries explain the updates.

## Installed timing as of November 30

The 09:00 Eastern health check is separate from the 13:00 sequential science coordinator. Bright collection stays open until 13:00 for delayed packets from the target 17:00–09:00 observation window. A missing local night is awaiting data, not evidence of no observing or no objects. The general collector is unchanged. See [operations](OPERATIONS.md).

The scheduler does not submit new bulk transfers or certify completeness. Record source manifests and import verification before making complete-night claims. Distinguish missing catalog data, failed service requests and successful no-match responses. During the CDS disruption, an empty Fink crossmatch cannot establish novelty. Catalog-health automation remains pending.
