# RUB-ROMAN-003B/C — Z890 production activation

Date: 2026-12-31 (EST). Host: canonical Z890 SableLinux.

## Confirmed operator-supplied evidence

- Production candidate commit: `53d51aa61b173b33efda3959b4848f7f623edc1e`.
- Independent Roman runtime installed; dependency check PASS.
- Host acceptance: 30/30 automated tests passed.
- Separate production register initialized; target `171193975370678326` registered and explicitly approved for a fixed-coordinate confirmation query.
- Roman systemd unit definitions validated and installed.
- Manually started production service: Result=success, ExecMainStatus=0.
- Independently verified published briefing: COMPLETE, completed UTC 2026-12-31T13:11:06.262120+00:00; one approved/reviewed target, zero deferred, zero science-product downloads. No matching products returned by the bounded search. No astronomical non-detection or association established.
- Timer enabled and active, Persistent=yes; next elapse 2026-12-31 17:30:00 EST. User lingering: yes.
- Existing Rubin and Euclid timers still listed; no modification or interruption of those services was requested.

## Acceptance boundary

The standalone Roman metadata service is installed, manually validated, and configured for unattended operation. Actual scheduled execution has not yet been observed. The initial 17:30 cycle may legitimately return NO_TARGETS_DUE because the manually executed request is within the 22-hour minimum retry interval. Recheck the scheduled trigger, exit status, and actual subsequent due-target query before declaring unattended runtime acceptance.

Scope is locally operator-approved, fixed-coordinate metadata confirmation only. No unattended scientific catalogue/image downloads, authenticated external request transport, moving-object ephemerides, or integration into combined Rubin briefings have been deployed. No general Roman archive mirroring is authorized.

The Roman branch is independent of the existing daily-reporting development branch. This documentation commit does not alter the deployed runtime.
