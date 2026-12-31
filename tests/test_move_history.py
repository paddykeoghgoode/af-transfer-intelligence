import json
import tempfile
import unittest
from pathlib import Path
from club_snapshots import archive_events, publish_history_indexes


class MoveHistoryTests(unittest.TestCase):
    player = 'Ruben van Bommel'

    def story(self, title, i=1, **fields):
        return dict(kind='transfer', club='Arsenal', url=f'https://sport.test/{i}',
                    title=title, source='Sport Test', date=f'2026-01-{i%28+1:02}T00:00:00Z',
                    possible_players=[self.player], player_evidence=['structured_article'], **fields)

    def test_event_wording(self):
        for headline, stage in [
            ('Man Utd interested in PSV Eindhoven’s Ruben van Bommel','Interest'),
            ('Man Utd in talks with PSV to sign Ruben van Bommel','Talks'),
            ('Manchester United bid €25m for Ruben van Bommel','Bid reported'),
            ('Man Utd submit €25m bid for Ruben van Bommel','Bid reported'),
            ('PSV reject Man Utd’s €25m bid for Ruben van Bommel','Bid rejected'),
            ('Man Utd’s €25m bid for Ruben van Bommel rejected by PSV','Bid rejected'),
            ('Man Utd talks for Ruben van Bommel have stalled','Talks stalled'),
            ('Ruben van Bommel agrees personal terms with Man Utd','Personal terms'),
            ('Man Utd agree €28m deal with PSV for Ruben van Bommel','Agreement reported'),
            ('Ruben van Bommel passes medical at Man Utd','Medical'),
            ('Ruben van Bommel joins Man Utd from PSV','Signing reported'),
        ]:
            with self.subTest(headline=headline):
                event, = archive_events(self.story(headline), self.player)
                self.assertEqual((event['club'], event['stage']), ('Manchester United',stage))
                if 'PSV' in headline:
                    self.assertEqual(event['origin'],'PSV')
                if '€' in headline:
                    self.assertIn(event['amount'],('€25m','€28m'))

    def test_ambiguity_and_background(self):
        for title in ['Ruben van Bommel at Old Trafford for Man United match',
                      'Will Man United agree deal for Ruben van Bommel?',
                      'Man United could submit £50m bid for Ruben van Bommel',
                      'Man United deny talks for Ruben van Bommel',
                      'PSV reject offer for Ruben van Bommel',
                      'Man United not interested in Ruben van Bommel',
                      'Man United should sign Ruben van Bommel',
                      'Man United reject Chelsea bid for Another Player and Ruben van Bommel']:
            self.assertEqual(archive_events(self.story(title),self.player), [], title)
        row=self.story('Ruben van Bommel set for exit',snippet_type='publisher_description',
                       snippet='PSV signed Ruben van Bommel last summer.')
        self.assertEqual(archive_events(row,self.player),[])
        row=self.story('Ruben van Bommel transfer news',snippet_type='publisher_description',
                       snippet='Man Utd submit €40m bid for Ruben van Bommel plus €5m in bonuses.')
        event,=archive_events(row,self.player)
        self.assertEqual(event['evidence'],'description')
        self.assertNotIn('amount',event)
        row['possible_players'].append('Another Player')
        self.assertFalse(archive_events(row,self.player))

    def test_pages_latest_and_deduplication(self):
        rows=[self.story('Man Utd monitoring Ruben van Bommel',i) for i in range(101)]
        newest=self.story('PSV reject Man Utd’s £26m bid for Ruben van Bommel',125)
        newest['date']='2026-02-01T04:30:00Z'
        rows += [newest, dict(newest,club='PSV',url=newest['url']+'?utm_source=tag'),
                 self.story('Chelsea monitoring Ruben van Bommel',128)]
        with tempfile.TemporaryDirectory() as d:
            publish_history_indexes(rows,Path(d))
            player,=(Path(d)/'players').iterdir()
            def read(file):
                return json.loads((player/file).read_text())
            moves=read('1.json')['moves']
            self.assertEqual(moves,read('2.json')['moves'])
            self.assertEqual([m['reports'] for m in moves],[102,1])
            self.assertEqual(moves[0]['stage'],'Bid rejected')
            self.assertEqual(moves[0]['price']['amount'],'£26m')
            self.assertEqual(moves[0]['outlets'],1)
            self.assertEqual(len(read('move-manchester-united-2.json')['items']),2)
            self.assertEqual(read('move-manchester-united-1.json')['items'][0]['title'],newest['title'])
            self.assertNotIn('moves',json.loads((Path(d)/'clubs/arsenal/1.json').read_text()))

    def test_conflicting_sellers(self):
        rows=[dict(self.story(f'Man Utd in talks with {club} to sign Ruben van Bommel',i),club='Manchester United')
              for i,club in enumerate(['PSV','Ajax'])]
        with tempfile.TemporaryDirectory() as d:
            publish_history_indexes(rows,Path(d))
            page,=(Path(d)/'players').glob('*/1.json')
            moves=json.loads(page.read_text())['moves']
            self.assertEqual({m['key'] for m in moves},{'manchester-united-from-psv','manchester-united-from-ajax'})
