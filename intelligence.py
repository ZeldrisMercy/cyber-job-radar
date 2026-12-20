"""Review groups, passive board discovery and per-board signal quality."""
from collections import Counter, defaultdict
import html
import re

from ranking import normalize

HOSTS = {
    'ashby': {'jobs.ashbyhq.com'},
    'lever': {'jobs.lever.co'},
    'greenhouse': {'boards.greenhouse.io', 'job-boards.greenhouse.io'},
}
PROVIDER = {host: provider for provider, hosts in HOSTS.items() for host in hosts}
LINK = re.compile(r'https://([a-zA-Z0-9.-]+)/([a-zA-Z0-9_-]{2,64})(?=[/?#"\s<]|$)')


def references(description):
    """Extract identifiers only. No link is visited or activated."""
    found = set()
    for host, slug in LINK.findall(html.unescape((description or '')[:64000])):
        if host.lower() in PROVIDER and slug.lower() not in {'embed', 'jobs', 'api', 'apply'}:
            found.add(PROVIDER[host.lower()] + '/' + slug)
    return sorted(found)[:10]


def discover(report):
    active = {board.casefold() for board in report['coverage']}
    counts = Counter(board for job in report['items'] for board in job.get('references', [])
                     if board.casefold() not in active)
    return dict(schema=1, generated_at=report['generated_at'], status='unverified',
                candidates=dict(counts.most_common(100)))


def clusters(groups, signatures, now):
    """Group identical ad copy, never discard separate application URLs."""
    exact, similar = defaultdict(list), defaultdict(list)
    for region in ('brazil', 'remote'):
        for row in groups[region]:
            title = normalize(row['title'])
            key = (region, title, row['remote_hint'], row['tier'])
            signature = signatures.get(row['url'])
            if signature:
                exact[key, signature].append(row)
            if row['tier'] == 'priority':
                similar[key].append(row)
    copies, possible = [], []
    for rows in exact.values():
        if len(rows) > 1:
            copies.append([r['url'] for r in rows])
            for row in rows:
                row['copy_group'] = rows[0]['url']
    for rows in similar.values():
        for i, first in enumerate(rows):
            for second in rows[i+1:]:
                if first['board'] == second['board']:
                    continue
                if first.get('copy_group') and first.get('copy_group') == second.get('copy_group'):
                    continue
                a, b = set(first['skills']), set(second['skills'])
                if len(a & b) >= 3 and len(a & b) >= 0.75 * len(a | b):
                    possible.append(dict(urls=[first['url'], second['url']], common=sorted(a & b),
                                         only_first=sorted(a - b), only_second=sorted(b - a)))
    return dict(schema=1, generated_at=now, identical_text=copies, compare=possible)


def sources(stats, groups):
    rows = defaultdict(list)
    for region in ('brazil', 'remote'):
        for row in groups[region]:
            rows[row['board']].append((region, row))
    boards = {}
    for board, health in sorted(stats['coverage'].items()):
        sample = rows[board]
        priority = [r for _, r in sample if r['tier'] == 'priority']
        junior = [r for _, r in sample if 'junior' in r['reasons'] and r['tier'] != 'hold']
        br_security = [r for region, r in sample if region == 'brazil'
                       and r['track'] in ('security', 'defense', 'infra_security') and r['tier'] != 'hold']
        boards[board] = dict(status=health['status'])
        if health['status'] != 'ok':
            continue
        boards[board].update(
            listings=health['count'], regional=len(sample), priority=len(priority),
            priority_groups=len({r.get('copy_group', r['url']) for r in priority}),
            junior=len(junior), junior_examples=[r['url'] for r in junior[:2]],
            brazil_security=len(br_security),
            brazil_defense_priority=sum(r['track'] == 'defense' and r['tier'] == 'priority'
                                        for r in br_security),
            aggregator=board == 'lever/jobgether')
    return dict(schema=1, generated_at=stats['generated_at'], boards=boards)
