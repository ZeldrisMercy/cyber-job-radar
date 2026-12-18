import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from digest import save
from recovery import due, reconcile, recover, rollup

NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
STAMP = NOW.isoformat()
BOARD = 'lever/sample'


def ago(hours):
    return (NOW - timedelta(hours=hours)).isoformat()


def snapshot(hours, count=50, status='ok'):
    return dict(generated_at=ago(hours), coverage={BOARD: dict(status=status, count=count)},
                items=[dict(key=BOARD + '/id')], recovered=0, unique=count)


class RecoveryTests(unittest.TestCase):
    def test_fallback_tick(self):
        self.assertTrue(due({}, STAMP))
        self.assertFalse(due(snapshot(4), STAMP))
        self.assertTrue(due(snapshot(6), STAMP))
        self.assertTrue(due(snapshot(1, 0, 'failed'), STAMP))

    def test_drop_then_confirmation(self):
        drop = snapshot(4, 8)
        self.assertTrue(reconcile(drop, snapshot(12))['alerts'])
        self.assertEqual(drop['items'], [])
        self.assertEqual(drop['coverage'][BOARD]['last_good_count'], 50)
        current = snapshot(0, 9)
        self.assertFalse(reconcile(current, drop)['alerts'])

    def test_missing_and_late(self):
        report = snapshot(0, 0, 'empty')
        self.assertIn('late_snapshot', reconcile(report, snapshot(13))['alerts'])
        self.assertEqual(report['coverage'][BOARD]['last_good_at'], ago(13))

    def test_prior_links_expire_without_refresh(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            row = dict(url='https://jobs.lever.co/sample/id', title='SOC')
            save(folder / 'brazil.json', dict(generated_at=ago(47), items=[row]))
            failed = snapshot(0, 0, 'failed')
            rows = recover(folder, failed, {})
            self.assertEqual(rows[0]['last_confirmed'], ago(47))
            self.assertEqual(rows[0]['status'], 'recheck')
            self.assertFalse(recover(folder, snapshot(0), {}))
            self.assertFalse(recover(folder, failed, {'brazil': [row]}))
            save(folder / 'brazil.json', dict(generated_at=STAMP, items=[]))
            save(folder / 'recovery.json', dict(generated_at=STAMP, items=rows))
            self.assertFalse(recover(folder, snapshot(-2, 0, 'failed'), {}))

    def test_retention_and_replay(self):
        prior = rollup({}, snapshot(24 * 32))
        fresh = rollup(prior, snapshot(0))
        self.assertEqual(len(rollup(fresh, snapshot(0))['runs']), 1)

    def test_clock_regression(self):
        with self.assertRaises(ValueError):
            reconcile(snapshot(0), snapshot(-1))
