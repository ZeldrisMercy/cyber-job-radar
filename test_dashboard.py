import unittest
from dashboard import overview
from market import snapshot, daily


class Dashboard(unittest.TestCase):
    def setUp(self):
        self.health = dict(generated_at='2026-12-19T06:17:00+00:00', unique=10,
                           review=dict(brazil=1, remote=0), alerts=['ashby/private:empty'],
                           coverage={'ashby/private': {'status': 'empty'},
                                     'lever/acme': {'status': 'ok'},
                                     'lever/private': {'status': 'failed'}})
        row = dict(title='Private listing', board='lever/acme', tier='priority',
                   url='https://jobs.lever.co/acme/example', skills=['SIEM', 'private'],
                   description_used=True, track='defense', reasons=['junior'])
        self.market = snapshot(self.health, dict(brazil=[row], remote=[]))
        self.days = daily({}, self.market)

    def test_only_aggregate_fields(self):
        page = overview(self.health, self.market, self.days)
        for word in ('private', 'acme', 'priority', 'jobs.lever.co'):
            self.assertNotIn(word, page.lower())
        self.assertIn('| SIEM | 1 | 100.0% |', page)
        self.assertIn('| Ashby | 0 / 1 | 1 | 0 |', page)
        self.assertIn('| Lever | 1 / 2 | 0 | 1 |', page)

    def test_mixed_publication_is_rejected(self):
        for change in [dict(generated_at='different'), dict(boards_ok=2), dict(sample=2)]:
            with self.assertRaises(ValueError):
                overview(self.health, dict(self.market, **change), self.days)

    def test_empty_sample_and_history(self):
        self.health['review']['brazil'] = 0
        empty = snapshot(self.health, dict(brazil=[], remote=[]))
        page = overview(self.health, empty, dict(days={}))
        self.assertIn('No observations', page)
        self.assertIn('Daily history is pending', page)

    def test_only_seven_days(self):
        day = next(iter(self.days['days'].values()))
        days = {f'2026-12-{i:02}': day for i in range(1, 10)}
        page = overview(self.health, self.market, dict(days=days))
        self.assertNotIn('2026-12-02', page)
        self.assertIn('2026-12-03', page)
