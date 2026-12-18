"""Conservative transitions for regional links. No application or applicant data."""
from collections import Counter, defaultdict
from datetime import timedelta
from hashlib import sha256

from ranking import normalize
from recovery import age


def digest_key(text):
    return sha256(text.encode()).hexdigest()[:32]


def observe(job, row):
    # A change of city or advertiser weakens the evidence for a repost.
    location = normalize(job.get('location') or '')
    identity = [row['board'], normalize(row['title']), location, str(row['remote_hint'])]
    return dict(board=row['board'], title=row['title'], url=row['url'],
                match=digest_key('\n'.join(identity)) if location else None,
                skills=sorted(row['skills']) if row['description_used'] else None,
                region=job['region'], tier=row['tier'])


def transitions(previous, current, observed, coverage, now, known):
    """Track regional posting IDs independently of grouping and rank."""
    prior = previous.get('records', {})
    baseline = not previous
    if previous and age(now, previous['generated_at']) == timedelta(0):
        return previous
    records, events = {}, []
    expired = defaultdict(list)
    matches = Counter(r['match'] for r in current.values())

    def emit(kind, row, **details):
        events.append(dict(at=now, kind=kind, **details,
                           **{k: row[k] for k in ('board', 'title', 'url', 'region', 'tier')}))

    for key, old in prior.items():
        if key in current:
            continue
        board = old['board']
        if key in observed:
            # A changed filter, title or destination isn't a disappearance.
            continue
        record = old.copy()
        if coverage.get(board, {}).get('status') == 'ok':
            if 'missing_since' not in old:
                record['missing_since'] = now
                emit('missing', old)
            elif 'unlisted_at' not in old and age(now, old['missing_since']) >= timedelta(days=1):
                record['unlisted_at'] = now
                emit('likely_unlisted', old)
            if old['match'] and age(now, record['missing_since']) <= timedelta(days=30):
                expired[old['match']].append(old)
        if 'unlisted_at' not in record or age(now, record['unlisted_at']) < timedelta(days=30):
            records[key] = record

    for key, row in current.items():
        old = prior.get(key)
        records[key] = row.copy()
        if not old:
            if baseline or key in known:
                continue
            alternatives = expired[row['match']]
            if (len(alternatives) == matches[row['match']] == 1
                    and row['board'] != 'lever/jobgether' and alternatives[0]['url'] != row['url']):
                emit('possible_repost', row, prior_url=alternatives[0]['url'])
            else:
                emit('first_observed', row)
            continue
        if 'missing_since' in old:
            emit('reappeared', row, missing_since=old['missing_since'])
        if old['skills'] is not None and row['skills'] is not None and old['skills'] != row['skills']:
            before, after = set(old['skills']), set(row['skills'])
            emit('mentions_changed', row, added=sorted(after - before), removed=sorted(before - after))
        if old['tier'] != 'priority' and row['tier'] == 'priority':
            emit('entered_priority', row)

    return dict(schema=1, generated_at=now, baseline=baseline, records=records, events=events)


def changes(state, previous):
    """Keep multiple scans visible to a once-daily reader."""
    now = state['generated_at']
    events = state['events'] + [e for e in previous.get('items', [])
                                if e['at'] != now and age(now, e['at']) < timedelta(hours=36)]
    return dict(schema=1, generated_at=now, baseline=state['baseline'],
                counts=dict(Counter(e['kind'] for e in events)), items=events)
