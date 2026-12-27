import json
import unittest
from datetime import date
from pathlib import Path
from transfer_ledger import ledger, likelihood


class LedgerTests(unittest.TestCase):
    def test_income_and_spending(self):
        rows = json.loads(Path("reviewed_moves.json").read_text())["moves"][:2]
        clubs = ledger(rows)["clubs"]
        first = clubs["2022-summer"]
        self.assertEqual(first["ajax"]["income"], first["manchester-united"]["spending"])
        self.assertEqual(first["ajax"]["income"]["known"], {"EUR": 95000000})
        self.assertEqual(clubs["2025-summer"]["wolves"]["income"], {"known": {}, "undisclosed": 1})
        for bad in [dict(status="rumour"), dict(base_fee=-1), dict(announcement="https://news.example/1")]:
            with self.assertRaises(ValueError):
                ledger([dict(rows[0], **bad)])
        with self.assertRaises(ValueError):
            ledger(rows+rows)

    def test_history(self):
        cutoff = date(2026, 9, 1)
        rows = [dict(deal=str(i), observed="2026-07-01", settled="2026-08-31",
                     band="single", completed=i<12) for i in range(30)]
        rows.append(dict(rows[0], settled="2026-09-01"))
        self.assertIsNone(likelihood(rows[1:], cutoff, "single")["percent"])
        estimate = likelihood(rows, cutoff, "single")
        self.assertEqual(estimate["percent"], 40)
        low, high = estimate["interval95"]
        self.assertTrue(low < 40 < high)
        with self.assertRaises(ValueError):
            likelihood(rows+rows, cutoff, "single")

    def test_publish(self):
        import tempfile
        from transfer_ledger import publish
        with tempfile.TemporaryDirectory() as folder:
            publish(Path(folder))
            self.assertEqual(json.loads((Path(folder)/"ledger.json").read_text())["coverage"], "partial")

    def test_dashboard(self):
        from transfer_ledger import dashboard
        rows = json.loads(Path("reviewed_moves.json").read_text())["moves"][:7]
        rows[0]["player"] = "<unsafe>"
        page = dashboard(ledger(rows))
        self.assertIn("EUR 152,370,000", page)
        self.assertIn("EUR 105,500,000", page)
        self.assertIn("1 undisclosed", page)
        self.assertNotIn("<unsafe>", page)
        self.assertEqual(page.count('href="https://'), 7)

    def test_roundup(self):
        rows = json.loads(Path("reviewed_moves.json").read_text())["moves"]
        summer = ledger(rows)["clubs"]["2026-summer"]
        self.assertGreaterEqual(summer["chelsea"]["spending"]["undisclosed"], 10)
        self.assertEqual(summer["aston-villa"]["income"]["undisclosed"], 2)
        source = next(r for r in rows if r["player"]=="Emiliano Martínez")
        with self.assertRaises(ValueError):
            ledger([source,dict(source,player="EMILIANO MARTINEZ")])
        with self.assertRaises(ValueError):
            ledger([dict(source, buyer="liverpool")])
