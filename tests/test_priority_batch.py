import unittest
from collect import priority_order, CLUB_SOURCES, PRIORITY_CLUBS
from discover import priority_batch

class Priority(unittest.TestCase):
    def test_capacity(self):
        self.assertEqual(priority_batch(list('abcde'),set('cde'),3),list('cda'))
        self.assertEqual(priority_batch(list('abc'),set('abc'),3),list('abc'))
        self.assertEqual(priority_batch(list('abc'),set(),2),list('ab'))

    def test_all_six(self):
        feeds=[('General','English','https://example.org/rss')]
        feeds.extend((club,'English','https://'+CLUB_SOURCES[club][0]+'/rss') for club in PRIORITY_CLUBS)
        self.assertEqual(priority_order(feeds),[1,2,3,4,5,6,0])
