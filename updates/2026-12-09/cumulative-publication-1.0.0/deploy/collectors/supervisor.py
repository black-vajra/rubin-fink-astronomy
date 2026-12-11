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


VERSION = "2.1.0-durable-candidate"

RESEARCH_ROOT = Path("/srv/research/data/rubin")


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


def supervise(command, heartbeat, interval=30, *, env=None):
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

        child = subprocess.Popen(command, env=env)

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



def collector_profile(name, home):

    home = Path(home)

    if name == "general":

        root = RESEARCH_ROOT / "live"
        credentials_home = home

    elif name == "quasar":

        root = RESEARCH_ROOT / "quasar"
        credentials_home = home / "rubin-quasar/fink-home"

    else:

        raise ValueError("Unknown collector profile")

    return {
        "name": name,
        "state": root / "state/collector",
        "alerts": root / "alerts/unattended",
        "credentials_home": credentials_home,
        "python": home / "rubin-live/venv/bin/python",
        "guard": (
            home / "sablelinux/tools/maintenance"
            / "research-storage-guard.sh"
        ),
    }


def child_launch(profile):

    entry = Path(__file__).resolve().with_name(
        "acquire.py"
    )

    command = [
        str(profile["python"]),
        "-I",
        "-B",
        str(entry),
        str(profile["alerts"]),
    ]

    environment = dict(os.environ)

    environment["HOME"] = str(
        profile["credentials_home"]
    )

    return command, environment


def run_profile(name, home):

    os.umask(0o007)

    profile = collector_profile(name, home)

    state = profile["state"]
    alerts = profile["alerts"]

    verify_storage(profile["guard"], state)
    verify_storage(profile["guard"], alerts)

    if not os.access(profile["python"], os.X_OK):

        raise RuntimeError("Rubin Python runtime unavailable")

    credentials = (
        profile["credentials_home"]
        / ".finkclient/lsst_credentials.yml"
    )

    if not credentials.is_file() or credentials.is_symlink():

        raise RuntimeError("Collector credentials unavailable")

    heartbeat = state / "last-collector-seen"
    lock_path = state / "collector.lock"

    flags = (
        os.O_CREAT | os.O_RDWR
        | os.O_NOFOLLOW | os.O_CLOEXEC
    )

    with os.fdopen(
        os.open(lock_path, flags, 0o660),
        "a+",
    ) as lock:

        import stat

        info = os.fstat(lock.fileno())

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_gid != 3000
            or stat.S_IMODE(info.st_mode) != 0o660
        ):

            raise PermissionError("Invalid collector lock")

        try:

            fcntl.flock(
                lock,
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )

        except BlockingIOError:

            print(
                f"Another {name} collector holds the lock.",
                file=sys.stderr,
                flush=True,
            )

            return 1

        report_gap(heartbeat)

        print(
            f"Starting {name} collector {VERSION}",
            flush=True,
        )

        command, environment = child_launch(profile)

        return supervise(
            command,
            heartbeat,
            env=environment,
        )


def main():

    import argparse

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "profile",
        choices=("general", "quasar"),
    )

    args = parser.parse_args()

    return run_profile(args.profile, Path.home())


if __name__ == "__main__":
    raise SystemExit(main())
