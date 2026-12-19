import json
import tempfile
import unittest
from pathlib import Path

from ranking import classify
from timeline import archive, handoff

BASE = dict(generated_at='2027-01-01T01:17:00+00:00', sample=2, with_description=2,
            boards_ok=1, boards_total=2, junior_titles=1, senior_titles=0,
            skills={'SIEM': 1, 'private': 2}, tracks={'defense': 2},
            examples={'SIEM': [{'url': 'private'}]})


class Timeline(unittest.TestCase):
    def test_local_midnight_and_replay(self):
        with tempfile.TemporaryDirectory() as path:
            folder = Path(path)
            old = dict(BASE, generated_at='2026-12-30T15:00:00+00:00')
            new = dict(BASE, generated_at='2027-01-01T03:00:00+00:00')
            for point in [BASE, BASE, new]:
                archive(folder, point, dict(days={'old':old, 'today':BASE}))
            data = (folder / '2026-12.json').read_text()
            records = json.loads(data)['observations']
            self.assertEqual(len(records), 2)
            self.assertEqual(records[BASE['generated_at']]['local_day'], '2026-12-31')
            self.assertEqual(records[old['generated_at']]['origin'], 'daily_backfill')
            self.assertTrue((folder / '2027-01.json').exists())
            self.assertNotIn('private', data)
            with self.assertRaises(ValueError):
                archive(folder, dict(new, junior_titles=2), dict(days={}))

    def test_handoff_has_no_jobs(self):
        now = BASE['generated_at']
        health = dict(generated_at=now, alerts=['empty'], recovered=1)
        plan = dict(generated_at=now, local_day='2026-12-31', targets={}, security_watch=[])
        queue = dict(generated_at=now, items=[{'url': 'private'}])
        changes = dict(generated_at=now, counts={})
        packet = handoff(BASE, health, plan, queue, changes)
        self.assertEqual(packet['priority_count'], 1)
        self.assertNotIn('private', json.dumps(packet))
        with self.assertRaises(ValueError):
            handoff(BASE, health, plan, dict(queue, generated_at='old'), changes)

    def test_scope_and_location(self):
        for title in ['CYBER SECURITY ANALYST II | GRC TI MG', 'DevOps Engineer', 'Compliance Analyst']:
            self.assertNotEqual(classify(title, 'Belo Horizonte', 'Linux Security+')['tier'], 'priority')
        self.assertEqual(classify('SOC L1', 'Remote LATAM')['tier'], 'priority')
        self.assertEqual(classify('Incident Response / DFIR', 'LATAM')['tier'], 'review')
        self.assertEqual(classify('SOC Analyst', 'Remote Brazil')['tier'], 'priority')
