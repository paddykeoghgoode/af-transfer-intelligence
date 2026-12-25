import io
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import collect
from club_snapshots import build
from wiki_roster import LEAGUES


class WireContext(unittest.TestCase):
    def test_club_feed_and_byline(self):
        feed = next(f for f in collect.FEEDS if f[2].endswith('/teams/manchester-united/rss.xml'))
        rss = f"""<rss><channel><item><title>Reds in talks to sign Kaio Jorge</title>
            <author>Test Reporter</author><link>https://example.org/stories/transfer</link>
            <pubDate>{collect.NOW.isoformat()}</pubDate>
            <description><![CDATA[<p>A bid is being discussed but the clubs have yet to agree a fee.</p>]]></description>
            </item></channel></rss>"""
        with patch('collect.urllib.request.urlopen', return_value=io.BytesIO(rss.encode())):
            rows, _ = collect.fetch(feed)
        self.assertEqual(len(rows), 1)
        rows[0]['possible_players'] = ['Kaio Jorge']
        claim = {'source': 'https://en.wikipedia.org/wiki/Cruzeiro_Esporte_Clube',
                 'position': 'FW', 'observed_at': collect.NOW.isoformat()}
        self.assertIn('Cruzeiro Esporte Clube', LEAGUES['Brazilian clubs'])
        registry = {'kaio jorge': {'wiki_memberships': {'Cruzeiro Esporte Clube': claim}}}
        def report():
            return build({'items': rows}, registry)['manchester-united']['items'][0]
        card = report()
        self.assertEqual(card['author'], 'Test Reporter')
        self.assertEqual(card['player_current_club'], 'Cruzeiro Esporte Clube')
        self.assertTrue(card['snippet'].startswith('A bid'))
        registry['kaio jorge']['wiki_memberships']['Another club'] = claim
        self.assertNotIn('player_current_club', report())

    def test_excerpt(self):
        def excerpt(text):
            return collect.feed_excerpt(ET.fromstring(f'<entry><summary>{text}</summary></entry>'), 'Headline')
        self.assertEqual(excerpt('Headline'), '')
        self.assertLessEqual(len(excerpt('word ' * 80)), 200)
        self.assertFalse(excerpt('Follow this external link to see the full story https://example.org'))

    def test_fragment_and_directions(self):
        from club_snapshots import player_name, classify
        self.assertFalse(player_name({'title':'Man Utd Open Talks','possible_players':['Open Talks']}))
        for title, expected in [('Man Utd open talks to sign a striker','arrival'),
                                ('Manchester United willing to sell striker','departure'),
                                ('Arsenal open talks to sign Man Utd target','unclassified')]:
            self.assertEqual(classify({'club':'Manchester United','title':title})[0],expected)

    def test_unique_official_alias(self):
        row = dict(kind='transfer',title='Man Utd interested in Bruno Fernandes',source='Example',
                   language='English',url='https://example.org/transfer',club='Manchester United',
                   date=collect.NOW.isoformat(),possible_players=['Bruno Fernandes'])
        registry={}
        def card():
            return build({'items':[row]},registry)['manchester-united']['items'][0]
        for i in [1,2]:
            pid=f'fpl:2026-27:{i}'
            identity=dict(source='official_fpl',player_id=pid,aliases=['Bruno Fernandes'],
                          observed_at=collect.NOW.isoformat(),current_club='Man Utd',position='Midfielder')
            registry[str(i)]={'authoritative_identities':{pid:identity},'identity_status':'verified'}
            if i==1:
                self.assertEqual(card()['player_current_club'],'Man Utd')
            else:
                self.assertNotIn('player_current_club',card())

    def test_squad_label_requires_exact_full_link(self):
        row = dict(kind='transfer',title='Man Utd interested in Gleison Bremer',source='Example',
                   language='English',url='https://example.org/transfer',club='Manchester United',
                   date=collect.NOW.isoformat(),possible_players=['Gleison Bremer'])
        claim = dict(source='https://en.wikipedia.org/wiki/Juventus_FC',observed_at=collect.NOW.isoformat(),
                     position='DF',player_source_url='https://en.wikipedia.org/wiki/Gleison_Bremer')
        memberships={'Juventus FC':claim}
        def card():
            registry={'bremer':{'wiki_memberships':memberships}}
            return build({'items':[row]},registry)['manchester-united']['items'][0]
        self.assertEqual(card()['player_current_club'],'Juventus FC')
        memberships['Other']=claim
        self.assertNotIn('player_current_club',card())
        del memberships['Other']
        claim['player_source_url']+='?redlink=1'
        self.assertNotIn('player_current_club',card())

class FeedQuality(unittest.TestCase):
    def test_quality(self):
        from club_snapshots import player_name, incidental_club, classify, transfer_relationship
        for bad in ['Under His','Ex-Aston Villa','He Already','Roberto De Zerbi','Most Likely']:
            self.assertFalse(player_name({'title':bad,'possible_players':[bad]}))
        self.assertTrue(incidental_club({'title':'Ranking Arsenal’s 10 best January transfer deals'}))
        self.assertEqual(classify({'title':'Sven Botman considering Newcastle exit','club':'Newcastle United'})[0],'departure')
        route=transfer_relationship({'title':'Arsenal in talks to sign John Smith from Everton','club':'Arsenal'},{'player_name':'John Smith','direction':'unclassified'})
        self.assertEqual((route['from_club'],route['to_club']),('Everton','Arsenal'))

    def test_names_and_copies(self):
        from datetime import datetime,timezone
        now=datetime.now(timezone.utc).isoformat()
        registry={'jose dias':{'display_name':'José Dias','wiki_memberships':{'Arsenal':{'source':'wiki','observed_at':now}}}}
        base=dict(club='Chelsea',kind='transfer',language='English',date=now,title='Chelsea in talks to sign Jose Dias from Arsenal this summer',
                  snippet_type='publisher_description',snippet='This is an example of a long matching publisher excerpt. '*3)
        rows=[dict(base,source=s,url='https://'+s+'/test') for s in ['a.test','b.test']]
        cards=build(dict(items=rows),registry)['chelsea']['items']
        self.assertEqual(len(cards),1)
        self.assertEqual(cards[0]['player_candidate'],'José Dias')
        self.assertEqual(len(cards[0]['matching_copies']),1)
        registry['jose dias']['identity_status']='ambiguous'
        rows[1]['snippet']+='A separate update.'
        cards=build(dict(items=rows),registry)['chelsea']['items']
        self.assertEqual(len(cards),2)
        self.assertFalse(cards[0].get('player_candidate'))

    def test_bare_html_attributes(self):
        from article_extract import extract
        page='<meta name="description" content><article class itemtype><a href>More</a><h1>Sven Botman considering exit</h1><a href="/profile/botman">Sven Botman</a></article>'
        self.assertEqual(extract(page)['player'],'Sven Botman')

    def test_index_preserves_all_exact_aliases(self):
        import re
        from article_enrich import name_index, matching_names
        names=["joao pedro","pedro neto","gibbs-white","o'neill","joao","o'neil","net","van de ven"]
        index=name_index(names)
        for text in ["joao pedro neto and gibbs-white","o'neill to join van de ven","gibbs-whitehall joaox","joao pedro and joao pedro"]:
            expected={k for k in names if re.search(r'(?<!\w)'+re.escape(k)+r'(?!\w)',text)}
            self.assertEqual(set(matching_names(index,text)),expected)

class PortraitTests(unittest.TestCase):
    def test_squad_checks(self):
        from club_snapshots import verified_portrait
        from datetime import datetime,timezone,timedelta
        now=datetime.now(timezone.utc)
        entry=dict(identity_status='verified',authoritative_identities={'official:1':{}},
                   portrait_claim=dict(id='wikidata:Q777',club='Chelsea',date=now.isoformat()))
        row=dict(player_id='official:1',player_metadata_source='official_fpl',player_current_club='Chelsea')
        self.assertEqual(verified_portrait(row,entry,now),'wikidata:Q777')
        self.assertIsNone(verified_portrait(dict(row,player_current_club='Arsenal'),entry,now))
        self.assertIsNone(verified_portrait(dict(row,player_id='official:2'),entry,now))
        self.assertIsNone(verified_portrait(row,entry,now+timedelta(days=8)))

    def test_priority(self):
        from player_photos import priorities
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory(dir='.') as folder:
            Path(folder,'club.json').write_text('{"items":[{"portrait_id":"wikidata:Q4","player_id":"official:2"},{"player_id":"wikidata:Q5"},{}]}')
            self.assertEqual(priorities(Path(folder)),{'Q4','Q5'})
