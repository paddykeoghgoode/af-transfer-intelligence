import json
from pathlib import Path
import tempfile
import unittest

from article_url import article_key
from collect import story_clubs, retain_reports, off_topic_transfer
from enrich import names
from freshness import report
from datetime import datetime, timezone


class JanuaryPublication(unittest.TestCase):
    def test_local_names(self):
        self.assertEqual(story_clubs("Calciomercato Juve", "", True), ["Juventus"])
        self.assertEqual(story_clubs("Juvenile football", "", True), [])
        self.assertEqual(set(story_clubs("バイエルン、リヴァプールへ関心", "", True)),
                         {"Liverpool", "Bayern Munich"})
        self.assertEqual(names("Calciomercato Juve Mario Rossi"), ["Mario Rossi"])

    def test_publisher_noise(self):
        row = dict(url="https://ndmais.com.br/noticias/chuva", club="Other clubs")
        self.assertTrue(off_topic_transfer(dict(row, title="Chuva acima da média")))
        self.assertFalse(off_topic_transfer(dict(row, title="Clube anuncia contratação de atacante")))
        self.assertTrue(off_topic_transfer(dict(row, url="https://nationcymru.dev/news/law",
                                               title="New tobacco law takes effect")))

    def test_tracking_duplicates(self):
        url = "https://example.com/report?id=9"
        self.assertEqual(article_key(url), article_key(url+"&srsltid=one&gbraid=two"))
        self.assertNotEqual(article_key(url), article_key(url+"0"))

    def test_retention_and_marker(self):
        now = datetime.now(timezone.utc)
        rows = [dict(date=now.isoformat(), title=str(i), url="https://example.com/"+str(i),
                     kind="transfer", club="Other clubs", language="Italian") for i in range(3)]
        stats = {}
        kept = retain_reports(rows, limit=2, stats=stats)
        self.assertEqual(stats, dict(limit=2, eligible=3, dropped=1, transfers_dropped=1))
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder)/"freshness.html"
            report(dict(items=kept, sources=[], updated=now.isoformat(), retention=stats), now, page)
            edition = json.loads(page.with_name("edition.json").read_text())
            self.assertEqual(edition["updated"], now.isoformat())
            self.assertEqual(edition["untranslated"], {"Italian":2})
