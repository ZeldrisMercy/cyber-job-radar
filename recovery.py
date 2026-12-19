"""Availability rules for snapshots. All times are UTC, including date boundaries."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from urllib.parse import urlsplit

MAX_CACHE_AGE = timedelta(hours=48)
STALE_AFTER = timedelta(hours=12)
WINDOW = timedelta(days=31)
GROUPS = ('brazil', 'remote', 'other')


def read(folder, name, default):
    path = folder / f'{name}.json'
    return json.loads(path.read_text()) if path.exists() else default


def age(now, timestamp):
    delta = datetime.fromisoformat(now) - datetime.fromisoformat(timestamp)
    if delta.total_seconds() < 0:
        raise ValueError('snapshot from the future')
    return delta


def due(previous, now):
    """Backup ticks only collect when the primary run was missing or incomplete."""
    return (not previous or age(now, previous['generated_at']) >= timedelta(hours=6)
            or not previous.get('coverage')
            or any(v['status'] not in ('ok', 'empty') for v in previous['coverage'].values()))


def board_for(row):
    if 'board' in row:
        return row['board']
    url = urlsplit(row['url'])
    provider = {'jobs.ashbyhq.com': 'ashby', 'jobs.lever.co': 'lever',
                'job-boards.greenhouse.io': 'greenhouse', 'boards.greenhouse.io': 'greenhouse'}
    return f"{provider.get(url.hostname, 'unknown')}/{url.path.split('/')[1]}"


def reconcile(report, previous):
    """Quarantine suspicious counts before advancing observation dates."""
    now = report['generated_at']
    old_time = previous.get('generated_at')
    lag = age(now, old_time).total_seconds() / 3600 if old_time else None
    alerts = []
    if lag is not None and lag >= STALE_AFTER.total_seconds() / 3600:
        alerts.append('late_snapshot')
    for board, entry in report['coverage'].items():
        old = previous.get('coverage', {}).get(board, {})
        baseline = old.get('last_good_count', old.get('count') if old.get('status') == 'ok' else 0)
        last_good = old.get('last_good_at', old_time if old.get('status') == 'ok' else None)
        if entry['status'] == 'ok' and baseline >= 20 and entry['count'] < baseline * 0.5:
            # Require confirmation at the next independent observation.
            if old.get('status') != 'drop' or not 0.8 <= entry['count'] / max(old['count'], 1) <= 1.2:
                entry['status'] = 'drop'
        if entry['status'] == 'ok':
            last_good, baseline = now, entry['count']
        else:
            alerts.append(f"{board}:{entry['status']}")
        entry.update(last_good_at=last_good, last_good_count=baseline or 0)
    def healthy(job):
        provider, slug, _ = job['key'].split('/', 2)
        return report['coverage'][f'{provider}/{slug}']['status'] in ('ok', 'partial')

    report['items'] = [job for job in report['items'] if healthy(job)]
    return dict(gap_hours=round(lag, 2) if lag is not None else None, alerts=alerts)


def recover(folder, stats, groups):
    """Read only previously exported leads. Never reset the age of stale data."""
    now, coverage = stats['generated_at'], stats['coverage']
    found = {}
    fresh = {r['url'] for rows in groups.values() for r in rows}
    for name in (*GROUPS, 'recovery'):
        feed = read(folder, name, {})
        for row in feed.get('items', []):
            board = board_for(row)
            if board not in coverage or coverage[board]['status'] == 'ok' or row['url'] in fresh:
                continue
            seen = row.get('last_confirmed', feed['generated_at'])
            if age(now, seen) <= MAX_CACHE_AGE:
                found.setdefault(row['url'], dict(row, board=board, last_confirmed=seen,
                                                  status='recheck', group=row.get('group', name)))
    return list(found.values())


def rollup(previous, stats):
    """Retain one observation per run for per-board availability in a bounded window."""
    now = stats['generated_at']
    runs = [r for r in previous.get('runs', []) if r['at'] != now and age(now, r['at']) < WINDOW]
    runs.append(dict(at=now, boards={k: v['status'] for k, v in stats['coverage'].items()},
                     unique=stats['unique'], recovered=stats['recovered']))
    return dict(schema=1, runs=runs)


if __name__ == '__main__':
    previous = read(Path('public-data'), 'health', {})
    now = datetime.now(timezone.utc).isoformat()
    print('true' if due(previous, now) else 'false')
