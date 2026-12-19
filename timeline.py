"""Store immutable aggregate observations by São Paulo month. No personal fields."""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json

from ranking import SKILLS
from recovery import read

LOCAL = ZoneInfo('America/Sao_Paulo')
TRACKS = ('defense', 'security', 'infra_security', 'infra', 'support')
FIELDS = ('sample', 'with_description', 'boards_ok', 'boards_total', 'junior_titles', 'senior_titles')


def aggregate(snapshot, origin):
    at = datetime.fromisoformat(snapshot['generated_at'])
    if at.utcoffset() is None:
        raise ValueError('Missing snapshot timezone')
    point = {k: snapshot[k] for k in FIELDS}
    point.update(local_day=at.astimezone(LOCAL).date().isoformat(), origin=origin,
                 skills={k: snapshot['skills'].get(k, 0) for k in SKILLS},
                 tracks={k: snapshot['tracks'].get(k, 0) for k in TRACKS})
    values = [*point['skills'].values(), *point['tracks'].values(), *(point[k] for k in FIELDS)]
    if any(type(n) is not int or n < 0 for n in values):
        raise ValueError('Unexpected metric')
    if sum(point['tracks'].values()) != point['sample'] or point['boards_ok'] > point['boards_total']:
        raise ValueError('Inconsistent aggregate')
    return point


def archive(folder, market, daily):
    folder.mkdir(exist_ok=True)
    by_month = {}
    # Backfill recorded daily observations once. Never synthesize missing runs.
    seeds = daily['days'].values() if not any(folder.glob('????-??.json')) else []
    for snapshot in [market, *seeds]:
        stamp = snapshot['generated_at']
        point = aggregate(snapshot, 'scan' if snapshot is market else 'daily_backfill')
        month = point['local_day'][:7]
        if month not in by_month:
            by_month[month] = read(folder, month, {'schema': 1, 'observations': {}})
        records = by_month[month]['observations']
        if stamp in records and records[stamp] != point and snapshot is market:
            raise ValueError('Conflicting snapshot')
        records.setdefault(stamp, point)
    for month, payload in by_month.items():
        (folder / (month + '.json')).write_text(json.dumps(payload, sort_keys=True, indent=1) + '\n')


def handoff(market, health, plan, priority, changes):
    if any(x['generated_at'] != market['generated_at'] for x in (health, plan, priority, changes)):
        raise ValueError('Mixed collection timestamps')
    return dict(schema=1, generated_at=market['generated_at'],
                local_day=plan['local_day'], boards_ok=market['boards_ok'],
                boards_total=market['boards_total'], alerts=health['alerts'],
                sample=market['sample'], priority_count=len(priority['items']),
                recovered=health['recovered'], changes_36h=changes['counts'],
                planned_only=dict(targets=plan['targets'], security_watch=plan['security_watch']))


def main():
    folder = Path('public-data')
    market = read(folder, 'market', {})
    packet = handoff(market, *(read(folder, f, {}) for f in ('health', 'search', 'priority', 'changes')))
    archive(folder / 'timeline', market, read(folder, 'daily', {}))
    (folder / 'handoff.json').write_text(json.dumps(packet, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
