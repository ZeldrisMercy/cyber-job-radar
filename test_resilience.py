from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from unittest import TestCase
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import radar
from recovery import due


class Resilience(TestCase):
    @patch('radar.time.sleep')
    def test_transient_empty(self, sleep):
        jobs = iter([dict(jobs=[]), dict(jobs=[dict(isListed=True, title='SOC L1',
                     jobUrl='https://jobs.ashbyhq.com/a/1')])])
        data = radar.scan({'ashby':['a']}, {}, 'now', lambda url: next(jobs))
        self.assertEqual(data['coverage']['ashby/a']['status'], 'ok')
        sleep.assert_called_once()

    @patch('radar.time.sleep')
    def test_empty_does_not_trigger_fleet_rescan(self, sleep):
        previous = radar.scan({'ashby':['a']}, {}, '2026-12-19T01:00:00+00:00',
                              lambda url: dict(jobs=[]))
        self.assertEqual(previous['coverage']['ashby/a']['status'], 'empty')
        self.assertFalse(due(previous, '2026-12-19T04:00:00+00:00'))
        self.assertTrue(due(previous, '2026-12-19T08:00:00+00:00'))

    @patch('radar.time.sleep')
    @patch('radar.build_opener')
    def test_recover_invalid_json(self, opener, sleep):
        reader = opener.return_value.open.return_value.__enter__.return_value
        reader.read.side_effect = [b'{"jobs":', b'{"jobs":[]}']
        self.assertEqual(radar.fetch('https://example.org'), {'jobs': []})
        sleep.assert_called_once()

    @patch('radar.build_opener')
    def test_wait_outside_budget(self, opener):
        opener.return_value.open.side_effect = HTTPError('https://example.org',429,'limit',
                                                        {'Retry-After': '300'},None)
        with self.assertRaises(HTTPError):
            radar.fetch('https://example.org')
        opener.return_value.open.assert_called_once()
        value = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=15))
        self.assertTrue(1 <= radar.retry_delay(value) <= 15)

    def test_public_boundary(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from public_summary import export, PUBLIC
        from digest import save
        from recovery import read
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            market = dict.fromkeys(PUBLIC, 1)
            save(folder / 'market.json', dict(market, examples=['https://example.org'], secret=True))
            save(folder / 'daily.json', {})
            save(folder / 'cohorts.json', {})
            export(folder)
            self.assertEqual(read(folder, 'market', {}), market)
            save(folder / 'daily.json', {'url': 'https://example.org'})
            with self.assertRaises(ValueError):
                export(folder)
