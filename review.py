"""Render accessible GitHub Markdown from public links only."""
import html
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


def label(text):
    return re.sub(r'([\[\]\\*()_~|\x60])', lambda m: '\\' + m[1], html.escape(text))


def render(folder):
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
    for name, heading in [('brazil', 'Brazil'), ('remote', 'Remote and regional')]:
        rows = json.loads((folder / f'{name}.json').read_text())['items']
        lines.extend([f'## {heading}', '', f'{len(rows)} title matches', ''])
        if not rows:
            lines.extend(['No current matches. Check board health before drawing conclusions.', ''])
        tier = None
        for row in rows:
            if row['tier'] != tier:
                tier = row['tier']
                header = {'priority': 'Priority', 'review': 'Check requirements', 'hold': 'Likely outside scope'}[tier]
                lines.extend(['', f'### {header}', ''])
            url = row['url']
            board = urlsplit(url).path.strip('/').split('/')[0]
            signals = ', '.join(row['skills'][:3]) or row['track'].replace('_', ' ')
            lines.append(f"- **{row['score']}** · [{label(row['title'])}]({url}) · {label(board)} · {label(signals)} · {row['first_seen']}")
        lines.append('')
    (folder / 'README.md').write_text('\n'.join(lines))


if __name__ == '__main__':
    render(Path('public-data'))
