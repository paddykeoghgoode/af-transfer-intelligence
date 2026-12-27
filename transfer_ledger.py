"""Reviewed permanent transfers only. RSS is never a confirmation source."""
import json
import math
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

OFFICIAL = {"www.manutd.com": "manchester-united", "english.ajax.nl": "ajax"}


def ledger(rows):
    clubs, seen, links = {}, set(), set()
    for r in rows:
        src, dst = r["seller"], r["buyer"]
        window = r["window"]
        url = urlsplit(r["announcement"])
        key = window, r["player"], src, dst
        if (r["status"] != "completed" or not r["player"].strip()
                or not re.fullmatch(r"20[0-9]{2}-(winter|summer)", window)
                or not all(re.fullmatch("[a-z0-9-]+", c) for c in (src, dst))
                or src == dst or key in seen or url.path in links
                or url.scheme != "https" or not url.path.strip("/")
                or OFFICIAL.get(url.netloc) not in (src, dst)):
            raise ValueError("Invalid or duplicate reviewed transfer")
        seen.add(key)
        links.add(url.path)
        fee, currency = r["base_fee"], r["currency"]
        if fee is None:
            if currency is not None:
                raise ValueError("Missing amount")
        elif type(fee) is not int or fee < 0 or currency not in ("GBP", "EUR", "USD"):
            raise ValueError("Invalid base fee")
        for club, side in ((src, "income"), (dst, "spending")):
            totals = clubs.setdefault(window, {}).setdefault(club, {})
            entry = totals.setdefault(side, {"known": {}, "undisclosed": 0})
            if fee is None:
                entry["undisclosed"] += 1
            else:
                amounts = entry["known"]
                amounts[currency] = amounts.get(currency, 0) + fee
    return dict(schema=1, coverage="partial", transfers=rows, clubs=clubs)


def likelihood(history, as_of, band):
    """Retrospective cohort frequency only. One frozen observation per deal."""
    seen = set()
    wins = 0
    for row in history:
        observed, settled = (date.fromisoformat(row[k]) for k in ("observed", "settled"))
        if settled >= as_of or row["band"] != band:
            continue
        if observed >= settled or type(row["completed"]) is not bool or not row["deal"] or row["deal"] in seen:
            raise ValueError("Ambiguous historical outcome")
        seen.add(row["deal"])
        wins += row["completed"]
    n = len(seen)
    result = dict(n=n, percent=None, interval95=None, status="insufficient_history")
    if n >= 30:
        p, z = wins/n, 1.96
        centre = p + z*z/(2*n)
        half = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))
        result.update(status="research", percent=round(100*p, 1),
                      interval95=[round(100*x/(1+z*z/n), 1) for x in (centre-half, centre+half)])
    return result


def publish(dest):
    data = json.loads(Path(__file__).with_name("reviewed_moves.json").read_text())
    output = ledger(data["moves"])
    output["cohorts"] = {band: likelihood(data["outcomes"], date.today(), band)
                         for band in ("single", "corroborated")}
    dest.mkdir(exist_ok=True, parents=True)
    tmp = dest/"ledger.tmp"
    tmp.write_text(json.dumps(output, allow_nan=False))
    tmp.replace(dest/"ledger.json")
