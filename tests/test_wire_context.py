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
