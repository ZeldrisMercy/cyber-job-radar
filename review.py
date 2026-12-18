"""Render accessible GitHub Markdown from public links only."""
import html
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


def label(text):
    return re.sub(r'([\[\]\\*()_~|\x60])', lambda m: '\\' + m[1], html.escape(text))


def priority(row):
    title = row['title'].lower()
    senior = re.search(r'\b(sr|senior|sênior|staff|manager|director|principal|head|lead)\b', title)
    defensive = re.search(r'\bsoc\b|blue team|security operations|incident response|csirt|detection', title)
    security = re.search(r'security|cyber|seguran|ciber|firewall|iam\b', title)
    return (bool(senior), not defensive, not security, title)


def render(folder):
    stats = json.loads((folder / 'health.json').read_text())
    coverage = stats['coverage']
    ok = sum(entry['status'] == 'ok' for entry in coverage.values())
    lines = ['# Cyber Job Radar', '',
             f"Updated {stats['generated_at'][:16].replace('T', ' ')} UTC · {ok}/{len(coverage)} boards returned listings",
             '', 'Review leads only. Check location, seniority and application status on each employer page. Dates show first observation in UTC.',
             '', '[Brazil](#brazil) · [Remote and regional](#remote-and-regional) · [Other locations](other.json) · [Board health](health.json)', '']
    if stats.get('alerts'):
        lines[3:3] = [f"**Coverage alert** · {stats['recovered']} earlier links require confirmation. "
                      "[Inspect recovery data](recovery.json).", ""]
    for name, heading in [('brazil', 'Brazil'), ('remote', 'Remote and regional')]:
        rows = json.loads((folder / f'{name}.json').read_text())['items']
        lines.extend([f'## {heading}', '', f'{len(rows)} title matches', ''])
        for row in sorted(rows, key=priority):
            url = row['url']
            board = urlsplit(url).path.strip('/').split('/')[0]
            lines.append(f"- [{label(row['title'])}]({url}) · {label(board)} · {row['first_seen']}")
        lines.append('')
    (folder / 'README.md').write_text('\n'.join(lines))


if __name__ == '__main__':
    render(Path('public-data'))
