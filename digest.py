"""Build small, public, review-only link feeds from a local scan."""
from datetime import datetime
import intelligence
import lifecycle
from intelligence import HOSTS
import recovery
import coverage_report
import market
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


def public_url(job):
    provider, slug, key = job['key'].split('/', 2)
    u = urlsplit(job['url'])
    if provider == 'greenhouse' and u.netloc == 'boards.greenhouse.io' and key.isdigit():
        return f'https://job-boards.greenhouse.io/{slug}/jobs/{key}'
    if u.scheme == 'https' and u.netloc in HOSTS[provider] and re.fullmatch(r'/[a-zA-Z0-9_./-]+', u.path):
        return u._replace(query='', fragment='').geturl()
    if provider == 'greenhouse' and key.isdigit():
        return f'https://job-boards.greenhouse.io/{slug}/jobs/{key}'
    return None


def digest(report, state, observations=None, signatures=None):
    today = datetime.fromisoformat(report['generated_at']).date().isoformat()
    groups = {'brazil': [], 'remote': [], 'other': []}
    skipped = 0
    unique = set()
    for key in report.get('also_observed', []):
        state.setdefault(lifecycle.digest_key(key), [today, today])[1] = today
    for job in report['items']:
        fingerprint = lifecycle.digest_key(job['key'])
        dates = state.setdefault(fingerprint, [today, today])
        dates[1] = today
        if not job['focus']:
            continue
        link = public_url(job)
        if not link or len(link) > 350 or '@' in job['title']:
            skipped += 1
            continue
        if link in unique:
            continue
        unique.add(link)
        row = dict(title=' '.join(job['title'].split())[:140], url=link,
                   board='/'.join(job['key'].split('/')[:2]), first_seen=dates[0])
        for field in ('tier', 'score', 'track', 'reasons', 'skills', 'description_used', 'remote_hint'):
            row[field] = job[field]
        groups[job['region']].append(row)
        if job['region'] in ('brazil', 'remote') and observations is not None:
            observations[fingerprint] = lifecycle.observe(job, row)
        if signatures is not None:
            signatures[link] = job.get('copy_hash')
    for rows in groups.values():
        rows.sort(key=lambda j: (j['score'], j['first_seen'], j['url']), reverse=True)
        rows.sort(key=lambda j: ('priority', 'review', 'hold').index(j['tier']))
    return groups, skipped


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1) + '\n')


def main():
    output = Path('public-data')
    report = json.loads(Path('feed.json').read_text())
    statefile = output / 'history.json'
    state = json.loads(statefile.read_text()) if statefile.exists() else {}
    availability = recovery.reconcile(report, recovery.read(output, 'health', {}))
    if not report['items']:
        raise SystemExit('No usable listings. Preserve previous data.')
    now = report['generated_at']
    known = set(state)
    observed = {lifecycle.digest_key(job['key']) for job in report['items']}
    observed.update(lifecycle.digest_key(k) for k in report.get('also_observed', []))
    observations, signatures = {}, {}
    groups, skipped = digest(report, state, observations, signatures)
    tracking = lifecycle.transitions(recovery.read(output, 'lifecycle', {}), observations,
                                     observed, report['coverage'], now, known)
    updates = lifecycle.changes(tracking, recovery.read(output, 'changes', {}))
    save(output / 'lifecycle.json', tracking)
    save(output / 'changes.json', updates)
    save(output / 'discovery.json', intelligence.discover(report))
    pairs = intelligence.clusters(groups, signatures, now)
    save(output / 'matches.json', pairs)
    counts = {group: len(rows) for group, rows in groups.items()}
    stats = dict(generated_at=report['generated_at'], unique=len(report['items']),
                 review=counts, withheld=skipped, coverage=report['coverage'], schema=2, **availability)
    save(output / 'sources.json', intelligence.sources(stats, groups))
    cached = recovery.recover(output, stats, groups)
    stats['recovered'] = len(cached)
    if stats['alerts']:
        print('::warning::Coverage degraded. Check health.json and recovery.json.')
    directory = json.loads(Path('web_sources.json').read_text())
    expansion = json.loads(Path('docs/expansion.json').read_text())['boards']
    plan = coverage_report.search_plan(directory, stats['generated_at'])
    save(output / 'search.json', plan)
    save(output / 'cohorts.json', coverage_report.summarize(stats, groups, expansion))
    signals = market.snapshot(stats, groups)
    save(output / 'market.json', signals)
    save(output / 'daily.json', market.daily(recovery.read(output, 'daily', {}), signals))
    save(output / 'priority.json', dict(schema=1, generated_at=report['generated_at'],
                                       items=[r for key in ('brazil', 'remote') for r in groups[key]
                                              if r['tier'] == 'priority']))
    operations = recovery.rollup(recovery.read(output, 'availability', {}), stats)
    save(output / 'availability.json', operations)
    save(output / 'recovery.json', dict(generated_at=report['generated_at'], items=cached))
    print(json.dumps({k: v for k, v in stats.items() if k != 'coverage'}))
    save(output / 'health.json', stats)
    statefile.write_text('{\n' + ',\n'.join(json.dumps(k) + ':' + json.dumps(state[k]) for k in sorted(state)) + '\n}\n')
    for group, rows in groups.items():
        save(output / f'{group}.json', dict(generated_at=report['generated_at'], items=rows))


if __name__ == '__main__':
    main()
