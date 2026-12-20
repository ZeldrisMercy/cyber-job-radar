from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import digest
import intelligence
import lifecycle
from radar import item
from review import render
from coverage_report import search_plan, SECURITY_WATCH

BOARD = 'lever/acme'
START = datetime(2026, 12, 18, tzinfo=timezone.utc)


def stamp(hours):
    return (START + timedelta(hours=hours)).isoformat()


def vacancy(key='1', board=BOARD, title='SOC Analyst I', description='Linux SIEM VPN'):
    host = 'jobs.lever.co' if board.startswith('lever/') else 'jobs.ashbyhq.com'
    url = f"https://{host}/{board.split('/')[1]}/{key}"
    return dict(item(title, url, 'Brazil Remote', description), key=board + '/' + key)


def run(previous, jobs, hours, status='ok', known=()):
    current = {}
    digest.digest(dict(items=jobs, generated_at=stamp(hours)), {}, current)
    return lifecycle.transitions(previous, current, {lifecycle.digest_key(j['key']) for j in jobs},
                                 {BOARD: dict(status=status)}, stamp(hours), known)


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.first = run({}, [vacancy()], 0)

    def test_no_false_launch_spike_and_replay(self):
        self.assertEqual(self.first['events'], [])
        second = run(self.first, [vacancy(), vacancy('2')], 8)
        self.assertEqual([e['kind'] for e in second['events']], ['first_observed'])
        self.assertEqual(second, run(second, [vacancy(), vacancy('2')], 8))
        journal = lifecycle.changes(second, {})
        self.assertEqual(lifecycle.changes(second, journal), journal)
        self.assertFalse(lifecycle.changes(run(second, [vacancy(), vacancy('2')], 45), journal)['items'])

    def test_quarantine_and_timing(self):
        for status in ('failed', 'skipped', 'empty', 'drop'):
            bad = run(self.first, [], 2, status)
            self.assertEqual(bad['records'], self.first['records'])
            self.assertFalse(bad['events'])
        missing = run(self.first, [], 8)
        self.assertEqual(missing['events'][0]['kind'], 'missing')
        self.assertFalse(run(missing, [], 31)['events'])
        self.assertFalse(run(missing, [], 32, 'failed')['events'])
        gone = run(missing, [], 32)
        self.assertEqual(gone['events'][0]['kind'], 'likely_unlisted')
        self.assertFalse(run(gone, [], 50)['events'])
        self.assertEqual(run(gone, [vacancy()], 50)['events'][0]['kind'], 'reappeared')
        self.assertFalse(run(gone, [], 800)['records'])

    def test_filter_change_is_not_a_closure(self):
        self.assertFalse(run(self.first, [vacancy(title='Account Executive')], 8)['events'])
        self.assertFalse(run(self.first, [vacancy(), vacancy('2')], 8,
                             known={lifecycle.digest_key(BOARD + '/2')})['events'])

    def test_repost_requires_unique_predecessor_and_location(self):
        second = run(self.first, [vacancy('2')], 8)
        self.assertEqual(second['events'][-1]['kind'], 'possible_repost')
        ambiguous = run(self.first, [vacancy('2'), vacancy('3')], 8)
        self.assertNotIn('possible_repost', [e['kind'] for e in ambiguous['events']])
        moved = run(self.first, [dict(vacancy('2'), location='Contagem')], 8)
        self.assertEqual(moved['events'][-1]['kind'], 'first_observed')

    def test_mentions_require_descriptions(self):
        change = run(self.first, [vacancy(description='Linux SIEM Python')], 8)
        event = change['events'][0]
        self.assertEqual(event['added'], ['Python'])
        self.assertEqual(event['removed'], ['Networking'])
        blank = run(self.first, [vacancy(description='')], 8)
        self.assertFalse(blank['events'])


class Signals(unittest.TestCase):
    def test_only_reviewed_hosts(self):
        body = ('https://jobs.ashbyhq.com/demo/1?email=private@example.org '
                'https://jobs.lever.co.evil.test/acme/1 https://boards.greenhouse.io/embed/ '
                'https://jobs.lever.co/acme/123 https://jobs.lever.co/abc@example.org/')
        report = dict(coverage={BOARD: {}}, items=[vacancy(description=body)], generated_at=stamp(0))
        self.assertEqual(intelligence.discover(report)['candidates'], {'ashby/demo': 1})
        self.assertNotIn('@', json.dumps(report))

    def test_similar_is_not_identical(self):
        jobs = [vacancy(), vacancy('2', 'ashby/b', description='Linux SIEM VPN Python')]
        groups, _ = digest.digest(dict(items=jobs, generated_at=stamp(0)), {})
        result = intelligence.clusters(groups, {}, stamp(0))
        self.assertFalse(result['identical_text'])
        self.assertEqual(result['compare'][0]['only_second'], ['Python'])
        self.assertEqual(len(groups['brazil']), 2)

    def test_full_digest_and_review(self):
        text = ' '.join(f'word{i}' for i in range(100))
        jobs = [vacancy(description=text), vacancy('2', 'ashby/b', description=text)]
        health = {b: dict(status='ok', count=1) for b in (BOARD, 'ashby/b')}
        health['lever/offline'] = dict(status='failed')
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'public-data'
            folder.mkdir()
            report = dict(generated_at=stamp(0), coverage=health, items=jobs)
            (folder.parent / 'feed.json').write_text(json.dumps(report))
            def local(path):
                return folder.parent / path if path in ('feed.json', 'public-data') else Path(path)
            with patch.object(digest, 'Path', local):
                digest.main()
            render(folder)
            view = (folder / 'README.md').read_text()
            self.assertIn('<summary>1 additional', view)
            for job in jobs:
                self.assertIn(job['url'], view)
            sources = json.loads((folder / 'sources.json').read_text())['boards']
            self.assertEqual(sources[BOARD]['junior'], 1)
            self.assertNotIn('priority', sources['lever/offline'])
            for path in folder.glob('*.json'):
                self.assertNotIn('word1', path.read_text())
                self.assertNotIn('copy_hash', path.read_text())

    def test_web_watch_is_additive(self):
        directory = json.loads(Path('web_sources.json').read_text())
        for day in range(10):
            plan = search_plan(directory, stamp(day*24))
            hosts = sum(plan['targets'].values(), []) + plan['security_watch']
            self.assertEqual(len(hosts), len(set(hosts)))
            self.assertTrue(set(SECURITY_WATCH) <= set(hosts))


class EscapedReferences(unittest.TestCase):
    def test_greenhouse_escaped_links(self):
        from intelligence import references
        self.assertEqual(references('&lt;a href=&quot;https://jobs.lever.co/acme&quot;&gt;x&lt;/a&gt;'),
                         ['lever/acme'])
