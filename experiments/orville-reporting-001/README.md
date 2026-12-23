# ORV-REPORT-001 — Contemporary radio coverage

Accepted December 23, 2026.

Base deployment:
daily-briefings-SCI-009A-20261219T225848Z

New deployment:
daily-briefings-ORV-001-20261223

These source modules supplement the accepted base deployment.
BASE.sha256 identifies the required original software components.

The morning service alone was upgraded. Afternoon and evening
reporting retain their previous deployment.

The Orville component maintains a persistent candidate watchlist,
exchanges versioned metadata referrals with Radio Astronomy,
validates returned evidence and renders coverage assessments.

No automatic bulk acquisition is implemented.

The first scheduled execution of the upgraded morning service
remains pending at the time of this checkpoint.

Immediate rollback is available by disabling the dedicated
90-orville.conf morning-service drop-in and reloading the
systemd user manager.

The previous deployment remains preserved.
