"""Bounded, reproducible snapshots for independent research clients."""
from collections import Counter
from datetime import date, timedelta


def snapshot(stats, groups):
    # Counts use distinct canonical links from usable rows, including partial boards.
    rows = groups['brazil'] + groups['remote']
    skills = Counter(skill for row in rows for skill in row['skills'])
    coverage = stats['coverage']
    evidence = {}
    for row in rows:
        for skill in row['skills']:
            examples = evidence.setdefault(skill, [])
            if len(examples) < 2 and all(x['board'] != row['board'] for x in examples):
                examples.append(dict(board=row['board'], url=row['url']))
    return dict(
        schema=1, generated_at=stats['generated_at'],
        scope='Unique title-matched Brazil and remote/regional URLs. Mentions, not requirements or eligibility.',
        boards_ok=sum(v['status'] == 'ok' for v in coverage.values()),
        boards_total=len(coverage), alerts=stats['alerts'],
        sample=len(rows), with_description=sum(r['description_used'] for r in rows),
        skills=dict(skills.most_common()), examples=evidence,
        tracks=dict(Counter(r['track'] for r in rows)),
        tiers=dict(Counter(r['tier'] for r in rows)),
        senior_titles=sum('senior' in r['reasons'] for r in rows),
        junior_titles=sum('junior' in r['reasons'] for r in rows),
        top_boards=dict(Counter(r['board'] for r in rows).most_common(12)))


def daily(previous, market):
    """One point per UTC day. Prefer complete coverage over later partial runs."""
    stamp = market['generated_at']
    cutoff = (date.fromisoformat(stamp[:10]) - timedelta(days=30)).isoformat()
    days = {k: v for k, v in previous.get('days', {}).items() if cutoff <= k <= stamp[:10]}
    point = {k: market[k] for k in ('generated_at', 'sample', 'with_description', 'boards_ok',
                                    'boards_total', 'skills', 'tracks', 'junior_titles', 'senior_titles')}
    current = days.get(stamp[:10])
    if not current or point['boards_ok'] * current['boards_total'] >= current['boards_ok'] * point['boards_total']:
        days[stamp[:10]] = point
    return dict(schema=1, days=days)
