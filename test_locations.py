import unittest
from radar import scan
from ranking import classify


class AdditionalLocations(unittest.TestCase):
    def test_ashby_secondary_remote(self):
        job = dict(isListed=True, title='SOC Analyst', jobUrl='https://jobs.ashbyhq.com/demo/1',
                   location='Dublin', isRemote=True, secondaryLocations=[None, {'location':'Brazil'}])
        row = scan({'ashby':['demo']},{},'now',lambda _:dict(jobs=[job]))['items'][0]
        self.assertEqual(row['region'],'brazil')
        self.assertEqual(row['tier'],'priority')

    def test_lever_multi_location_without_assuming_remote(self):
        job = dict(id=1,text='SOC Analyst',hostedUrl='https://jobs.lever.co/demo/1',
                   categories={'location':'US Remote','allLocations':['US Remote','São Paulo']})
        pages=iter([[job],[]])
        row=scan({'lever':['demo']},{},'now',lambda _:next(pages))['items'][0]
        self.assertEqual(row['region'],'brazil')
        self.assertEqual(row['tier'],'review')
        self.assertFalse(row['remote_hint'])

    def test_explicit_restriction_wins(self):
        row=classify('SOC Analyst','US Remote | Brazil','Must reside in the US', 'remote')
        self.assertEqual(row['tier'],'hold')

    def test_remote_scope_and_location(self):
        self.assertEqual(classify('SOC Analyst','Toronto | Brazil Remote')['tier'],'priority')
        self.assertEqual(classify('SOC Analyst','Remote | Belo Horizonte')['tier'],'priority')
        self.assertFalse(classify('SOC Analyst','Remote | Belo Horizonte')['remote_hint'])
        self.assertEqual(classify('SOC Analyst','Brazil Remote','Residência obrigatória em São Paulo')['tier'],'hold')
