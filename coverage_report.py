"""Keep scheduled API observations and external search plans separate."""
from collections import Counter
from datetime import datetime
import re
from zoneinfo import ZoneInfo

DOMAINS = {
    'gupy': 'gupy.io',
    'inhire': 'inhire.app',
    'solides': 'vagas.solides.com.br',
    'empregare': 'empregare.com',
    'pandape': 'pandape.infojobs.com.br',
}
SECURITY_WATCH = ('kryptus.gupy.io', 'ishtecnologia.gupy.io', 'netsecurity.gupy.io',
                  'vultuscyber.vagas.solides.com.br', 'ntsec.empregare.com')
DAILY = {'gupy': 4, 'inhire': 2, 'solides': 2, 'empregare': 1, 'pandape': 2}


def search_plan(directory, timestamp):
    """Cycle through every host exactly once before repeating it."""
    if set(directory) != set(DOMAINS):
        raise ValueError('Invalid portal set')
    day = datetime.fromisoformat(timestamp).astimezone(ZoneInfo('America/Sao_Paulo')).date()
    targets = {}
    for portal, suffix in DOMAINS.items():
        hosts = directory[portal]
        if not hosts or len(hosts) != len(set(hosts)) or not all(
            re.fullmatch(r'[a-z0-9][a-z0-9-]*\.' + re.escape(suffix), h) for h in hosts
        ):
            raise ValueError('Invalid or duplicate portal host')
        count = min(DAILY[portal], len(hosts))
        start = day.toordinal() * count
        targets[portal] = [hosts[(start + i) % len(hosts)] for i in range(count)]
    return dict(schema=1, generated_at=timestamp, local_day=day.isoformat(),
                status='planned_only', targets=targets,
                security_watch=[h for h in SECURITY_WATCH if any(h in v for v in directory.values())
                                and not any(h in v for v in targets.values())])


def summarize(stats, groups, expansion):
    """Measure the incremental yield using live observations and canonical links."""
    coverage = stats['coverage']
    details = {}
    for cohort in ('original', 'expansion'):
        names = {name for name in coverage if (name in expansion) == (cohort == 'expansion')}
        rows = [r for region in ('brazil', 'remote') for r in groups[region] if r['board'] in names]
        details[cohort] = dict(
            boards=len(names), ok=sum(coverage[name]['status'] == 'ok' for name in names),
            regional=len(rows), priority=sum(r['tier'] == 'priority' for r in rows),
            brazil=sum(r['board'] in names for r in groups['brazil']),
            by_provider=dict(Counter(name.split('/')[0] for name in names)))
    return dict(schema=1, generated_at=stats['generated_at'], **details)
