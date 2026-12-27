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
            snapshot = json.loads((Path(folder)/"ledger.json").read_text())
            self.assertGreater(snapshot["generated_at"], 0)
            self.assertIn("Dashboard generated", (Path(folder)/"index.html").read_text())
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

    def test_window_balance(self):
        from transfer_ledger import dashboard
        rows = json.loads(Path("reviewed_moves.json").read_text())["moves"]
        summer = rows[0]
        winter = dict(rows[2], window="2022-winter")
        page = dashboard(ledger([winter, summer]))
        self.assertLess(page.index("2022 Summer"), page.index("2022 Winter"))
        self.assertIn("Net spend EUR 95,000,000", page)
        self.assertIn("Net income EUR 95,000,000", page)
        for changes in (dict(currency="GBP"), dict(currency=None, base_fee=None)):
            page = dashboard(ledger([summer, dict(rows[2], **changes)]))
            self.assertEqual(page.count("<td>Unavailable</td>"), 2)

    def test_roundup(self):
        rows = json.loads(Path("reviewed_moves.json").read_text())["moves"]
        summer = ledger(rows)["clubs"]["2026-summer"]
        self.assertGreaterEqual(summer["chelsea"]["spending"]["undisclosed"], 10)
        self.assertEqual(summer["aston-villa"]["income"]["undisclosed"], 3)
        source = next(r for r in rows if r["player"]=="Emiliano Martínez")
        with self.assertRaises(ValueError):
            ledger([source,dict(source,player="EMILIANO MARTINEZ")])
        with self.assertRaises(ValueError):
            ledger([dict(source, buyer="liverpool")])

    def test_united_roundup(self):
        rows = json.loads(Path("reviewed_moves.json").read_text())["moves"]
        clubs = ledger(rows)["clubs"]
        united = clubs["2026-summer"]["manchester-united"]
        self.assertEqual(united["spending"], {"known": {"GBP": 0}, "undisclosed": 5})
        self.assertEqual(united["income"], {"known": {"GBP": 0}, "undisclosed": 13})
        self.assertEqual(clubs["2023-summer"]["west-ham-united"]["spending"]["known"]["EUR"], 81000000)
        self.assertFalse(any(r["player"] in ("Andre Onana", "Jadon Sancho") and r["window"] == "2026-summer" for r in rows))
        self.assertIsNone(next(r for r in rows if r["player"] == "Mika Godts")["base_fee"])
        from transfer_ledger import dashboard
        page = dashboard(ledger(rows))
        united_row = next(part for part in page.split("<tr>") if ">Manchester United</th>" in part)
        self.assertNotIn("GBP 0", united_row.split("</tr>")[0])
        self.assertIn("Free transfer", page)

    def test_reviewed_base_fees(self):
        from transfer_ledger import dashboard
        rows = json.loads(Path("reviewed_moves.json").read_text())["moves"]
        data = ledger(rows)
        ajax = data["clubs"]["2022-summer"]["ajax"]
        self.assertEqual(ajax["spending"]["known"], {"EUR": 41250000})
        self.assertIn("Net income EUR 111,120,000", dashboard(data))
        self.assertEqual(data["clubs"]["2026-winter"]["lazio"]["spending"]["known"]["EUR"], 16850000)
        self.assertIn("Known base fees for 1 of 2 listed moves. Undisclosed: 1.", dashboard(ledger([rows[1], next(r for r in rows if r["player"]=="Oscar Gloukh")])))

    def test_city_ledger(self):
        rows = json.loads(Path("reviewed_moves.json").read_text())["moves"]
        summer = ledger(rows)["clubs"]["2026-summer"]
        self.assertGreaterEqual(summer["manchester-city"]["income"]["undisclosed"], 3)
        self.assertGreaterEqual(summer["leeds-united"]["spending"]["undisclosed"], 1)
        self.assertEqual([r["buyer"] for r in rows if r["player"]=="Pierce Charles"], ["manchester-city"])
