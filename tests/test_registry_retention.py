import json
import tempfile
import unittest
from pathlib import Path

from club_snapshots import update_registry


class RegistryRetention(unittest.TestCase):
    def test_quiet_player_survives_large_registry_refresh(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'registry.json'
            entries = {str(i): {'display_name': 'Jack Smith', 'last_report': '2026-12-01'}
                       for i in range(10000)}
            entries['older player'] = {'display_name': 'Older Player',
                                       'last_report': '2025-01-01',
                                       'aliases': ['Older Player']}
            path.write_text(json.dumps(entries))
            update_registry([], path)
            saved = json.loads(path.read_text())
            self.assertEqual(len(saved), 10001)
            self.assertEqual(saved['older player']['aliases'], ['Older Player'])
