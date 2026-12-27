import unittest
from article_extract import extract
from club_snapshots import unrelated_clause


class SubjectContext(unittest.TestCase):
    def test_roundup(self):
        title = 'Liverpool rekindle interest in Yankuba Minteh as Man Utd weigh up move for German defender'
        for club, blocked in [('Manchester United', True), ('Liverpool', False)]:
            self.assertEqual(unrelated_clause(dict(title=title, club=club), 'Yankuba Minteh'), blocked)

    def test_relative(self):
        title = 'Bayern Munich, FC Barcelona, Chelsea chasing brother of Khvicha Kvaratskhelia'
        self.assertTrue(unrelated_clause(dict(title=title, club='Chelsea'), 'Khvicha Kvaratskhelia'))
        html = '<article><h1>'+title+'</h1>' + '<p>The winter window is due to open next month.</p>'*6
        roster = [dict(player_id='1', name='Khvicha Kvaratskhelia', aliases=['Khvicha Kvaratskhelia'])]
        self.assertIsNone(extract(html+'</article>', roster)['player'])
        body = '<p>All three clubs are now pursuing the young winger Alex Example.</p>'
        self.assertEqual(extract(html+body+'</article>', roster)['player'], 'Alex Example')
