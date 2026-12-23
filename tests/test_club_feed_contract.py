import unittest
from datetime import datetime, timezone, timedelta
from club_snapshots import build, classify

def report(title, url='https://example.com/a', **extra):
    return dict(dict(title=title,url=url,club='Manchester United',
        source='Example',language='English',kind='transfer',
        date=datetime.now(timezone.utc).isoformat(),
        possible_players=['Roberto Fernandez']), **extra)

class ClubFeedContractTests(unittest.TestCase):
    def test_arrival(self):
        self.assertEqual(classify(report('Man Utd interested in signing Spanish striker'))[0],'arrival')
    def test_departure(self):
        self.assertEqual(classify(report('Bruno Fernandes could leave Manchester United'))[0],'departure')
    def test_pundit(self):
        self.assertEqual(classify(report('Pundit calls for Manchester United to sign Harry Kane')),('unclassified','pundit_suggestion'))
    def test_contract(self):
        self.assertEqual(classify(report('Manchester United offer Bruno Fernandes new contract')),('unclassified','contract'))
    def test_timeline_and_duplicate(self):
        a=report('Manchester United monitoring Roberto Fernandez',player_evidence=['structured_article'])
        b=report('Manchester United tracking Roberto Fernandez','https://other.example/b',source='Other')
        rows=build({'items':[a,a.copy(),b]})['manchester-united']['items']
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['player_candidate'],'Roberto Fernandez')
        self.assertEqual(rows[0]['related_publishers'],2)
        self.assertEqual(rows[0]['related_reports'],2)
    def test_old_report_excluded(self):
        a=report('Manchester United monitoring Roberto Fernandez',date=(datetime.now(timezone.utc)-timedelta(days=8)).isoformat())
        self.assertEqual(build({'items':[a]})['manchester-united']['items'],[])
    def test_shared_article(self):
        a=report('Manchester United monitoring Roberto Fernandez')
        b=dict(a,club='Chelsea')
        feeds=build({'items':[a,b]})
        self.assertEqual(feeds['manchester-united']['items'][0]['related_clubs'],['chelsea'])
        self.assertEqual(feeds['chelsea']['items'][0]['related_clubs'],['manchester-united'])

    def test_complete_week_and_names(self):
        rows=[report('United monitoring João Pedro',f'https://example.com/news/{i}',possible_players=['João Pedro' if i%2 else 'Joao Pedro']) for i in range(145)]
        rows.append(report('Scholes Urges Man Utd to sign Harry Kane',possible_players=['Scholes Urges','Harry Kane']))
        feed=build({'items':rows})['manchester-united']
        self.assertEqual(len(feed['items']),146)
        self.assertEqual({r['player_candidate'] for r in feed['items'] if r['related_reports']==145}.__len__(),1)
        self.assertEqual(next(r for r in feed['items'] if r['player_candidate']=='Harry Kane')['evidence_type'],'opinion')

    def test_move_headline(self):
        self.assertEqual(classify(report('Pochettino driving January Man Utd move to sign 46-cap star'))[0], 'arrival')
    def test_tipped_headline(self):
        self.assertEqual(classify(report('Man Utd tipped to sign Jarrad Branthwaite in January')), ('unclassified','pundit_suggestion'))
    def test_unrelated_move(self):
        self.assertEqual(classify(report('Nottingham Forest move for striker after Man United medical failure'))[0], 'unclassified')

    def test_incidental_historical_club(self):
        a=report('Nottingham Forest move for striker after Man United medical failure')
        feeds=build({'items':[a,dict(a,club='Nottingham Forest')]})
        self.assertEqual(feeds['manchester-united']['items'],[])
        self.assertEqual(len(feeds['nottingham-forest']['items']),1)
    def test_active_club_link_retained(self):
        a=report('Man United monitoring Roberto Fernandez after Man United failed move')
        self.assertEqual(len(build({'items':[a]})['manchester-united']['items']),1)

    def test_structured_mononym(self):
        a=report('Manchester United monitoring midfielder',possible_players=['Éderson'],player_evidence=['structured_article'])
        self.assertEqual(build({'items':[a]})['manchester-united']['items'][0]['player_candidate'],'Éderson')

    def test_registry_and_coverage(self):
        from club_snapshots import update_registry
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        a=report('Manchester United monitoring Roberto Fernandez')
        b=report('Manchester United Make Contact', 'https://example.com/b', possible_players=['Make Contact'])
        with TemporaryDirectory() as folder:
            path=Path(folder)/'registry.json'
            update_registry([a,b],path)
            registry=json.loads(path.read_text())
            self.assertEqual(set(registry),{'roberto fernandez'})
            self.assertIsNone(registry['roberto fernandez']['current_club'])
        coverage=build({'items':[a,b]})['manchester-united']['coverage']
        self.assertEqual(coverage['named_reports'],1)

    def test_explicit_transfer_endpoints(self):
        a=report('Manchester United interested in signing Roberto Fernandez from Chelsea')
        item=build({'items':[a]})['manchester-united']['items'][0]
        self.assertEqual((item['from_club'],item['to_club']),('Chelsea','Manchester United'))
        b=report('Manchester United monitoring Roberto Fernandez')
        item=build({'items':[b]})['manchester-united']['items'][0]
        self.assertIsNone(item['current_club'])
        self.assertIsNone(item['from_club'])

    def test_multiple_interested_clubs(self):
        a=report('Manchester United and Chelsea are monitoring Roberto Fernandez')
        item=build({'items':[a]})['manchester-united']['items'][0]
        self.assertEqual(item['to_clubs'],['Chelsea','Manchester United'])
        self.assertEqual(item['interested_clubs'],item['to_clubs'])
        self.assertIsNone(item['to_club'])
        self.assertIsNone(item['current_club'])

    def test_learning_registry_distinct_publishers(self):
        from club_snapshots import update_registry
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        a=report('Manchester United monitoring Roberto Fernandez',player_evidence=['structured_article'])
        b=dict(a,url='https://www.example.com/b')
        c=dict(a,url='https://other.example/c')
        with TemporaryDirectory() as folder:
            path=Path(folder)/'registry.json'
            update_registry([a,b],path)
            self.assertEqual(json.loads(path.read_text())['roberto fernandez']['learning_status'],'provisional')
            update_registry([c],path)
            entry=json.loads(path.read_text())['roberto fernandez']
            self.assertEqual(entry['learning_status'],'corroborated')
            self.assertEqual(entry['identity_status'],'unverified')

    def test_description_membership(self):
        from club_snapshots import description_membership
        row={'snippet':'Gary Neville has praised Leeds United defender Tarik Muharemovic and joked about a move to Manchester United.'}
        self.assertEqual(description_membership(row,'Tarik Muharemovic'),'Leeds United')
        self.assertIsNone(description_membership(row,'Gary Neville'))
        self.assertIsNone(description_membership({'snippet':'Chelsea and Leeds United are monitoring Tarik Muharemovic'},'Tarik Muharemovic'))

    def test_learned_membership_conflicts_and_age(self):
        from club_snapshots import learned_membership
        entry={'membership_claims':{'a.example':{'club':'Fulham','date':'2026-12-20T00:00:00+00:00','url':'https://a.example/1'},'b.example':{'club':'Fulham','date':'2026-12-21T00:00:00+00:00','url':'https://b.example/1'}}}
        self.assertEqual(learned_membership(entry,'2026-12-23T00:00:00+00:00')['club'],'Fulham')
        self.assertIsNone(learned_membership(entry,'2027-03-01T00:00:00+00:00'))
        self.assertIsNone(learned_membership(entry,'2026-12-19T00:00:00+00:00'))
        entry['membership_claims']['b.example']['club']='Everton'
        self.assertIsNone(learned_membership(entry,'2026-12-23T00:00:00+00:00'))

    def test_invalid_identity(self):
        from club_snapshots import invalid_identity
        self.assertTrue(invalid_identity('Stade Rennais'))
        self.assertEqual(invalid_identity('Addio De Bruyne'),'headline_fragment')
        self.assertIsNone(invalid_identity('Harry Kane'))


class SeedIdentityTests(unittest.TestCase):
    def test_seed_context(self):
        from club_snapshots import seed_player
        self.assertEqual(seed_player({'title':'Man Utd Make Contact to Sign Igor Thiago Instead of Ollie Watkins in January'}),'Igor Thiago')
        self.assertEqual(seed_player({'title':'Man Utd receive transfer response','url':'https://example.com/eder-militao'}),'Éder Militão')
        self.assertEqual(seed_player({'title':'Dutch striker responds','snippet':'Thom van Bergen intends to stay at Groningen'}),'Thom van Bergen')
        self.assertEqual(seed_player({'title':'Ivan Toney and Ollie Watkins'}),'')
