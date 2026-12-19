from unittest import TestCase
from radar import scan
from recovery import reconcile, due
from lifecycle import transitions
from digest import digest

NOW = '2026-12-19T10:00:00+00:00'
OLD = '2026-12-19T06:00:00+00:00'


class ListingIsolation(TestCase):
    def check_partial(self, provider, get):
        board = provider + '/a'
        data = scan({provider:['a']}, {}, NOW, get)
        old = dict(generated_at=OLD, coverage={board:dict(status='ok',count=50)})
        alerts = reconcile(data,old)['alerts']
        health = data['coverage'][board]
        self.assertEqual(health['status'],'partial')
        self.assertEqual(health['rejected'],1)
        self.assertEqual(health['last_good_count'],50)
        self.assertEqual(health['last_good_at'],OLD)
        self.assertEqual(alerts,[board + ':partial'])
        self.assertTrue(due(data, NOW))
        self.assertEqual(len(data['history']),2)
        self.assertEqual(len(digest(data,{})[0]['brazil']),2)
        old = dict(generated_at=OLD,records={'old':dict(board=board)})
        state = transitions(old,{},set(),data['coverage'],NOW,set())
        self.assertFalse(state['events'])
        self.assertNotIn('missing_since',state['records']['old'])

    def test_ashby_bad_title(self):
        job = dict(isListed=True,title='SOC',location='Brasil',jobUrl='https://jobs.ashbyhq.com/a/1')
        self.check_partial('ashby',lambda _:dict(jobs=[
            job,dict(job,title=None),dict(job,isListed=False),dict(job,jobUrl='https://jobs.ashbyhq.com/a/2')]))

    def test_greenhouse_missing_id(self):
        job = dict(id=1,title='SOC',location={'name':'Brasil'},absolute_url='https://boards.greenhouse.io/a/jobs/1')
        self.check_partial('greenhouse',lambda _:dict(jobs=[job,{},dict(job,id=2,absolute_url='https://boards.greenhouse.io/a/jobs/2')],meta=dict(total=3)))

    def test_lever_invalid_scheme_and_next_page(self):
        job = dict(id=1,text='SOC',categories={'location':'Brasil'},hostedUrl='https://jobs.lever.co/a/1')
        pages = iter([[job,dict(job,id=2,hostedUrl='http://example.org')],
                      [dict(job,id=3,hostedUrl='https://jobs.lever.co/a/3')],[]])
        self.check_partial('lever',lambda _:next(pages))

    def test_invalid_is_not_empty(self):
        for jobs in ([None],{},[{'isListed':'false'}]):
            data=scan({'ashby':['a']},{},NOW,lambda _:dict(jobs=jobs))
            self.assertEqual(data['coverage']['ashby/a']['status'],'failed')
            self.assertEqual(data['history'],{})

    def test_page_error_discards_tentative_rows(self):
        job = dict(id=1,text='SOC',hostedUrl='https://jobs.lever.co/a/1')
        pages=iter([[job,None],{}])
        data=scan({'lever':['a']},{},NOW,lambda _:next(pages))
        self.assertEqual(data['coverage']['lever/a']['status'],'failed')
        self.assertFalse(data['items'])
        self.assertFalse(data['history'])
