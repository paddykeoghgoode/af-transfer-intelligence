import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from history import article_key, merge_archive, parse_date, read_archive, write_archive, RETENTION_DAYS

NOW = parse_date("2026-12-20T21:00:00Z")

def row(id, **fields):
    value = {"id":id, "kind":"transfer", "title":"João Cancelo linked with Arsenal", "url":"https://example.com/transfers/story",
             "date":"2026-12-19T10:00:00Z", "club":"Arsenal", "source":"Example Football", "language":"Portuguese"}
    value.update(fields)
    return value

def snapshot(items, observed="2026-12-20T14:00:00Z", demo=False):
    return {"updated":observed,"items":items,"demo":demo}

class HistoryTests(unittest.TestCase):
    def test_merge_retains_expired_live_reports_and_enrichment(self):
        old = row("r1",title_en="Joao Cancelo linked with Arsenal",first_seen="2026-12-19T13:00:00Z")
        current = row("r2",url="https://www.example.com/transfers/story/?utm_source=feed",date="2026-12-20T10:00:00Z")
        rows = merge_archive([old],[(snapshot([current]),True)],NOW)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["id"],"r2")
        self.assertEqual(rows[0]["title_en"],old["title_en"])
        self.assertEqual(parse_date(rows[0]["date"]),parse_date(old["date"]))
        self.assertEqual(parse_date(rows[0]["first_seen"]),parse_date(old["first_seen"]))
        self.assertIn("João Cancelo",rows[0]["possible_players"])

    def test_permanent_retention_and_reject_demo_news_invalid_noise(self):
        self.assertIsNone(RETENTION_DAYS)
        cutoff = NOW - dt.timedelta(days=3650)
        old = row("too-old",url="https://example.com/transfers/ancient",date=(cutoff-dt.timedelta(seconds=1)).isoformat())
        valid = row("old",url="https://example.com/transfers/old",date=(cutoff+dt.timedelta(seconds=1)).isoformat())
        newer = row("new",url="https://example.com/transfers/new")
        news = row("news",kind="news")
        demo = row("demo",url="https://example.com/transfers/demo")
        invalid = row("invalid",url="javascript:alert(1)")
        noise = row("noise",title="Arsenal v Chelsea – live")
        rows=merge_archive([],[(snapshot([old,valid,newer,news,invalid,noise]),True),(snapshot([demo],demo=True),True)],NOW)
        self.assertEqual([x["id"] for x in rows],["new","old","too-old"])
        self.assertEqual([x["id"] for x in merge_archive(rows,[],NOW,max_rows=1)],["new"])

    def test_month_shards_round_trip_and_checksum(self):
        november = row("n",url="https://example.com/transfers/november",date="2026-11-18T10:00:00Z")
        december = row("d")
        copy = row("d2",club="Barcelona")
        rows = merge_archive([],[(snapshot([november,december,copy]),True)],NOW)
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            path=Path(tmp)/"history"
            index=write_archive(path,rows,NOW,backfilled=18)
            self.assertEqual(index["articles"],2)
            self.assertEqual(index["rows"],3)
            self.assertEqual(index["backfilled_snapshots"],18)
            self.assertEqual([x["file"] for x in index["months"]],["2026-12.json","2026-11.json"])
            self.assertEqual(read_archive(path)[0],rows)
            old_mtime=(path/"2026-11.json").stat().st_mtime_ns
            write_archive(path,rows,NOW,index)
            self.assertEqual((path/"2026-11.json").stat().st_mtime_ns,old_mtime)
            (path/"2026-11.json").write_text("{}")
            with self.assertRaisesRegex(ValueError,"checksum"):
                read_archive(path)
            write_archive(path,rows[:2],NOW,index)
            self.assertFalse((path/"2026-11.json").exists())

    def test_canonical_url(self):
        self.assertEqual(article_key("https://www.example.com/report/?utm_source=feed&b=2&a=1#headline"),
                         "example.com/report?a=1&b=2")

if __name__=="__main__":
    unittest.main()
