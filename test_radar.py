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
