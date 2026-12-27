import unittest
from collect import retain_reports
from history import article_key, merge_archive, parse_date
from fpl_identity import identity_index


class ArticleIdentity(unittest.TestCase):
    def test_same_url_new_headline_distinct_clubs_and_query(self):
        old = dict(title="Arsenal sign Joe Example", club="Arsenal", kind="transfer",
                   url="https://www.example.org/story/?b=1&a=2&utm_source=rss", date="2026-10-12T10:00:00Z")
        new = dict(old, title="Update on Joe Example", kind="news",
                   url="https://example.org/story?a=2&b=1#title", date="2026-10-12T12:00:00Z")
        other = dict(old, url="https://example.org/story?a=3&b=1", title="Another player")
        rows = retain_reports([old, new, dict(old, club="Chelsea"), other])
        self.assertEqual(len(rows), 3)
        self.assertEqual((rows[0]["title"], rows[0]["kind"]), (new["title"], "transfer"))
        self.assertEqual(new["kind"], "news")
        older = dict(old, first_seen=old["date"], author="Reporter")
        latest = dict(new, first_seen=new["date"], kind="transfer")
        archive = merge_archive([older, latest], [], parse_date(new["date"]))
        self.assertEqual(len(archive), 1)
        self.assertEqual(archive[0]["author"], "Reporter")
        self.assertEqual(parse_date(archive[0]["first_seen"]), parse_date(old["date"]))

    def test_invalid_urls_and_ordered_parameters(self):
        for url in (None, 42, "https://[bad", "http://example.org", "https://a@b", "https://a:bad"):
            self.assertFalse(article_key(url))
        self.assertNotEqual(article_key("https://a/?p=1&p=2"), article_key("https://a/?p=2&p=1"))


class OfficialIdentity(unittest.TestCase):
    def test_names_are_not_keys(self):
        player = dict(id=7, code=91, team=1, web_name="Smith")
        boot = dict(events=[dict(deadline_time="2026-08-01T10:00:00Z")],
                    teams=[dict(id=1, code=44)], elements=[player, dict(player, id=8, code=93)])
        expected = dict(player_id="fpl:2026-27:7", player_code=91,
                        club_id="fpl:2026-27:team:1", club_code=44)
        self.assertEqual(identity_index(boot, "2026-27")[7], expected)
        temporary = dict(player, id=9, has_temporary_code=True)
        self.assertNotIn(9, identity_index(dict(boot, elements=[player, temporary]), "2026-27"))
        with self.assertRaises(ValueError):
            identity_index(boot, "2025-26")
        for change in (dict(id=7), dict(code=91), dict(team=3), dict(team=True), dict(id=False)):
            with self.assertRaises(ValueError):
                identity_index(dict(boot, elements=[player, dict(boot['elements'][1], **change)]), "2026-27")
