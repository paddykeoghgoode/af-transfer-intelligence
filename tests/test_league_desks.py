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

    def test_summary_corrects_secondary_article_subject(self):
        from club_snapshots import summary_subject, roster_key
        name='Younes Ebnoutalib'
        idx={roster_key(name):{name},'omar marmoush':{'Omar Marmoush'}}
        row=dict(title='Tottenham receive boost',language='English',url='https://example.org/sign-younes-ebnoutalib/',
                 snippet_type='publisher_description',snippet='Tottenham pursue Younes Ebnoutalib.',
                 player_identity={'name':'Omar Marmoush'},possible_players=['Omar Marmoush'])
        fixed=summary_subject(row,idx)
        self.assertEqual(fixed['possible_players'],[name])
        self.assertNotIn('player_identity',fixed)
        for override in [dict(author=name),dict(title='Tottenham pursue Omar Marmoush'),
                         dict(snippet='Younes Ebnoutalib and Omar Marmoush'),
                         dict(snippet='A replacement for Younes Ebnoutalib'),
                         dict(snippet_type='translation'),dict(url='https://example.org/news')]:
            original=dict(row,**override)
            self.assertEqual(summary_subject(original,idx),original)
        self.assertEqual(roster_key('Kenan Yıldız'),roster_key('Kenan Yildiz'))

    def test_summary_needs_unique_roster_subject(self):
        from club_snapshots import summary_subject
        row=dict(title='Leeds pursue teenager',language='English',url='https://example.org/transfer/',
                 snippet_type='publisher_description',snippet='Leeds join the race for Leicester City teenager Louis Page.')
        self.assertEqual(summary_subject(row,{'louis page':{'Louis Page'}})['possible_players'],['Louis Page'])
        self.assertEqual(summary_subject(row,{'louis page':{'Louis Page','Louis Page II'}}),row)
