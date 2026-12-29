import unittest
from article_extract import extract
from article_enrich import pending_articles

class Priorities(unittest.TestCase):
    def test_byline(self):
        raw='<meta name="author" content="Alex Smith"><article><p>Striker Alex Smith</p></article>'
        self.assertEqual(extract(raw)['byline'],'Alex Smith')
        self.assertFalse(extract(raw)['player'])
        for suffix in ['<meta name="author" content="John Doe">']:
            self.assertFalse(extract(raw+suffix)['byline'])
        self.assertFalse(extract('<meta name="author" content="Alex@Example.com">')['byline'])

    def test_fair_queue(self):
        rows=[dict(kind='transfer',club=club,url='https://example.org/'+str(i)) for i,club in enumerate(['Burnley','Chelsea','Arsenal','Fulham'])]
        cached={rows[1]['url']:dict(player='Alex',checked=99,headings=[],snippet='')}
        self.assertEqual(list(pending_articles(rows+rows,cached,100)),[rows[2],rows[0],rows[3]])
