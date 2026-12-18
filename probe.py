"""Read-only acceptance probe for public ATS identifiers."""
import json
from collections import defaultdict
from pathlib import Path
from datetime import datetime, timezone
from radar import scan
from ranking import BRAZIL, METRO, normalize

def main():
    config = defaultdict(list)
    active = json.loads(Path("boards.json").read_text())
    for board in sorted(json.loads(Path("candidates.json").read_text())):
        provider, slug = board.split('/')
        if slug not in active[provider]:
            config[provider].append(slug)
    if not config:
        return
    result = scan(config, {}, datetime.now(timezone.utc).isoformat())
    for board, status in result['coverage'].items():
        rows = [j for j in result['items'] if j['key'].startswith(board + '/')]
        local = [j for j in rows if BRAZIL.search(normalize(j['location'] or '')) or METRO.search(normalize(j['location'] or ''))]
        print("PROBE", json.dumps(dict(board=board, **status, br=len(local),
              br_focus=sum(j['focus'] for j in local),
              target=sum(j.get('region') in ('brazil','remote') for j in rows),
              priority=sum(j.get('tier') == 'priority' for j in rows))))

if __name__ == '__main__':
    main()
