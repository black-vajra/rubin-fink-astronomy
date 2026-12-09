# Validation Record

Date: 2026-12-09

Host: Z890 Kubuntu, pots

## Regression suite

| Component | Passed |
|---|---:|
| Atomic file publication | 12 |
| Storage boundaries | 11 |
| Atomic generations | 10 |
| Generation manifests | 12 |
| Interruption and concurrency | 4 |
| Generation selection | 12 |
| Unified verification contract | 8 |
| Audit corrections and SQLite integration | 7 |
| Total | 76 |

## AN.22-F.1

Result: PASS.

Actual encrypted ext4 research filesystem.

Publication sequence:

1. UID 1000, primary GID 1000.
2. UID 1001, primary GID 1002, simulated with setpriv.
3. UID 1000, primary GID 1000.

Both identities had supplementary GID 3000.

All three generations verified successfully. Published
permissions, inherited group ownership, atomic pointer
replacement and previous generation preservation passed.

Final selected generation: generation-003.

Manifest SHA-256:

81346ab122a76b6cc2c6384429f74f255e6a016baa263983edc963e7ee3a1d1b

## AN.22-F.2

Result: PASS.

Controlled SIGKILL tests interrupted:

- A temporary file writer.
- An unpublished generation builder.
- A generation publisher after rename and before parent fsync.

The previous publication and authoritative pointer remained
unchanged during interruption.

The simulated second identity successfully retried the
interrupted generation, verified and synchronized the renamed
generation, selected it and replaced the shared status file.

Abandoned staging evidence was preserved.

Final selected generation: generation-003.

Manifest SHA-256:

46231b6c48d05223db53ec1d4783ca2cf4a5d4494d1f3a227bfa8d47c8f691e3

## Reproducing the shared-filesystem probes

These probes are intentionally separate from the ordinary
unprivileged regression suite.

The executed programs use the Z890 test identities and
GID 3000. They require Linux, Python 3, setpriv, sudo and
a suitable setgid shared filesystem.

Before execution, independently verify the expected filesystem
UUID, writable mount state, storage permissions and group
membership. Use only a newly created disposable fixture.

From the candidate directory, after those checks:

    PROBE=cross_uid_publication.py
    FIX=$(mktemp -d /srv/research/staging/publication-replay.XXXXXXXX)
    chmod 2770 "$FIX"
    mkdir "$FIX/code" "$FIX/reports"
    chmod 2750 "$FIX/code"
    chmod 2770 "$FIX/reports"
    cp lib/*.py "$FIX/code/"
    cp "validation/$PROBE" "$FIX/code/probe.py"
    chmod 640 "$FIX/code/"*.py

    python3 -I -B "$FIX/code/probe.py" "$FIX/reports" 1

    sudo setpriv --reuid=1001 --regid=1002 --groups=3000 \
        --no-new-privs \
        /usr/bin/env -i PATH=/usr/bin:/bin \
        /usr/bin/python3 -I -B \
        "$FIX/code/probe.py" "$FIX/reports" 2

    python3 -I -B "$FIX/code/probe.py" "$FIX/reports" 3

Stop immediately if any phase fails.

Repeat using interruption_recovery.py and a different,
newly created fixture.

The second probe deliberately terminates its own test child
processes and retains abandoned staging objects.

Never execute these probes against operational scientific
directories.

The replay instructions are derived from the successful
validation commands. The preserved Python programs are exact
copies of those executed during AN.22-F.1 and AN.22-F.2.

## Scope

These tests establish behavior on the actual Z890 shared
filesystem under Kubuntu, including simulated SableLinux
numeric identities.

They do not establish native SableLinux runtime compatibility
or physical power-loss durability.

No operational scientific data was used by either probe.

## Original evidence references

Original fixtures retained on Z890:

- `/srv/research/staging/atomic-publication-AN22F1.2LZ5jkQW`
- `/srv/research/staging/atomic-publication-AN22F2.i8cWtk5D`

Original execution log SHA-256 digests:

```text
825e81d96434c791f2645397e87d9d50cdd0f443617f0c3cf1be6e1fde09716c  D34-AN22F1-cross-uid-publication.log
a77a4ec2198c5c3721a90ae69059cf2b27c69424d8769287b3b399e59cc022aa  D34-AN22F2-interruption-recovery.log
```
