from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from datetime import timedelta
import collect
from club_snapshots import build, classify


class CentreTests(TestCase):
    def item(self, **params):
        return dict(dict(title='Manchester United sigue a un delantero',
                         title_en='Manchester United tracking a striker',
                         date=collect.NOW.isoformat(), source='Local paper',
                         language='Spanish', club='Manchester United',
                         kind='transfer', url='https://example.org/a'), **params)

    def feed(self, *rows):
        return build({'items': list(rows)})['manchester-united']

    def test_supplements_keep_original_without_fabricating_player_or_move(self):
        row = self.item(possible_players=['Fake Name'], direction='arrival')
        result = self.feed(row, row)
        self.assertEqual(result['items'], [])
        self.assertEqual(result['report_count'], 0)
        self.assertEqual(len(result['international']), 1)
        translated = result['international'][0]
        self.assertEqual(translated['title_en'], row['title_en'])
        self.assertEqual(translated['title'], row['title'])
        self.assertNotIn('direction', translated)
        self.assertNotIn('possible_players', translated)

    def test_no_overlaps_invalid_or_stale_translations(self):
        for value in (None, '', '  ', 7, self.item()['title'], 'x'*2049):
            self.assertNotIn('international', self.feed(self.item(title_en=value)))
        stale = (collect.NOW-timedelta(days=8)).isoformat()
        self.assertNotIn('international', self.feed(self.item(date=stale)))
        english = self.item(language='English', title='Manchester United tracking a striker')
        feed = self.feed(self.item(), english)
        self.assertEqual(len(feed['items']), 1)
        self.assertNotIn('international', feed)

    def test_translations_bounded(self):
        rows = [self.item(url=f'https://example.org/{i}') for i in range(108)]
        self.assertEqual(len(self.feed(*rows)['international']), 100)

    def test_dedicated_outlet_tags_a_nickname(self):
        feed = next(f for f in collect.FEEDS if f[0] == 'CentreDevils')
        body = f"""<rss><channel><item><title>Reds exploring a deal for a striker</title>
          <pubDate>{collect.NOW.isoformat()}</pubDate>
          <link>https://centredevils.co.uk/story</link></item></channel></rss>"""
        with patch('collect.urllib.request.urlopen', return_value=BytesIO(body.encode())):
            rows, _ = collect.fetch(feed)
        self.assertEqual([(r['club'],r['kind']) for r in rows], [('Manchester United','transfer')])

    def test_move_wording(self):
        for title, direction in [
            ('Man Utd exploring a deal for a winger','arrival'),
            ('Manchester United agree personal terms with striker','arrival'),
            ('Man United prepared to sell winger','departure'),
            ('Man Utd accept an offer for midfielder','departure'),
            ('Man Utd have no plans to sign midfielder','unclassified'),
        ]:
            self.assertTrue(collect.is_transfer(title))
            self.assertEqual(classify(self.item(title=title))[0],direction)
        self.assertFalse(collect.is_transfer('Reds prepared to face league leaders'))
        self.assertEqual(self.feed(self.item(language='English',
            title='Manager tells Man Utd to ignore transfer rumours'))['items'], [])
