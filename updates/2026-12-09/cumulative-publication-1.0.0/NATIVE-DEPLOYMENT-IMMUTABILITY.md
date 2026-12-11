# Native deployment immutability defect

Date: 2026-12-11 UTC

Checkpoint: Z890-MIG-004D.36-AN.23-E.15J

Affected revision:
716a5aba2f9d8e3e01ca9f3cf14064bad126a6f9

Classification: release blocker

## Observed failure

Native SableLinux scientific publication completed successfully
in 121.184 seconds using the production launcher bootstrap.

All 18 selected stable scientific artifact SHA256 fingerprints
matched the accepted Kubuntu baseline. Five scientific database
tables remained logically equivalent.

The subsequent unchanged-input replay was rejected before
scientific execution by strict deployment inventory verification.

Expected deployment files: 45.
Actual deployment files: 52.
Unexpected Python bytecode files: 7.
Unexpected cache directories: 3.
Modified committed files: 0.
Missing committed files: 0.

The published scientific generation and operational database,
WAL and SHM remained unchanged.

## Root cause

The production bootstrap uses Python isolated mode and disables
bytecode generation. It also removes inherited PYTHON environment
variables.

Interpreter flags are not automatically inherited by scientific
child processes.

The cumulative application invoked two child Python interpreters
without explicit bytecode suppression.

Source inspection identified the same missing interpreter flag
in the Euclid daily application.

## Correction

Add explicit -B to the distant-field, extragalactic and Euclid
Python subprocess invocations.

Preserve existing import semantics and scientific algorithms.

Do not weaken deployment inventory verification.
Do not automatically remove unexpected deployment artifacts.

## Regression

tests/test_deployment_immutability.py checks all three explicit
sys.executable command constructions using Python AST inspection.

It also tests actual local module imports in synthetic child
processes with sanitized Python environment variables.

Negative control:
Original implementation rejected at all three launch sites,
with six expected subtest failures and zero unexpected errors.

Positive control:
Both regression methods passed on corrected source.

These targeted tests supplement, but do not replace,
full application execution and deployment inventory validation.

## Evidence

Native original scientific generation:
20261211T230435288386Z

Original native publication inventory receipt SHA256:
f07eb15ac50a6b3783cf30c123592593fd2d97a623bbf4e2beb658627de6d2ae

Correction patch SHA256:
b05a6022fc59881184632373ed3a6a350163bc5418670321c3237de939c9cf46

Regression source SHA256:
ffc8da87d99049f858fe027209ad1f90d07b94208c04816aa4612e4fbac97128

## Outstanding acceptance

Reconstruct a new versioned deployment from the corrected commit.
Execute the consolidated regression including both new tests.
Execute full native scientific publication.
Verify exact deployed file inventory after execution.
Verify scientific equivalence and unchanged-input replay.
Validate Euclid execution and downstream publication consumers.

The defective deployment is retained as historical evidence.

The corrected candidate remains unauthorized for production.
Historical archive ingestion completeness remains unverified.
