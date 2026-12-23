import unittest
import tempfile
import json
from pathlib import Path
from datetime import datetime, timezone
from history import merge_archive, write_archive, read_archive
from club_snapshots import publish_history_indexes

class PermanentArchiveTests(unittest.TestCase):
    def row(self,i):
        return dict(kind='transfer',club='Manchester United',url=f'https://example.com/report/{i}',date='2020-01-01T00:00:00+00:00',title='Transfer report',source='Example',possible_players=['Example Player'],player_evidence=['structured_article'])

    def test_old_reports_retained(self):
        rows=merge_archive([self.row(1)],[],datetime.now(timezone.utc))
        self.assertEqual(len(rows),1)
        with tempfile.TemporaryDirectory() as d:
            manifest=write_archive(Path(d),rows,datetime.now(timezone.utc))
            self.assertIsNone(manifest['retention_days'])
            self.assertIsNone(manifest['max_rows'])
            self.assertEqual(read_archive(Path(d))[0],rows)

    def test_pages_and_deduplication(self):
        rows=[self.row(i) for i in range(205)]
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)
            publish_history_indexes(rows+rows,dest)
            index=json.loads((dest/'index.json').read_text())
            club=index['clubs']['manchester-united']
            self.assertEqual(club['reports'],205)
            self.assertEqual(len(club['pages']),3)
            self.assertEqual(len(json.loads((dest/'clubs/manchester-united/3.json').read_text())['items']),5)
            player=next(iter(index['players'].values()))
            self.assertEqual(player['reports'],205)
            self.assertEqual(player['identity_status'],'unverified')
