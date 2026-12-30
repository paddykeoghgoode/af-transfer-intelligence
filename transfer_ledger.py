"""Reviewed permanent transfers only. RSS is never a confirmation source."""
import json
import math
import unicodedata
import re
from datetime import date, datetime, timezone
from pathlib import Path
from html import escape
from urllib.parse import urlsplit

OFFICIAL = {"www.manutd.com": "manchester-united", "english.ajax.nl": "ajax",
            "www.mancity.com": "manchester-city", "www.liverpoolfc.com": "liverpool",
            "www.chelseafc.com": "chelsea"}
ROUNDUPS = {"https://www.manutd.com/en/news/uniteds-summer-transfers-ins-and-outs",
            "https://www.chelseafc.com/en/news/article/summer-transfers-2026-all-the-chelsea-ins-outs-and-new-contracts-so-far"}


LEGACY_HOSTS = set(OFFICIAL)
OFFICIAL.update({"www.arsenal.com":"arsenal","www.avfc.co.uk":"aston-villa",
                 "www.brightonandhovealbion.com":"brighton"})


def ledger(rows):
    clubs, seen, links = {}, set(), set()
    for r in rows:
        src, dst = r["seller"], r["buyer"]
        window = r["window"]
        url = urlsplit(r["announcement"])
        player = "".join(c for c in unicodedata.normalize("NFKD", r["player"].casefold()) if c.isalnum())
        key = window, player, src
        link = url.netloc, url.path.rstrip("/"), player if r["announcement"] in ROUNDUPS else ""
        if (r["status"] != "completed" or not player or url.fragment or url.query
                or not re.fullmatch(r"20[0-9]{2}-(winter|summer)", window)
                or not all(re.fullmatch("[a-z0-9-]+", c) for c in (src, dst))
                or src == dst or key in seen or link in links
                or url.scheme != "https" or not url.path.strip("/")
                or OFFICIAL.get(url.netloc) not in (src, dst)):
            raise ValueError("Invalid or duplicate reviewed transfer")
        seen.add(key)
        links.add(link)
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


def dashboard(data):
    def name(slug):
        return escape(slug.replace("-", " ").title())

    def amounts(row):
        if not row:
            return "—"
        values = [f"{c} {v:,}" for c,v in sorted(row["known"].items()) if v or not row["undisclosed"]]
        if row["undisclosed"]:
            values.append(f'{row["undisclosed"]} undisclosed')
        return "<br>".join(values)

    page = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Confirmed transfers | Attacking Football</title>
<style>body{font:1rem/1.5 system-ui;color:#12243a;max-width:52rem;margin:auto;padding:1rem}
header{border-top:5px solid #08795c}a{color:#05664f}table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:.6rem;border-bottom:1px solid #dfe6ee}thead{background:#10263b;color:white}
li{margin:.75rem 0}section{margin:2rem 0}div{overflow:auto}summary{cursor:pointer;font-weight:700}
@media(max-width:500px){table{font-size:.83rem}th,td{padding:.35rem}}</style>
<body><header><a href="../../">Attacking Football</a><h1>Confirmed transfers</h1>
<p>Selected permanent moves only. These figures cover the deals listed here.
Fees exclude conditional add-ons. A dash means no recorded deal on that side.
Undisclosed means the source gives no exact base fee. These moves are excluded from fee totals.</p></header>''']
    if data.get("generated_at"):
        stamp = datetime.fromtimestamp(data["generated_at"], timezone.utc)
        page.append(f'<p>Dashboard generated {stamp:%d %b %Y %H:%M} UTC. Coverage is partial.</p>')
    for window in sorted(data["clubs"], key=lambda w: (w[:4], w.endswith("summer")), reverse=True):
        deals = [r for r in data["transfers"] if r["window"] == window]
        disclosed = sum(r["base_fee"] is not None for r in deals)
        page.append(f'<section><h2>{name(window)}</h2>'
                    f'<p>Known base fees for {disclosed} of {len(deals)} listed moves. '
                    f'Undisclosed: {len(deals)-disclosed}.</p><div><table><thead><tr><th>Club</th>'
                    '<th>Spending</th><th>Income</th><th>Balance of listed deals</th></tr></thead><tbody>')
        for club, row in sorted(data["clubs"][window].items()):
            balance = "Unavailable"
            currencies = {c for side in row.values() for c in side["known"]}
            if len(currencies) == 1 and not any(side["undisclosed"] for side in row.values()):
                currency = currencies.pop()
                spend = row.get("spending", {}).get("known", {}).get(currency, 0)
                income = row.get("income", {}).get("known", {}).get(currency, 0)
                label = "Net spend" if spend >= income else "Net income"
                balance = f"{label} {currency} {abs(spend-income):,}"
            page.append(f'<tr><th scope="row">{name(club)}</th><td>{amounts(row.get("spending"))}</td>'
                        f'<td>{amounts(row.get("income"))}</td><td>{balance}</td></tr>')
        page.append('</tbody></table></div><details open><summary>Deals and club announcements</summary><ul>')
        for r in deals:
            fee = "Free transfer" if r["base_fee"] == 0 else "Undisclosed" if r["base_fee"] is None else f'{r["currency"]} {r["base_fee"]:,}'
            page.append(f'<li><a href="{escape(r["announcement"])}">{escape(r["player"])}</a>'
                        f' · {name(r["seller"])} → {name(r["buyer"])} · {fee}</li>')
        page.append('</ul></details></section>')
    return "".join(page) + '</body></html>'


def publish(dest):
    data = json.loads(Path(__file__).with_name("reviewed_moves.json").read_text())
    output = ledger(data["moves"])
    output["generated_at"] = int(datetime.now(timezone.utc).timestamp())
    output["cohorts"] = {band: likelihood(data["outcomes"], date.today(), band)
                         for band in ("single", "corroborated")}
    dest.mkdir(exist_ok=True, parents=True)
    tmp = dest/"ledger.tmp"
    tmp.write_text(json.dumps(output, allow_nan=False))
    tmp.replace(dest/"ledger-expanded.json")
    # Earlier WordPress releases reject the whole document for an unknown host.
    legacy=ledger([r for r in data["moves"] if urlsplit(r["announcement"]).hostname in LEGACY_HOSTS])
    legacy.update(generated_at=output["generated_at"],cohorts=output["cohorts"])
    tmp.write_text(json.dumps(legacy, allow_nan=False))
    tmp.replace(dest/"ledger.json")
    tmp.write_text(dashboard(output), encoding="utf-8")
    tmp.replace(dest/"index.html")
