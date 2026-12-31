import json
import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import translate


class TranslationQueue(unittest.TestCase):
    def test_separate_writers(self):
        with tempfile.TemporaryDirectory() as folder:
            original = os.getcwd()
            try:
                os.chdir(folder)
                data = Path("data.json")
                cache = Path("translation-cache.json")
                lang = next(name for code, name in translate.LANG.items() if code != "en")
                raw = json.dumps({"items": [{"title": "Oferta", "language": lang}]})
                data.write_text(raw)
                response = MagicMock()
                response.__enter__.return_value.read.return_value = b'{"translatedText":"Bid"}'
                with patch.dict(os.environ, AF_TRANSLATE_URL="https://example.invalid"), \
                     patch("urllib.request.urlopen", return_value=response) as service:
                    translate.main(cache_only=True)
                    self.assertEqual(data.read_text(), raw)
                    before = cache.read_bytes()
                    translate.main(apply_only=True)
                    service.assert_called_once()
                    self.assertEqual(before, cache.read_bytes())
                    self.assertEqual(json.loads(data.read_text())["items"][0]["title_en"], "Bid")
            finally:
                os.chdir(original)
