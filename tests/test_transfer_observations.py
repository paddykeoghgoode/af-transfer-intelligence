import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from transfer_observations import capture


class Observations(unittest.TestCase):
    def test_freeze(self):
        now=datetime(2026,12,27,tzinfo=timezone.utc)
        row=dict(direction="arrival",kind="transfer",player_id="fpl:2026-27:14",
                 title="Club linked with player",date=now.isoformat(),url="https://example.org/a?tracking=1")
        route=lambda item,t: {"a":"arrival","b":"departure"}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"sample.json"
            def feed(*items):
                return {"a":{"items":items}}
            for bad in [dict(player_id=""),dict(title="Club confirmed signing"),dict(date=(now+timedelta(hours=1)).isoformat()),dict(direction="departure")]:
                self.assertFalse(capture(feed(dict(row,**bad)),route,now,path))
            self.assertFalse(capture(feed(row),lambda item,t:dict(route(item,t),c="arrival"),now,path))
            result=capture(feed(row,row),route,now,path)
            self.assertEqual(len(result),1)
            first=next(iter(result.values()))
            self.assertEqual(first["source"],"https://example.org/a")
            later=now+timedelta(days=70)
            self.assertEqual(result,capture(feed(dict(row,date=later.isoformat(),url="https://other.example/b")),route,later,path))
            self.assertEqual(result,capture({},route,later,path))
            self.assertEqual(first["status"],"awaiting_review")
