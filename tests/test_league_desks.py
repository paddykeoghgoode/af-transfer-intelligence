import unittest
from collect import CLUBS, CONTEXT, EXTRA_DESKS, FEEDS, feed_key, story_clubs
from league_desks import SECTIONS


class PremierDesks(unittest.TestCase):
    def test_all_clubs_have_new_sections(self):
        teams={r[0] for r in SECTIONS}
        self.assertEqual(len(teams),20)
        self.assertEqual(teams,{r[2] for r in EXTRA_DESKS})
        self.assertTrue(teams <= CLUBS.keys())
        urls=[feed_key(url) for _,_,url in FEEDS]
        for _,url,team in EXTRA_DESKS:
            self.assertEqual(urls.count(feed_key(url)),1)
            self.assertEqual(CONTEXT[feed_key(url)],team)
            self.assertNotIn(team,story_clubs('Bayern Munich sign Real Madrid striker',url,True))
