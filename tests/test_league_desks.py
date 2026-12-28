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

    def test_lead_player_and_secondary_mentions(self):
        from club_snapshots import summary_subject, roster_key
        players=['Ollie Watkins','Marcus Rashford','Brajan Gruda','Florian Wirtz']
        idx={roster_key(n):{n} for n in players}
        row=dict(title='Man Utd consider striker',language='English',url='https://example.org/a',
                 snippet_type='publisher_description',snippet='Man Utd could sign ex-Aston Villa striker Ollie Watkins in January if a deal for Marcus Rashford fails.')
        self.assertEqual(summary_subject(row,idx)['possible_players'],['Ollie Watkins'])
        for text in ['Man Utd consider Ollie Watkins and Marcus Rashford','Man Utd deny interest in Ollie Watkins and Marcus Rashford']:
            self.assertNotIn('possible_players',summary_subject(dict(row,snippet=text),idx))
        row.update(title='Brajan Gruda keen on joining Liverpool alongside Florian Wirtz',
                   snippet='Brajan Gruda wants to play alongside Florian Wirtz.')
        self.assertEqual(summary_subject(row,idx)['possible_players'],['Brajan Gruda'])

    def test_unrelated_guides(self):
        from collect import off_topic_transfer
        for title in ['Transfer Tiers: our experts pick 9 options','Transfer news LIVE: Man Utd and Chelsea']:
            self.assertTrue(off_topic_transfer(dict(title=title,club='Fulham')))

    def test_player_history_counts_one_article_across_clubs(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from club_snapshots import publish_history_indexes
        row=dict(kind='transfer',title='Chelsea to sign Alex Example from Arsenal',url='https://news.example/sign',
                 possible_players=['Alex Example'],player_evidence=['structured_article'],language='English')
        with TemporaryDirectory() as tmp:
            publish_history_indexes([dict(row,club=c) for c in ('Chelsea','Arsenal')],Path(tmp))
            info=next(iter(json.loads((Path(tmp)/'index.json').read_text())['players'].values()))
            self.assertEqual((info['reports'],info['english_reports'],info['english_domains']),(1,1,1))
            self.assertEqual(info['linked_clubs'],['arsenal','chelsea'])
