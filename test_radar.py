import unittest
from radar import scan, item, import_links, collect

job = dict(id='1', text='SOC', hostedUrl='https://jobs.lever.co/test/1', categories={})


class Tests(unittest.TestCase):
    def test_paginate(self):
        pages = iter([[job], []])
        self.assertEqual(len(list(collect('lever','test',lambda _: next(pages)))),1)

    def test_partial(self):
        old = {'history':{'a':{'first_seen':'yesterday'}}}
        result = scan({'lever':['test']}, old, 'today', lambda _: [job])
        self.assertEqual(result['history'],old['history'])
        self.assertEqual(result['items'],[])
        self.assertEqual(result['coverage']['lever/test']['status'],'failed')

    def test_ashby(self):
        self.assertFalse(list(collect('ashby','x',lambda _: {'jobs':[{'isListed':False}]})))

    def test_greenhouse(self):
        with self.assertRaises(ValueError):
            list(collect('greenhouse','x',lambda _: {'jobs':[], 'meta':{'total':1}}))

    def test_links(self):
        row = ['gupy','Security','https://a.gupy.io/job/abc%3D']
        self.assertEqual(len(import_links([row,row,['x','x','https://a.inhire.app/vagas']])),1)

    def test_scheme(self):
        with self.assertRaises(ValueError):
            item('SOC','javascript:alert(1)')

    def test_replay(self):
        def get(url):
            if 'lever.co' in url:
                raise TimeoutError
            return {'jobs':[dict(isListed=True, title='SOC', jobUrl='https://jobs.ashbyhq.com/a/1')]}
        cfg = {'lever':['b'], 'ashby':['a']}
        result = scan(cfg,scan(cfg,{},'first',get),'second',get)
        self.assertEqual(result['items'][0]['first_seen'],'first')
        self.assertEqual(len(result['history']),1)

    def test_circuit_breaker(self):
        from urllib.error import HTTPError
        calls = []

        def denied(url):
            calls.append(url)
            raise HTTPError(url, 403, "Forbidden", {}, None)
        report = scan({'ashby': ['a', 'b', 'c']}, {}, 'today', denied)
        self.assertEqual(len(calls), 2)
        self.assertEqual(report['coverage']['ashby/c']['status'], 'skipped')

    def test_export(self):
        from digest import digest
        state = {}
        role = item('SOC Analyst', 'https://jobs.lever.co/test/1?tracking=x', 'Brazil')
        role['key'] = 'lever/test/1'
        report = dict(items=[role, role], generated_at='2026-12-17T10:00:00+00:00')
        groups, skipped = digest(report, state)
        self.assertEqual(skipped, 0)
        self.assertEqual(len(groups['brazil']), 1)
        self.assertNotIn('?', groups['brazil'][0]['url'])
        report['generated_at'] = '2026-12-18T10:00:00+00:00'
        self.assertEqual(digest(report, state)[0]['brazil'][0]['first_seen'], '2026-12-17')

    def test_untrusted_destination(self):
        from digest import public_url
        self.assertIsNone(public_url(dict(key='lever/test/1', url='https://example.org/job')))

    def test_title_noise(self):
        for title in ['Técnico de Segurança do Trabalho', 'Credit Operations Analyst',
                      'Engenheiro de Segurança do Trabalho', 'Talent Sourcer - Network']:
            self.assertFalse(item(title, 'https://a.test/1')['focus'], title)

    def test_roles(self):
        for title in ['SOC N1', 'Analista de Segurança da Informação', 'CSIRT',
                      'Analista de Infraestrutura', 'Incident Responder', 'IAM Analyst']:
            self.assertTrue(item(title, 'https://a.test/2')['focus'], title)

    def test_page_overlap(self):
        pages = iter([[job], [job, dict(job, id='2')], []])
        urls = []

        def load(url):
            urls.append(url)
            return next(pages)
        self.assertEqual([j[0] for j in collect('lever', 'test', load)], ['1', '2'])
        self.assertTrue(urls[-1].endswith('skip=3'))

    def test_markdown_escape(self):
        from review import label
        self.assertNotIn('](', label('Developer](https://a.test)'))
        self.assertNotIn('<', label('<script>'))

    def test_greenhouse_legacy_link(self):
        from digest import public_url
        row = dict(key='greenhouse/test/123', url='https://boards.greenhouse.io/test/jobs/123')
        self.assertEqual(public_url(row), 'https://job-boards.greenhouse.io/test/jobs/123')


class Importer(unittest.TestCase):
    def test_tracking_parameters_and_bad_rows(self):
        from radar import import_links
        rows = [['a', 'SOC Analyst', 'https://www.linkedin.com/jobs/view/123?trk=abc'],
                ['a', 'SOC Analyst', 'https://www.linkedin.com/jobs/view/123'],
                ['a', 'SOC Analyst', 'https://example.gupy.io/jobs/99?jobBoardSource=x#top'],
                ['a', '', 'https://example.gupy.io/jobs/97'],
                ['a', 'SOC Analyst', 'http://example.gupy.io/jobs/96'],
                ['a', 'SOC Analyst', 'https://example.org/about']]
        self.assertEqual([r['url'] for r in import_links(rows)],
                         ['https://www.linkedin.com/jobs/view/123', 'https://example.gupy.io/jobs/99'])
