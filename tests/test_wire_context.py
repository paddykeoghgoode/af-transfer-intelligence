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

    def test_live_feed_audit(self):
        # Pre-merge diagnostic. Keep live requests out of the final unit suite.
        feeds = [('Candidate', 'English','https://'+domain+'/feed/') for domain in [
            'therepublikofmancunia.com','redmancunian.com','manchesterunitedlatestnews.com',
            'thefaithfulmufc.com','theprideoflondon.com','thepeoplesperson.com','thetratalk.com',
            'footballwhispers.com','www.footballtransfertavern.com','anfieldindex.com',
            'www.empireofthekop.com','www.footballfancast.com','talksport.com/football',
            'www.football-espana.net','www.football365.com/news','www.football.london',
            'www.footballtransfernews.net','www.footballblog.co.uk','theuniteddevils.co.uk',
            'thetopflight.com','reddevilarmada.com','playingfor90.com','www.101greatgoals.com',
            'the4thofficial.net','www.football-news-views.co.uk','www.sportingnews.com'
        ] if domain not in {'thetratalk.com','www.football-news-views.co.uk'}]
        feeds.extend([('Barça Blaugranes','English','https://www.barcablaugranes.com/rss/index.xml'),
                      ('The Busby Babe','English','https://thebusbybabe.sbnation.com/feed/')])
        with collect.cf.ThreadPoolExecutor(max_workers=8) as pool:
            batches = list(pool.map(collect.fetch, feeds))
        for rows, meta in batches:
            urls = {row['url'] for row in rows}
            moves = {row['url'] for row in rows if row['kind']=='transfer'}
            united = {row['url'] for row in rows if row['club']=='Manchester United' and row['kind']=='transfer'}
            print('FeedAudit',meta['status'],len(urls),len(moves),len(united),meta['url'])
        self.assertTrue(any(rows for rows, _ in batches))
