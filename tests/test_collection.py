import unittest
from unittest.mock import patch
from collect import FEEDS, is_transfer, excluded, fetch, NOW
from enrich import names, publisher_country, report_league
from datetime import timedelta
from email.utils import format_datetime
from io import BytesIO

class CollectionTests(unittest.TestCase):
    def test_expanded_feeds_unique(self):
        urls = [f[2] for f in FEEDS]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertIn("https://www.eyefootball.com/rss_news_transfers.xml", urls)
        self.assertIn("https://shekicks.net/feed", urls)

    def test_transfer_classification(self):
        self.assertTrue(is_transfer("Dundalk sign midfielder Chris Forrester"))
        self.assertTrue(is_transfer("A new chapter for João Cancelo", "https://example.com/calciomercato/cancelo"))
        self.assertTrue(is_transfer("A new chapter", feed_url="https://example.com/category/transfers/feed/"))
        self.assertFalse(is_transfer("Striker on target again in a derby win"))
        self.assertFalse(is_transfer("Forbidden technology"))
        self.assertTrue(excluded("Arsenal vs Liverpool – live", "https://example.com/transfers/story"))

    def test_rss_fetch_tags_local_clubs(self):
        timestamp = format_datetime(NOW - timedelta(hours=1))
        xml = f"""<rss><channel><item><title>Dundalk sign Chris Forrester from St Patrick's Athletic</title>
            <link>https://example.com/transfers/story?utm_source=feed</link><pubDate>{timestamp}</pubDate>
            </item></channel></rss>""".encode()
        with patch("collect.urllib.request.urlopen", return_value=BytesIO(xml)):
            rows, source = fetch(("Example Football", "English", "https://example.com/feed"))
        self.assertEqual(source["status"], "reachable")
        self.assertEqual({r["club"] for r in rows}, {"Dundalk","St Patrick's Athletic"})
        self.assertEqual({r["kind"] for r in rows}, {"transfer"})
        self.assertEqual({r["url"] for r in rows}, {"https://example.com/transfers/story"})

    def test_name_and_region_enrichment(self):
        self.assertEqual(names("Anis Hadj Moussa : le frère de l’Algérien"), ["Anis Hadj Moussa"])
        self.assertEqual(names("Fabrizio Romano: João Cancelo signs for Manchester United"), ["João Cancelo"])
        self.assertEqual(names("Winnipeg Ember Signs First Canadian In Holly O’Neill"), ["Holly O’Neill"])
        self.assertEqual(publisher_country("rss.maxifoot.com"), "France")
        self.assertEqual(publisher_country("pepeta.co.ke"), "Kenya")
        self.assertEqual(report_league({"club":"Dundalk","title":"Dundalk sign player"}), "League of Ireland")
        self.assertEqual(report_league({"club":"Manchester United","title":"United Women sign player","source":"She Kicks"}), "Women's football / unclassified")

    def test_html_entities_unescaped_and_non_players_blocked(self):
        timestamp = format_datetime(NOW - timedelta(hours=1))
        xml = f"""<rss><channel><item><title>Man Utd &#8216;green light&#8217; &#8211; Exclusive</title>
            <author>Jules Sessiw&#232;d&#233;</author>
            <link>https://example.com/transfers/entities</link><pubDate>{timestamp}</pubDate>
            </item></channel></rss>""".encode()
        with patch("collect.urllib.request.urlopen", return_value=BytesIO(xml)):
            rows, source = fetch(("Example Football", "English", "https://example.com/feed"))
        self.assertEqual(source["status"], "reachable")
        self.assertEqual(rows[0]["title"], "Man Utd ‘green light’ – Exclusive")
        self.assertEqual(rows[0]["author"], "Jules Sessiwèdé")
        self.assertNotIn("Potential Starting", names("Man Utd Potential Starting 11 if £229m January Transfers Are Approved"))
        self.assertNotIn("Sir Jim Ratcliffe", names("Sir Jim Ratcliffe has FAILED with the Manchester United promise"))

if __name__ == "__main__":
    unittest.main()
