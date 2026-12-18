import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest

from coverage_report import search_plan, summarize

DIRECTORY = json.loads(Path('web_sources.json').read_text())
NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)


class CoverageTests(unittest.TestCase):
    def test_rotation_visits_every_host(self):
        seen = set()
        for i in range(9):
            result = search_plan(DIRECTORY, (NOW + timedelta(days=i)).isoformat())
            self.assertEqual(result['status'], 'planned_only')
            self.assertEqual(sum(map(len, result['targets'].values())), 11)
            for hosts in result['targets'].values():
                seen.update(hosts)
        self.assertEqual(seen, {host for hosts in DIRECTORY.values() for host in hosts})

    def test_uses_sao_paulo_dates(self):
        a = search_plan(DIRECTORY, NOW.isoformat())
        b = search_plan(DIRECTORY, '2026-12-19T01:17:00+00:00')
        self.assertEqual(a['targets'], b['targets'])
        self.assertEqual(b['local_day'], '2026-12-18')

    def test_no_injected_queries(self):
        with self.assertRaises(ValueError):
            search_plan(dict(DIRECTORY, gupy=['x.gupy.io OR site:other']), NOW.isoformat())

    def test_sample_is_not_counted_twice(self):
        stats = dict(generated_at='today', coverage={'lever/a': {'status': 'ok'},
                                                     'ashby/b': {'status': 'failed'}})
        groups = dict(brazil=[dict(board='lever/a', tier='priority')], remote=[])
        result = summarize(stats, groups, {'ashby/b': {}})
        self.assertEqual(result['original']['priority'], 1)
        self.assertEqual(result['expansion']['ok'], 0)
        self.assertEqual(result['expansion']['regional'], 0)

    def test_all_new_boards_have_probe_evidence(self):
        catalog = json.loads(Path('boards.json').read_text())
        active = {f'{p}/{slug}' for p in catalog for slug in catalog[p]}
        accepted = json.loads(Path('docs/expansion.json').read_text())['boards']
        self.assertTrue(accepted.keys() <= active)
        self.assertEqual(len(active - accepted.keys()), 101)
        self.assertTrue(all(row['listings'] > 0 and row['evidence'].startswith('https://')
                            for row in accepted.values()))
