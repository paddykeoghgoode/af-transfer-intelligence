import json
import tempfile
from pathlib import Path
import unittest
from collect import cached_feed,dt

class Reuse(unittest.TestCase):
    def test_exact_bytes_and_expiry(self):
        now=dt.datetime.now(dt.timezone.utc)
        record=dict(id='a',title='Transfer',club='Chelsea',source='Desk',url='https://example.org/a',kind='transfer',language='English',date=now.isoformat())
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'sample'
            old=dict(record,date=(now-dt.timedelta(days=3,minutes=1)).isoformat())
            path.write_text(json.dumps(dict(digest='a',at=now.isoformat(),latest=now.isoformat(),items=[record,old])))
            self.assertEqual(cached_feed(path,'a',now)[0],[record])
            self.assertIsNone(cached_feed(path,'b',now))
            self.assertIsNone(cached_feed(path,'a',now+dt.timedelta(hours=7)))
            path.write_text('{')
            self.assertIsNone(cached_feed(path,'a',now))
