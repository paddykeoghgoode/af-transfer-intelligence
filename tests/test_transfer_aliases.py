import unittest

from collect import clean_feed_title, story_clubs


class ClubAliases(unittest.TestCase):
    def matches(self, title, transfer=True):
        return story_clubs(title, 'https://example.test/rss', transfer)

    def test_priority_clubs(self):
        for phrase, club in [('Hull', 'Hull City'), ('Coventry', 'Coventry City'),
                             ('The Bees', 'Brentford'), ('Cottagers', 'Fulham'),
                             ('Red Dragons', 'Wrexham'), ('Wolverhampton Wanderers', 'Wolves'),
                             ('Sky Blues', 'Coventry City'), ('HCAFC', 'Hull City')]:
            with self.subTest(phrase=phrase):
                result = self.matches(phrase + ' eye Arsenal winger')
                self.assertEqual(result.count(club), 1)
                self.assertIn('Arsenal', result)

    def test_collisions(self):
        for title, club in [('Hull KR sign forward', 'Hull City'), ('Hull FC sign forward', 'Hull City'),
                            ('Coventry United sign winger', 'Coventry City'),
                            ('Barnet transfer news as the Bees sign striker', 'Brentford'),
                            ('Man City news as Sky Blues eye winger', 'Coventry City'),
                            ('Wales update as Red Dragons target victory', 'Wrexham')]:
            self.assertNotIn(club, self.matches(title))
        self.assertNotIn('Brentford', self.matches('The Bees target victory', False))

    def test_cdata(self):
        self.assertEqual(clean_feed_title('&lt;![CDATA[ Rashford &amp; United ]]&gt;'), 'Rashford & United')
        self.assertEqual(clean_feed_title('A [loan] deal'), 'A [loan] deal')
