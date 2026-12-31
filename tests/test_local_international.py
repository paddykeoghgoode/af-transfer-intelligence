import unittest

import collect


class RegionalFeeds(unittest.TestCase):
    def test_registration(self):
        keys = [collect.feed_key(feed[2]) for feed in collect.FEEDS]
        for name, language, url, club in collect.REGIONAL_FEEDS:
            with self.subTest(name=name):
                key = collect.feed_key(url)
                self.assertEqual(keys.count(key), 1)
                self.assertIn((name, language, url), collect.FEEDS)
                self.assertIn(key, collect.EXTRA_KEYS)
                self.assertEqual(collect.CONTEXT.get(key), club)
                if club:
                    self.assertIn(club, collect.CLUBS)
                    self.assertEqual(collect.story_clubs("New striker signs", url, True), [club])
                else:
                    self.assertEqual(collect.story_clubs("New striker signs", url, True), [])
                self.assertEqual(collect.story_clubs("Arsenal bid for winger", url, True), ["Arsenal"])

    def test_discovered_alias_does_not_duplicate_configured_source(self):
        name, language, url, _ = collect.REGIONAL_FEEDS[0]
        self.assertEqual(collect.unique_feeds([(name, language, url), ("alias", language, url.rstrip("/"))]),
                         [(name, language, url)])
