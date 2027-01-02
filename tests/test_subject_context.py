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

    def test_right_back_in_feed_and_article(self):
        from club_snapshots import player_name, summary_subject
        lead = 'Everton are reportedly pushing to sign Nottingham Forest right-back Ola Aina as David Moyes looks to strengthen his defensive options.'
        row = dict(title='Everton explore January move for 30-year-old PL ace',
                   language='English', snippet_type='publisher_description',
                   snippet=lead, possible_players=['David Moyes'])
        self.assertEqual(player_name(summary_subject(row, {'ola aina': {'Ola Aina'}})), 'Ola Aina')
        self.assertEqual(extract('<article><p>'+lead+'</p></article>')['player'], 'Ola Aina')
        row['author'] = 'Ola Aina'
        self.assertFalse(player_name(summary_subject(row, {'ola aina': {'Ola Aina'}})))

    def test_manager_and_unnamed_targets(self):
        from article_enrich import article_priority
        from club_snapshots import player_name
        for title, manager in [
            ('Coventry transfer news: Frank Lampard eyes striker reunion', 'Frank Lampard'),
            ('Andoni Iraola boost in pursuit of £56m Reds target', 'Andoni Iraola'),
            ('Six clubs eye £30m midfielder', ''),
            ('Papers: Man Utd open talks for defender amid PSG interest', ''),
        ]:
            row = dict(title=title, language='English', possible_players=[manager])
            self.assertFalse(player_name(row))
            self.assertFalse(article_priority(row)[0])

    def test_rankings_are_not_transfers(self):
        from collect import off_topic_transfer
        self.assertTrue(off_topic_transfer(dict(title='Pavlović joins Wirtz atop Germany’s market value rankings')))
