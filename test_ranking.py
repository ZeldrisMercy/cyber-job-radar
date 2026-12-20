import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from digest import digest
from market import daily, snapshot
from radar import scan, item
from ranking import classify, CONFIG
from review import render


class Classification(unittest.TestCase):
    def test_soc_and_service_desk(self):
        self.assertEqual(classify('SOC N1', 'Brazil Remote')['tier'], 'priority')
        for t in ['Suporte N1', 'NOC Analyst', 'Service Desk', 'M365 Analyst']:
            self.assertEqual(classify(t)['tier'], 'hold')

    def test_greenhouse_double_escaped_description(self):
        # Greenhouse escapes the stored HTML again, so inner entities need a second pass.
        text = ('&lt;p&gt;MITRE ATT&amp;amp;CK, incident&amp;nbsp;response, '
                'ingl&amp;ecirc;s avan&amp;ccedil;ado&lt;/p&gt;')
        expected = {'MITRE ATT&CK', 'Incident response', 'English'}
        self.assertEqual(set(classify('SOC Analyst', 'Brazil Remote', text)['skills']), expected)
        plain = 'MITRE ATT&CK, incident response, inglês avançado'
        self.assertEqual(set(classify('SOC Analyst', 'Brazil Remote', plain)['skills']), expected)

    def test_numbered_senior_levels(self):
        for title in ['SOC Analyst III', 'SOC Analyst L3', 'SOC Analyst Tier 3', 'Analista SOC N3',
                      'Analista de Segurança Nível 3', 'Security Engineer IV']:
            role = classify(title, 'Brazil Remote')
            self.assertEqual(role['tier'], 'review', title)
            self.assertIn('senior', role['reasons'])
        for title in ['SOC Analyst I', 'SOC L1', 'SOC Analyst L2', 'Analista SOC N2']:
            self.assertNotIn('senior', classify(title, 'Brazil Remote')['reasons'], title)

    def test_dotted_country_abbreviation(self):
        for text in ['U.S. only', 'US only', 'Must be based in the U.S.', 'Must reside in the US']:
            self.assertEqual(classify('SOC Analyst', 'Remote - Brazil', text)['tier'], 'hold', text)

    def test_geography(self):
        self.assertEqual(classify('SOC Analyst', 'Remote', 'Must be located in São Paulo, Brazil')['tier'], 'hold')
        self.assertEqual(classify('SOC Analyst', 'Remote US only')['tier'], 'hold')
        self.assertEqual(classify('SOC Analyst', 'Contagem')['tier'], 'priority')
        self.assertEqual(classify('SOC Analyst', 'Remote')['region'], 'remote')
        self.assertEqual(classify('SOC Analyst', 'London')['tier'], 'review')

    def test_senior_ceiling(self):
        role = classify('Senior SOC Analyst', 'Brazil Remote', 'Security+ Linux SIEM')
        self.assertEqual(role['tier'], 'review')
        self.assertIn('senior', role['reasons'])

    def test_configurable(self):
        self.assertEqual(classify('SOC Analyst', weights=dict(CONFIG['weights'], defense=42))['score'], 42)

    def test_specialized_support(self):
        role = classify('Analista de Infraestrutura N2', 'Belo Horizonte',
                        'Linux e VPN, firewall e experiência com suporte técnico. Inglês avançado.')
        self.assertEqual(role['track'], 'infra_security')
        self.assertEqual(role['tier'], 'priority')
        self.assertIn('support_path', role['reasons'])

    def test_free_text_never_exported(self):
        def get(url):
            return dict(jobs=[dict(isListed=True, title='SOC Analyst', location='Brasil', isRemote=True,
                                   descriptionPlain='private@example.org Linux, Linux, SIEM',
                                   jobUrl='https://jobs.ashbyhq.com/x/1')])
        data = scan({'ashby': ['x']}, {}, '2026-12-18T12:00:00+00:00', get)
        self.assertNotIn('@', json.dumps(data))
        groups, _ = digest(data, {})
        market = snapshot(dict(data, alerts=[]), groups)
        self.assertEqual(market['skills']['Linux'], 1)
        self.assertEqual(market['sample'], 1)
        self.assertEqual(market['with_description'], 1)
        self.assertNotIn('private', json.dumps(market))
        day = daily({}, market)
        self.assertEqual(daily(day, dict(market, boards_ok=0)), day)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, value in dict(groups, health=data, market=market).items():
                (folder / f'{name}.json').write_text(json.dumps(value if name in ('market', 'health') else dict(items=value)))
            render(folder)
            self.assertIn('### Priority', (folder / 'README.md').read_text())

    def test_greenhouse_overflow(self):
        def get(url):
            if '?' in url:
                raise ValueError('oversize')
            return {'jobs': [dict(title='Security Analyst', id=1, location={'name':'Brazil'},
                                  absolute_url='https://boards.greenhouse.io/test/jobs/1')], 'meta':{'total':1}}
        data = scan({'greenhouse':['test']}, {}, 'now', get)
        self.assertFalse(data['items'][0]['description_used'])

    def test_lever_requirements(self):
        def get(url):
            return [] if 'skip=1' in url else [dict(text='Cyber Analyst', id=1,
                hostedUrl='https://jobs.lever.co/test/1', categories={'location':'Brasil'},
                workplaceType='remote', lists=[dict(content='&lt;li&gt;Security+ and SIEM&lt;/li&gt;')])]
        role = scan({'lever':['test']}, {}, 'now', get)['items'][0]
        self.assertIn('Security+', role['skills'])
        self.assertIn('brazil_remote', role['reasons'])

    def test_remote_is_not_worldwide(self):
        self.assertEqual(classify('Junior SOC Analyst', 'remote', 'SIEM Linux')['tier'], 'review')

    def test_no_duplicate_or_unknown_boards(self):
        for cfg in ({'bad': ['x']}, {'lever': ['x', 'x']}, {'ashby': ['../a']}, {}):
            with self.assertRaises(ValueError):
                scan(cfg, {}, 'now', lambda _: self.fail('unexpected request'))

    def test_leadership_and_location(self):
        for title in ['Chief Security Engineer', 'Master DevOps', 'Arquiteto de Infraestrutura']:
            role = classify(title, 'Brazil Remote', 'Linux Security+')
            self.assertIn('senior', role['reasons'])
            self.assertEqual(role['tier'], 'review')
        self.assertEqual(classify('SOC L1', 'São Paulo')['tier'], 'review')
        self.assertEqual(classify('SOC L1', 'LATAM Remote')['tier'], 'priority')
        self.assertEqual(classify('SOC L1 Global', 'London Remote')['tier'], 'review')
        self.assertFalse(item('Analista de Redes Sociais', 'https://a.test/3')['focus'])

    def test_noc_vs_soc(self):
        self.assertEqual(classify('Network Operations Engineer', 'Brazil Remote')['tier'], 'hold')
        self.assertEqual(classify('Network Security Engineer', 'Brazil Remote', 'Linux')['tier'], 'priority')
