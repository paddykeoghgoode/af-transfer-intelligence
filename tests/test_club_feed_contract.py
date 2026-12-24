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


class TransferDataQualityTests(unittest.TestCase):
    def test_expanded_classification(self):
        self.assertEqual(classify(report('Liverpool, Man Utd want Arsenal star as Arteta reaches verdict'))[0],'arrival')
        self.assertEqual(classify(report('Pochettino wants Man United to sign Darwin Núñez'))[0],'arrival')
        self.assertEqual(classify(report('Man Utd eye move to sign £33m defender'))[0],'arrival')
        self.assertEqual(classify(report('He Wants to Join: Man Utd Ready to Sign Ivan Toney'))[0],'arrival')
        self.assertEqual(classify(report('Manchester United line up surprise January move for Darwin Nunez'))[0],'arrival')
        self.assertEqual(classify(report('Liverpool, Man Utd among suitors for £50m Arsenal star'))[0],'arrival')
        self.assertEqual(classify(report('Manchester City compete with Manchester United, Tottenham in Morgan Gibbs-White race'))[0],'unclassified')
        self.assertEqual(classify(report('Roma enquire about Man Utd winger Patrick Dorgu'))[0],'departure')
        self.assertEqual(classify(report('AC Milan and Marseille want to sign wantaway Man Utd ace'))[0],'departure')
        self.assertEqual(classify(report('Man Utd put SIX stars signed for £193m up for sale in January'))[0],'departure')

    def test_ambiguous_intent_not_arrival(self):
        self.assertEqual(classify(report('Man Utd want to improve results'))[0],'unclassified')
        self.assertEqual(classify(report('Man Utd ready for Boxing Day'))[0],'unclassified')

    def test_non_players_and_authors_excluded(self):
        from club_snapshots import invalid_identity, player_name
        self.assertTrue(invalid_identity('Potential Starting'))
        self.assertTrue(invalid_identity('Sir Jim Ratcliffe'))
        self.assertTrue(invalid_identity('Ian Wright'))
        row=report('Mercato Stade Rennais',author='Jules Sessiwèdé',possible_players=['Jules Sessiwèdé'],player_evidence=['structured_article'])
        self.assertEqual(player_name(row),'')

    def test_html_unescaped_and_official_fpl_precedes_wiki(self):
        now=datetime.now(timezone.utc).isoformat()
        row=report('Chido Obi &#8211; &#8216;Exclusive&#8217;',possible_players=['Chido Obi'])
        registry={
            'chido obi':{
                'identity_status':'verified',
                'display_name':'Chido Obi',
                'candidate_key':'chido obi',
                'authoritative_identities':{
                    'fpl:2026-27:441':{
                        'player_id':'fpl:2026-27:441',
                        'name':'Chido Obi',
                        'aliases':['Chido Obi','Obi'],
                        'current_club':'Man Utd',
                        'source':'official_fpl',
                        'observed_at':now,
                    }
                },
                'wiki_memberships':{
                    'Willem II (football club)':{
                        'source':'https://en.wikipedia.org/wiki/Willem_II_%28football_club%29',
                        'observed_at':now,
                        'position':'FW',
                    }
                },
            }
        }
        item=build({'items':[row]},registry)['manchester-united']['items'][0]
        self.assertEqual(item['title'],'Chido Obi – ‘Exclusive’')
        self.assertEqual(item['player_current_club'],'Man Utd')
        self.assertEqual(item['player_metadata_source'],'official_fpl')

    def test_archive_player_index_includes_official_and_excludes_author(self):
        from club_snapshots import publish_history_indexes
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        rows=[
            report('Author row','https://example.com/1',author='Jules Sessiwèdé',possible_players=['Jules Sessiwèdé'],player_evidence=['structured_article']),
            report('Official row','https://example.com/2',possible_players=['Jean-Philippe Mateta'],player_evidence=['official_roster_article']),
            report('Role row','https://example.com/3',possible_players=['Darwin Núñez'],player_evidence=['article_role']),
        ]
        with TemporaryDirectory() as tmp:
            dest=Path(tmp)
            publish_history_indexes(rows,dest)
            index=json.loads((dest/'index.json').read_text())
            names={v['name'] for v in index['players'].values()}
            self.assertEqual(names,{'Jean-Philippe Mateta'})


class ClubAliasTests(unittest.TestCase):
    def test_international_aliases(self):
        from club_snapshots import club_headline_aliases
        for name,alias in [('Paris Saint-Germain','paris sg'),('Internazionale','inter milan'),('Atlético Madrid','atletico'),('Tottenham Hotspur','spurs'),('Man United','man utd')]:
            self.assertIn(alias,club_headline_aliases(name))
