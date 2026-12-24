import unittest
from article_extract import extract

class ArticleExtractionTests(unittest.TestCase):
    def test_eyefootball(self):
        html='<h2>United want <a href="/profile/Roberto_Fernandez/"><span itemscope itemtype="http://schema.org/Person"><span itemprop="name">Roberto Fernandez</span></span></a></h2>'
        self.assertEqual(extract(html)['player'],'Roberto Fernandez')
    def test_ambiguous(self):
        html='<h2><a href="/profile/A/">John Smith</a> and <a href="/profile/B/">James Jones</a></h2>'
        self.assertIsNone(extract(html)['player'])
    def test_author_only(self):
        html='<h1>United transfer news</h1><span itemtype="https://schema.org/Person"><span itemprop="name">John Smith</span></span>'
        self.assertIsNone(extract(html)['player'])

    def test_unrelated_profile(self):
        html='<h1>United want John Smith</h1><a href="/profile/A/">John Smith</a><a href="/profile/B/">James Jones</a>'
        self.assertEqual(extract(html)['player'],'John Smith')
    def test_partial_name_not_matched(self):
        html='<h1>United want John Smithson</h1><a href="/profile/A/">John Smith</a>'
        self.assertIsNone(extract(html)['player'])

    def test_player_missing_from_headline(self):
        html='<article><h1>Forest work on transfer</h1><p>Nottingham Forest are working to sign <a href="/profile/Ederson/">Ederson Silva</a> from his current club this winter.</p></article>'
        self.assertEqual(extract(html)['player'],'Ederson Silva')

    def test_mononym(self):
        html='<article><h1>Forest work on transfer</h1><p>Nottingham Forest are working to sign <a href="/profile/Ederson/">Éderson</a> from his current club this winter.</p></article>'
        self.assertEqual(extract(html)['player'],'Éderson')

    def test_roster_plain_text(self):
        roster=[dict(player_id='test:1',name='John Smith',aliases=['John Smith'])]
        html='<article><h1>Club looking at midfielder</h1><p>The club are working to sign John Smith this winter.</p></article>'
        self.assertEqual(extract(html,roster)['identity']['player_id'],'test:1')

    def test_pundit_subject_from_intro(self):
        html='<article><h1>Gary Neville teases Man Utd move</h1><p>Gary Neville has raved about Leeds United defender Tarik Muharemovic and joked about a potential move to Manchester United.</p></article>'
        self.assertEqual(extract(html)['player'],'Tarik Muharemovic')

    def test_learned_registry_plain_text(self):
        learned=[{'display_name':'John Smith'}]
        html='<article><p>The club are working to sign John Smith this winter.</p></article>'
        result=extract(html,learned=learned)
        self.assertEqual(result['player'],'John Smith')
        self.assertEqual(result['learned_player'],'John Smith')
        self.assertIsNone(result['identity'])
        ambiguous='<article><p>The club are working to sign John Smith and James Jones this winter.</p></article>'
        self.assertIsNone(extract(ambiguous,learned=learned+[{'display_name':'James Jones'}])['player'])

    def test_learned_alias_collision(self):
        learned=[{'display_name':'João Pedro Silva','aliases':['João Pedro'],'candidate_key':'a'}]
        html='<article><p>The club are working to sign Joao Pedro this winter.</p></article>'
        self.assertEqual(extract(html,learned=learned)['player'],'João Pedro Silva')
        learned.append({'display_name':'João Pedro Santos','aliases':['João Pedro'],'candidate_key':'b'})
        self.assertIsNone(extract(html,learned=learned)['player'])

    def test_author_byline_and_extra_authors_excluded(self):
        html='<article><h1>Jules Sessiwèdé report on Stade Rennais</h1><div class="author"><a href="/profile/jules/"><span itemprop="name">Jules Sessiwèdé</span></a></div></article>'
        self.assertIsNone(extract(html)['player'])
        html_plain='<h1>Jules Sessiwèdé report</h1><a href="/profile/jules/">Jules Sessiwèdé</a>'
        self.assertIsNone(extract(html_plain,extra_authors=['Jules Sessiwèdé'])['player'])
