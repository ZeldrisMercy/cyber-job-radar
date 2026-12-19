"""Render a public, aggregate-only dashboard for GitHub's Markdown reader."""
from collections import Counter, defaultdict
from pathlib import Path

from ranking import SKILLS
from recovery import read

TRACKS = {
    'defense': 'Defensive security', 'security': 'Security',
    'infra_security': 'Infrastructure and security', 'infra': 'Infrastructure',
    'support': 'Support',
}
PROVIDERS = {'ashby': 'Ashby', 'greenhouse': 'Greenhouse', 'lever': 'Lever'}


def percent(part, total):
    return f'{part / total:.1%}' if total else '—'


def breakdown(title, counts, names, total, limit=None):
    lines = [f'## {title}', '']
    ordered = sorted(((counts.get(key, 0), label) for key, label in names.items()),
                     key=lambda pair: (-pair[0], pair[1]))
    if not total or not any(n for n, _ in ordered):
        return lines + ['No observations in this sample.', '']
    lines += ['| Category | Links | Share |', '| --- | ---: | ---: |']
    for n, name in ordered[:limit]:
        if n:
            lines.append(f'| {name} | {n:,} | {percent(n, total)} |')
    return lines + ['']


def overview(health, market, daily):
    if health['generated_at'] != market['generated_at']:
        raise ValueError('Inconsistent snapshot')
    statuses = defaultdict(Counter)
    for board, record in health['coverage'].items():
        statuses[board.split('/')[0]][record['status']] += 1
    ok = sum(s['ok'] for s in statuses.values())
    total = len(health['coverage'])
    size = market['sample']
    if (ok, total, size) != (market['boards_ok'], market['boards_total'],
                             sum(health['review'][k] for k in ('brazil', 'remote'))):
        raise ValueError('Coverage and sample totals disagree')
    when = health['generated_at'][:16].replace('T', ' ')
    coverage = 'Partial coverage' if ok != total else 'All boards returned listings'
    lines = [
        '# Cyber Job Radar · Market overview', '',
        f'**{coverage}** · {when} UTC · Alerts in this run: {len(health["alerts"])}', '',
        'Check the [workflow runs](https://github.com/ZeldrisMercy/cyber-job-radar/actions) '
        'if this snapshot is more than 12 hours old.', '',
        '| Metric | Current scan |', '| --- | ---: |',
        f'| Boards returning listings | {ok} / {total} |',
        f'| Distinct URLs across all roles | {health["unique"]:,} |',
        f'| Regional title matches | {size:,} |',
        f'| Brazil matches | {health["review"]["brazil"]:,} |',
        f'| Remote or regional matches outside the Brazil group | {health["review"]["remote"]:,} |',
        f'| Matches with description text | {percent(market["with_description"], size)} |', '',
        'Counts cover selected public boards. A listing can appear under multiple URLs. '
        'Regional matches include international listings with unverified work eligibility.', '',
        '## Source health', '',
        '| Provider | Returning listings | Empty | Other gaps |',
        '| --- | ---: | ---: | ---: |']
    for key, name in PROVIDERS.items():
        s = statuses[key]
        if s.total():
            lines.append(f"| {name} | {s['ok']} / {s.total()} | {s['empty']} | "
                         f"{s.total() - s['ok'] - s['empty']} |")
    lines += ['', 'Empty, failed, skipped and quarantined boards do not contribute current matches. '
              'Independent portal searches are outside these figures.', '']
    lines += breakdown('Role mix', market['tracks'], TRACKS, size)
    lines += breakdown('Most mentioned skills', market['skills'], {k: k for k in SKILLS}, size, 8)
    lines += ['Each skill counts once per regional URL. Mentions can overlap and may be optional.', '',
              '## Recent samples', '',
              'Best coverage per UTC day, with ties resolved by recency. '
              'Compare similar samples only. A daily sample can differ from the current scan.', '']
    days = sorted(daily['days'].items(), reverse=True)[:7]
    if days:
        lines += ['| Day (UTC) | Boards | Regional links | Junior titles |',
                  '| --- | ---: | ---: | ---: |']
        for day, d in days:
            lines.append(f"| {day} | {d['boards_ok']} / {d['boards_total']} | "
                         f"{d['sample']:,} | {d['junior_titles']:,} |")
    else:
        lines += ['Daily history is pending.']
    lines += ['', '[Project](https://github.com/ZeldrisMercy/cyber-job-radar) · '
              '[Methodology](https://github.com/ZeldrisMercy/cyber-job-radar/blob/main/docs/contracts.md)', '']
    return '\n'.join(lines)


def publish(folder):
    page = overview(*(read(folder, name, {}) for name in ('health', 'market', 'daily')))
    (folder / 'README.md').write_text(page, encoding='utf-8')


if __name__ == '__main__':
    publish(Path('public-data'))
