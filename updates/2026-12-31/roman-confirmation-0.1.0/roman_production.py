"""Production metadata-only scheduling and verified publication.

Local operator approval only. No catalogue downloads or moving-object requests.
"""
import argparse
import fcntl
import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

from roman_briefing import verify_cycle, render
from roman_daily import run_cycle
from roman_targets import connect, register, approve_query, approved_requests

MAX_TARGETS = 3
RETRY_INTERVAL = timedelta(hours=22)
MIN_FREE_BYTES = 2 * 1024**3


def utc():
    return datetime.now(timezone.utc)


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def atomic(path, value):
    fd, tmp = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        dfd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def parse_time(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError('Naive schedule timestamp')
    return result.astimezone(timezone.utc)


def due_requests(requests, attempts, timestamp, limit=MAX_TARGETS):
    due = []
    for request in requests:
        identifier = request['request_id']
        last = parse_time(attempts[identifier]) if identifier in attempts else None
        if last is not None and last > timestamp:
            raise ValueError('Future attempt timestamp')
        if last is None or timestamp - last >= RETRY_INTERVAL:
            due.append((last or datetime.min.replace(tzinfo=timezone.utc), identifier))
    return [identifier for _, identifier in sorted(due)[:limit]]


def load_attempts(root):
    path = root / 'schedule.json'
    if not path.exists():
        return {}
    body = json.loads(path.read_text())
    if body.get('version') != 1 or not isinstance(body.get('attempts'), dict):
        raise ValueError('Invalid scheduler state')
    for stamp in body['attempts'].values():
        parse_time(stamp)
    return body['attempts']


def publish(root, cycle_path, cycle, timestamp):
    # One atomic pointer includes the exact verified cycle manifest and rendered text.
    receipt = {
        'schema_version': 1,
        'published_utc': timestamp.isoformat(),
        'cycle': str(cycle_path.relative_to(root)),
        'cycle_manifest_sha256': sha(cycle_path / 'CYCLE-SHA256SUMS'),
        'status': cycle['status'],
        'briefing': render(cycle),
        'science_detection_established': False,
    }
    atomic(root / 'LATEST.json', receipt)
    return receipt


def read_latest(root):
    root = Path(root).resolve()
    receipt = json.loads((root / 'LATEST.json').read_text())
    if receipt.get('schema_version') != 1 or receipt.get('science_detection_established') is not False:
        raise ValueError('Unsupported publication')
    relative = Path(receipt['cycle'])
    if relative.is_absolute() or '..' in relative.parts or len(relative.parts) != 2 or relative.parts[0] != 'cycles':
        raise ValueError('Invalid publication path')
    cycle_path = root / relative
    if cycle_path.is_symlink() or (root / 'cycles').is_symlink():
        raise ValueError('Unexpected symlink')
    if sha(cycle_path / 'CYCLE-SHA256SUMS') != receipt['cycle_manifest_sha256']:
        raise ValueError('Publication manifest mismatch')
    cycle = verify_cycle(cycle_path)
    if cycle['status'] != receipt['status'] or render(cycle) != receipt['briefing']:
        raise ValueError('Publication replay mismatch')
    return receipt


def execute(root, query=None, clock=utc, free_bytes=None):
    root = Path(root).resolve()
    if not root.is_dir() or not (root / 'targets.sqlite3').is_file():
        raise RuntimeError('Production root/register not initialized')
    if (shutil.disk_usage(root).free if free_bytes is None else free_bytes) < MIN_FREE_BYTES:
        raise RuntimeError('Insufficient free research storage')
    with (root / '.production.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        timestamp = clock()
        attempts = load_attempts(root)
        con = connect(root / 'targets.sqlite3')
        try:
            requests = approved_requests(con)
            ids = due_requests(requests, attempts, timestamp)
            if not ids and requests:
                return {'status': 'NO_TARGETS_DUE', 'approved_requests': len(requests)}
            kwargs = {'request_ids': ids}
            if query is not None:
                kwargs['query'] = query
            path, _ = run_cycle(con, root / 'cycles', **kwargs)
        finally:
            con.close()
        cycle = verify_cycle(path)
        # Record attempts, not success, so failures cannot consume the whole queue.
        for identifier in ids:
            attempts[identifier] = timestamp.isoformat()
        atomic(root / 'schedule.json', {'version': 1, 'attempts': attempts})
        return publish(root, path, cycle, clock())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('init')
    sub.add_parser('run')
    sub.add_parser('report')
    sub.add_parser('list')
    add = sub.add_parser('register')
    add.add_argument('--id', required=True)
    add.add_argument('--origin', choices=['RUBIN', 'RADIO_ASTRONOMY'], required=True)
    add.add_argument('--purpose', required=True)
    add.add_argument('--ra', type=float, required=True)
    add.add_argument('--dec', type=float, required=True)
    add.add_argument('--provenance', required=True)
    approval = sub.add_parser('approve')
    approval.add_argument('--id', required=True)
    args = parser.parse_args()
    root = args.root
    if args.command == 'init':
        root.mkdir(parents=True, exist_ok=True)
        connect(root / 'targets.sqlite3').close()
        print('Roman metadata register initialized')
        return 0
    if args.command == 'run':
        receipt = execute(root)
        print(json.dumps(receipt, indent=2))
        return int(receipt['status'] == 'REVIEW_REQUIRED')
    if args.command == 'report':
        print(read_latest(root)['briefing'])
        return 0
    if not (root / 'targets.sqlite3').is_file():
        raise RuntimeError('Register not initialized')
    with (root / '.production.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        con = connect(root / 'targets.sqlite3')
        try:
            if args.command == 'register':
                print(register(con, args.id, args.origin, args.purpose, args.ra, args.dec, args.provenance))
            elif args.command == 'approve':
                approve_query(con, args.id)
                print('APPROVED_QUERY')
            elif args.command == 'list':
                print(json.dumps(con.execute('SELECT request_id,status FROM requests ORDER BY registered_utc,request_id').fetchall(), indent=2))
        finally:
            con.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
