import unittest
from collect import excluded, is_transfer, off_topic_transfer


class ReportSelection(unittest.TestCase):
    def test_general_news_tag(self):
        self.assertTrue(excluded("Police issue witness appeal", "https://www.irishpost.com/news/story"))
        self.assertTrue(excluded("New road signs announced", "https://irishpost.com/news/signs"))
        self.assertFalse(excluded("Dundalk sign Chris Forrester", "https://irishpost.com/sport/deal"))

    def test_football_context(self):
        self.assertTrue(is_transfer("Bournemouth shortlist Vitor Reis"))
        self.assertFalse(is_transfer("Arsenal captain on player of the year shortlist"))
        self.assertFalse(is_transfer("Chelsea draw up manager shortlist"))
        for title in ("Liverpool win: 5 things spotted", "Director tells story of signing Jamal Musiala",
                      "Defender finally makes debut 16 months on from Parma transfer"):
            self.assertTrue(off_topic_transfer(dict(title=title)))
        self.assertFalse(off_topic_transfer(dict(title="Player ratings: striker agrees personal terms")))
