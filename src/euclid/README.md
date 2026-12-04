# Euclid v0.1.2 staged upgrade

Install all Python files and schema.sql together in src/euclid. Python 3.12+ on Linux; existing mocpy and astropy required only for spatial acquisition. Offline import does not contact remote services. Run `python -m unittest -v test_euclid` from the directory, then `python validate_historical.py` on Pots before copying files. `euclid_acquire.py --import-supplementary` adds the schema and imports archived target CSVs with corresponding ADQL, excluding schema discovery CSVs. Identical payloads share a record while each response and row occurrence retains its own link. Repeated raw paths must match their stored checksum and metadata. No automatic changes to raw files. Use `--coverage-only` or `--include-control --target control:euclid-edfs --radius 10` for subsequent validation. The latter makes remote requests; do not run it during offline deployment.

Tests run in preparation: four unit tests (CSV repair and rejection, signed IDs, duplicate import, mocked timeout accounting); full 209-record import using CSV fixtures reconstructed from supplied JSON exports, including duplicate spectroscopy acquisition; second import zero new queries. Original host raw response and live MOC/network validation not performed in preparation. SIA2 repair supports only the observed three-fragment AWS JSON defect, failing closed otherwise. New attempt records cover new live requests, not legacy attempts. A process killed during a request may leave STARTED as an interrupted-attempt indicator. HTTP size cap stores a bounded prefix, not a full oversized response. No scheduling or coverage refresh configured by this release.

## Automated operation

The daily controller coordinates target registration, coverage
refresh, coverage screening, base acquisition, supplementary
acquisition and database integrity verification.

### Offline validation

    ~/rubin-euclid/venv/bin/python src/euclid/euclid_daily.py --offline

### Generate an engineering status report

    ~/rubin-euclid/venv/bin/python src/euclid/euclid_daily.py --report-only

### Install systemd user units

From the repository root:

    mkdir -p ~/.config/systemd/user
    cp src/euclid/systemd/* ~/.config/systemd/user/
    systemctl --user daemon-reload
    systemctl --user enable --now rubin-euclid.timer rubin-euclid-report.timer

### Monitor operation

    systemctl --user list-timers --all --full
    journalctl --user -u rubin-euclid.service -f

Latest consolidated engineering report:

    ~/rubin-euclid/reports/euclid-status-latest.json

Runtime data and raw astronomical evidence are maintained outside
the Git repository.
