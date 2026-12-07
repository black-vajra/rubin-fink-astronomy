"""Supervise general Rubin LSST alert acquisition."""

import fcntl
import math
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from shared_atomic import atomic_write_text


VERSION = "2.0.0-candidate"

RESEARCH_ROOT = Path("/srv/research/data/rubin/live")


def utc(timestamp):
    return datetime.fromtimestamp(
        timestamp, timezone.utc
    ).isoformat(timespec="seconds")


def verify_storage(guard, directory):
    subprocess.run(
        [str(guard), str(directory)],
        check=True
    )


def report_gap(heartbeat):
    now = time.time()

    if heartbeat.exists():
        previous = float(heartbeat.read_text())

        if not math.isfinite(previous):
            raise ValueError("Invalid heartbeat timestamp")

        if not 0 < previous <= now:
            raise ValueError("Invalid heartbeat timestamp")

        gap = now - previous

        print(
            f"Collector liveness gap: approximately "
            f"{gap / 60:.1f} minutes "
            f"({utc(previous)} to {utc(now)})",
            flush=True
        )

    else:
        print(
            f"No previous collector heartbeat at {utc(now)}",
            flush=True
        )


def mark_seen(heartbeat):
    atomic_write_text(heartbeat, str(time.time()))


def stop_child(child):
    if child.poll() is not None:
        return

    child.send_signal(signal.SIGINT)

    try:
        child.wait(timeout=20)

    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()


def supervise(command, heartbeat, interval=30):
    stopping = False

    def request_stop(signum, frame):
        nonlocal stopping
        stopping = True

    previous_term = signal.signal(
        signal.SIGTERM, request_stop
    )

    previous_int = signal.signal(
        signal.SIGINT, request_stop
    )

    try:
        if stopping:
            return 0

        child = subprocess.Popen(command)

        try:
            while not stopping:
                status = child.poll()

                if status is not None:
                    print(
                        f"Fink collector exited with status {status}",
                        flush=True
                    )

                    return status if status > 0 else 1

                mark_seen(heartbeat)

                for _ in range(interval):
                    if stopping or child.poll() is not None:
                        break

                    time.sleep(1)

        finally:
            stop_child(child)

        print("Collector stopped.", flush=True)

        return 0

    finally:
        signal.signal(signal.SIGTERM, previous_term)
        signal.signal(signal.SIGINT, previous_int)


def main():
    os.umask(0o007)

    home = Path.home()
    native = home / "rubin-live"

    guard = (
        home / "sablelinux/tools/maintenance"
        / "research-storage-guard.sh"
    )

    state = RESEARCH_ROOT / "state/collector"
    alerts = RESEARCH_ROOT / "alerts/unattended"
    heartbeat = state / "last-collector-seen"

    client = native / "venv/bin/finkctl"

    verify_storage(guard, state)
    verify_storage(guard, alerts)

    if not os.access(client, os.X_OK):
        raise RuntimeError("Native Fink client unavailable")

    lock_path = state / "collector.lock"

    flags = (
        os.O_CREAT | os.O_RDWR
        | os.O_NOFOLLOW | os.O_CLOEXEC
    )

    with os.fdopen(
        os.open(lock_path, flags, 0o660),
        "a+"
    ) as lock:

        info = os.fstat(lock.fileno())

        if info.st_gid != 3000:
            raise PermissionError("Incorrect lock group")

        if info.st_mode & 0o777 != 0o660:
            raise PermissionError("Incorrect lock permissions")

        try:
            fcntl.flock(
                lock,
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )

        except BlockingIOError:
            print(
                "Another general collector holds the lock.",
                file=sys.stderr,
                flush=True
            )

            return 1

        report_gap(heartbeat)

        print(
            f"Starting general collector {VERSION}",
            flush=True
        )

        command = [
            str(client),
            "stream",
            "-survey",
            "lsst",
            "--save",
            "-outdir",
            str(alerts),
        ]

        return supervise(command, heartbeat)


if __name__ == "__main__":
    raise SystemExit(main())
