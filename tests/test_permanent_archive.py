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

    def test_direction_on_club_and_player_pages(self):
        titles = ['Manchester United want to sign James Miller',
                  'James Miller to leave Manchester United', 'Transfer report']
        rows = [dict(self.row(i), title=title, possible_players=['James Miller'])
                for i, title in enumerate(titles)]
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)
            publish_history_indexes(rows, dest)
            for section in ('clubs', 'players'):
                page, = (dest / section).glob('*/1.json')
                items = json.loads(page.read_text())['items']
                self.assertEqual({r['direction'] for r in items},
                                 {'arrival', 'departure', 'unclassified'})
                self.assertEqual(items[0]['players'][0]['identity_status'], 'unverified')

    def test_provisional_links_exclude_authors_and_ambiguous_names(self):
        row = dict(self.row(1), author='Jay Smith',
                   possible_players=['James Miller', 'Jay Smith', 'Alex Brown', 'Oliver Jones'])
        registry = {'alex brown': {'identity_status': 'ambiguous'}}
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)
            publish_history_indexes([row, row], dest, registry)
            players = json.loads((dest / 'index.json').read_text())['players']
            self.assertEqual({p['name']: p['reports'] for p in players.values()},
                             {'James Miller': 1, 'Oliver Jones': 1})
