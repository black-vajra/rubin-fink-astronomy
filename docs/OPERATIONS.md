# Implementations and installed operations

| Directory | Provenance and caveat |
|---|---|
| `src/public-watch` | Earlier public-API watcher; shipped examples may contain limited coverage |
| `src/distant-watch` | Later live/Avro distant-body candidate linker; not an orbit solver |
| `src/bright-watch` | Original bright-alert package and original systemd units; some text still says Pavilion |
| `src/morning-research` | Updated report script with optional strict-benchmark configuration; real footprint inputs still needed |
| `src/historical` | Original historical importer and JPL control-recovery implementation |
| `archive/source-versions` | Earlier distant-watch source retained as historical evidence |
| `archive/report-generators/2026-11-20` | Workspace reporting copies; never installed into Pots nightly jobs in this session |

The original historical importer resolves data next to its script, while JPL recovery assumes `~/rubin-historical-2026`. The morning report assumes `~/rubin-live`. Preserve those deployment directories or deliberately adapt/test configuration before running. This repository reorganizes and archives sources; it is not an implicit installation or automatic path migration.

Current Pots schedule, installed and timer-confirmed November 30, 2026: health at 09:00 America/New_York; sequential science reports at 13:00; bright collection 17:00–13:00. The general collector is unchanged. The three old individual science timers are disabled. The coordinator stops the bright collector before evaluating local freshness and invoking eligible report branches. See [deployment evidence](../reports/2026/11/30/host-validation.md) and [schedule source](../updates/2026-11-30/report-schedule/README.md).

A local branch without target-window observations is labeled awaiting data and retains explicitly dated previous output. The public-API/research branch can still query API histories and run historical benchmarks. Broker statistics do not certify a downloaded night. Bulk-transfer submission and explicit catalog-service health are still separate work. Pots must be running, awake and online; lingering and boot behavior were not changed.

Current distant-watch delivered source is [0.2.3](../updates/2026-11-30/distant-watch-0.2.3/README.md). Earlier imported `src/` sources are preserved rather than overwritten. The user confirmed installation and successful report runs, but this workspace does not contain a complete post-install host-unit capture. Use `tools/capture-pots.py` for that capture before claiming a complete installed-system snapshot.

Do not publish Fink credentials, WireGuard configs, SSH keys or home-directory backups. Public topic names, scientific packet data and non-secret service definitions are sufficient for this archive.
