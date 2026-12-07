# Shared Atomic Research Output

Established December 7, 2026 UTC.

## Implementation

    src/shared/shared_atomic.py

Public interface:

    atomic_write_text(destination, content, encoding="utf-8")

The function atomically replaces shared text output
while maintaining group accessibility across the
two Z890 operating system identities.

## Filesystem requirements

- Shared research group: GID 3000.
- Containing directory must have setgid enabled.
- Generated output file mode: 0660.
- Symbolic file destinations are rejected.
- Caller must verify mounted research storage.
- Containing directories must be trusted.

Private credentials must not use this shared
output mechanism.

## Implementation behavior

The function creates a temporary file in the
destination directory, writes the complete content,
flushes buffers, applies mode 0660, verifies group
ownership and synchronizes the file.

The destination is replaced atomically and the
containing directory is synchronized.

Temporary files are cleaned up following failure.

## Integration validation

Z890-MIG-004D.03:

- Four alternating atomic writes under UID 1001
  and UID 1000 passed.
- Shared GID 3000 and mode 0660 maintained.
- Incorrect group ownership rejected.
- Missing setgid rejected.
- Symbolic file destination rejected.
- Injected replacement failure handled.
- Original content preserved.
- Temporary file cleanup verified.

## Permanent regression tests

    tests/test_shared_atomic.py

Execute from the Rubin repository:

    python3 -I -B tests/test_shared_atomic.py

Verify the research storage mount before execution.

Z890-MIG-004D.04:

Seven tests passed:

- Initial file creation.
- Existing file replacement.
- Missing setgid rejection.
- Incorrect group rejection.
- Symbolic destination rejection.
- Injected replacement failure and cleanup.
- Unicode content preservation.

The suite requires no third-party Python packages
and runs without elevated privileges.

## Validation limitations

The permanent regression suite currently requires
the mounted Z890 research filesystem, accessible
staging storage and membership in GID 3000.

Cross-UID integration validation was performed
using simulated numeric identities under SableLinux.

Native Kubuntu validation remains pending.

Concurrent writers, sudden power loss and failures
occurring after destination replacement remain
outside the validated scope.

The collector and reporting applications have
not yet been adapted to use this module.

Privileged cross-UID regression test packaging
remains outstanding.
