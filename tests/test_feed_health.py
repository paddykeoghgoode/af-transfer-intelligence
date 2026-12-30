import io
import json
import os
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import collect

FEED = ("Desk", "English", "https://example.org/rss")


def entry(when, link="https://example.org/story", title="Arsenal transfer news"):
    return f"<item><title>{title}</title><link>{link}</link><pubDate>{when}</pubDate></item>"


def rss(*items):
    return io.BytesIO(("<rss><channel>" + "".join(items) + "</channel></rss>").encode())


class FeedHealth(unittest.TestCase):
    def setUp(self):
        for target in ("collect.time.sleep", "collect.urllib.request.urlopen"):
            mock = patch(target)
            self.addCleanup(mock.stop)
            setattr(self, target.split(".")[-1], mock.start())

    def test_bad_entry_does_not_hide_recent_sibling(self):
        self.urlopen.return_value = rss(entry(collect.NOW, "https://[bad"),
                                        entry(collect.NOW + timedelta(hours=1)),
                                        entry(collect.NOW - timedelta(days=3)))
        rows, source = collect.fetch(FEED)
        self.assertTrue(rows)
        self.assertEqual(source["latest_entry"], (collect.NOW - timedelta(days=3)).isoformat())
        self.assertEqual(source["freshness"], "recent")
        self.assertEqual(source["reports"], len(rows))

    def test_reachable_is_independent_of_freshness(self):
        for item, expected in [(entry("invalid"), "unknown"), ("", "unknown"),
                               (entry(collect.NOW - timedelta(days=4)), "stale"),
                               (entry(collect.NOW, title="Local weather"), "recent")]:
            self.urlopen.return_value = rss(item)
            rows, source = collect.fetch(FEED)
            self.assertEqual((rows, source["status"], source["freshness"]), ([], "reachable", expected))

    def test_transient_failure_recovers(self):
        self.urlopen.side_effect = [URLError(TimeoutError()), rss(entry(collect.NOW))]
        rows, source = collect.fetch(FEED)
        self.assertTrue(rows)
        self.assertEqual((source["attempts"], source["status"]), (2, "reachable"))
        self.sleep.assert_called_once_with(1)

    def test_retry_limit_and_publisher_instructions(self):
        for code, headers, attempts in [(503, {}, 2), (503, {"Retry-After": "30"}, 1),
                                        (429, {}, 1), (404, {}, 1)]:
            self.urlopen.reset_mock()
            self.urlopen.side_effect = HTTPError(FEED[2], code, "failure", headers, None)
            rows, source = collect.fetch(FEED)
            self.assertEqual((rows, source["status"], source["attempts"]), ([], "failed", attempts))
            self.assertEqual(self.urlopen.call_count, attempts)

    def test_preserve_last_edition_then_recover(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(collect, "FEEDS", [FEED]):
            previous = os.getcwd()
            try:
                os.chdir(directory)
                path = Path("data.json")
                original = '{"updated":"old","items":[],"player_metadata":{"existing":true}}'
                path.write_text(original)
                for response in (io.BytesIO(b"<rss"), rss(), rss(entry(collect.NOW - timedelta(days=4)))):
                    self.urlopen.return_value = response
                    with self.assertRaises(SystemExit):
                        collect.main()
                    self.assertEqual(path.read_text(), original)
                self.urlopen.return_value = rss(entry(collect.NOW))
                collect.main()
                snapshot = json.loads(path.read_text())
                self.assertEqual(snapshot["updated"], collect.NOW.isoformat())
                self.assertTrue(snapshot["player_metadata"]["existing"])
                self.assertEqual(snapshot["sources"][0]["unique_reports"], 1)
            finally:
                os.chdir(previous)

    def test_failed_write_leaves_no_partial_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.json"
            path.write_text("original")
            with self.assertRaises(TypeError):
                collect.write_snapshot(path, {"bad": object()})
            self.assertEqual(path.read_text(), "original")
            self.assertEqual(list(path.parent.iterdir()), [path])
