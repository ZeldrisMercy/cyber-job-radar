"""Render accessible GitHub Markdown from public links only."""
import html
import json
import re
from pathlib import Path
from recovery import read


def label(text):
    return re.sub(r'([\[\]\\*()_~|\x60])', lambda m: '\\' + m[1], html.escape(text))


def highlights(folder):
    changes = read(folder, 'changes', {})
    if not changes:
        return []
    matches = read(folder, 'matches', {})
    sources = read(folder, 'sources', {})['boards']
    lines = ['## What changed', '']
    if changes['baseline']:
        lines.append('Tracking started with this snapshot. Comparisons begin on the next scan.')
    elif not changes['items']:
        lines.append('No regional changes detected in the last 36 hours.')
    else:
        lines.append('Last 36 hours · ' + ' · '.join(
            f"{kind.replace('_', ' ')} {n}" for kind, n in changes['counts'].items()))
    lines.extend(['', '[Event history](changes.json) · [Source performance](sources.json) · '
                  '[Compare listings](matches.json)', '',
                  'Identical text is grouped below. Separate links can represent different openings. '
                  'Check location on each page.', ''])
    priority = {r['url']: r for r in read(folder, 'priority', {}).get('items', [])}
    if matches['compare']:
        lines.extend(['### Compare possible duplicates', '',
                      'Title and skills overlap. Both listings remain in the priority queue.', ''])
        for pair in matches['compare'][:8]:
            a, b = (priority[url] for url in pair['urls'])
            lines.append(f"- {label(a['title'])} · [{label(a['board'])}]({a['url']}) "
                         f"and [{label(b['board'])}]({b['url']})")
        lines.append('')
    junior = sorted(((-entry.get('junior', 0), board, entry)
                     for board, entry in sources.items() if entry.get('junior') and not entry['aggregator']))
    if junior:
        lines.extend(['### Boards with junior titles', '',
                      'Regional and remote matches excluding held listings and the known aggregator. '
                      'Verify country and experience on each listing.', ''])
        for count, board, entry in junior[:5]:
            lines.append(f"- [{label(board)}]({entry['junior_examples'][0]}) · {-count} junior title matches")
        lines.append('')
    return lines


def render(folder, destination=None):
    stats = json.loads((folder / 'health.json').read_text())
    market = json.loads((folder / 'market.json').read_text())
    coverage = stats['coverage']
    ok = sum(entry['status'] == 'ok' for entry in coverage.values())
    lines = ['# Cyber Job Radar', '',
             f"Updated {stats['generated_at'][:16].replace('T', ' ')} UTC · {ok}/{len(coverage)} boards returned listings",
             '', 'Review leads only. Check location, seniority and application status on each employer page. Dates show first observation in UTC.',
             '', '[Brazil](#brazil) · [Remote and regional](#remote-and-regional) · [Other locations](other.json) · [Board health](health.json)', '']
    lines.extend([f"**{market['tiers'].get('priority', 0)} priority leads** from {market['sample']} regional title matches. "
                  "Scores order the review queue. They do not predict eligibility.",
                  "", "[Coverage by cohort](cohorts.json) · [Web search plan](search.json) · [Skill mentions](market.json) · [Daily samples](daily.json) · [Availability](availability.json)", ""])
    if stats.get('alerts'):
        lines[3:3] = [f"**Coverage alert** · {stats['recovered']} earlier links require confirmation. "
                      "[Inspect recovery data](recovery.json).", ""]
    lines.extend(highlights(folder))
    for name, heading in [('brazil', 'Brazil'), ('remote', 'Remote and regional')]:
        rows = json.loads((folder / f'{name}.json').read_text())['items']
        lines.extend([f'## {heading}', '', f'{len(rows)} title matches', ''])
        if not rows:
            lines.extend(['No current matches. Check board health before drawing conclusions.', ''])
        copies = {}
        for row in rows:
            if 'copy_group' in row:
                copies.setdefault(row['copy_group'], []).append(row)
        tier = None
        for row in rows:
            if row.get('copy_group', row['url']) != row['url']:
                continue
            if row['tier'] != tier:
                tier = row['tier']
                header = {'priority': 'Priority', 'review': 'Check requirements', 'hold': 'Likely outside scope'}[tier]
                lines.extend(['', f'### {header}', ''])
            url = row['url']
            board = row['board'].split('/', 1)[1]
            signals = ', '.join(row['skills'][:3]) or row['track'].replace('_', ' ')
            lines.append(f"- **{row['score']}** · [{label(row['title'])}]({url}) · {label(board)} · {label(signals)} · {row['first_seen']}")
            if url in copies:
                lines.extend(['', f"<details><summary>{len(copies[url]) - 1} additional listing(s) with the same text</summary>", ''])
                for n, copy in enumerate(copies[url][1:], 2):
                    lines.append(f"- [{label(copy['board'])} · listing {n}]({copy['url']})")
                lines.extend(['', '</details>', ''])
        lines.append('')
    (destination or folder / 'README.md').write_text('\n'.join(lines))


if __name__ == '__main__':
    render(Path('public-data'), Path('local-review.md'))
