"""Reported events for a single named player. Club tags are never evidence."""
from collections import defaultdict
import json
import re
from urllib.parse import urlsplit
from history import article_key, atomic_write, parse_date

# Match a buyer, player and event together. A rejection must identify the
# bidding side, otherwise the selling club could be mistaken for the buyer.
BUYER = r'(?P<buyer>@\d+)'
SELLER = r'(?P<seller>@\d+)'
PRICE = r'(?:[£€$]\s*\d+(?:[.,]\d+)?\s*(?:million|m|bn|billion|k))'
VALUE = r'(?:(?P<value>' + PRICE + r')[ -]+)?'
BID = r"(?:an? |the )?(?:improved |revised |second |third )?" + VALUE + r"(?:bid|offer)"
PREFIX = BUYER + r"(?: have| has| are| is)?(?: reportedly)? "
PLAYER = r"(?:the signing of )?#player#"
RULES = [
    ('Bid rejected', SELLER + r" (?:has |have )?(?:rejects?|rejected|turns? down|turned down|knocks? back) " + BUYER + r"(?:'s)? " + BID + r" for #player#"),
    ('Bid rejected', SELLER + r" (?:has |have )?(?:rejects?|rejected|turns? down|turned down) " + BID + r" from " + BUYER + r" for #player#"),
    ('Bid rejected', BUYER + r"'s " + BID + r" for #player# (?:has been |was |is )?(?:rejected|turned down|knocked back)(?: by " + SELLER + r")?"),
    ('Bid rejected', PREFIX + r"(?:see|sees|saw|had|have) " + BID + r" for #player# rejected"),
    ('Bid rejected', PREFIX + r"(?:bid|offer) (?:of )?(?P<value>" + PRICE + r") for #player# (?:has been |was |is )?rejected"),
    ('Talks stalled', BUYER + r" (?:transfer )?talks (?:for|over|to sign) #player# (?:have )?(?:collapsed?|break down|broken down|stall(?:ed)?)"),
    ('Personal terms', r"#player# (?:has )?agree(?:s|d)? personal terms with " + BUYER),
    ('Personal terms', PREFIX + r"agree(?:s|d)? personal terms with #player#"),
    ('Preliminary agreement', PREFIX + r"reach(?:es|ed)? (?:an? )?['“]?preliminary agreement['”]? (?:for|to sign) #player#"),
    ('Agreement reported', PREFIX + r"agree(?:s|d)? (?:an? )?(?:fee of|deal worth) (?P<value>" + PRICE + r")(?: with " + SELLER + r")? (?:to sign|for) #player#"),
    ('Agreement reported', PREFIX + r"(?:agree(?:s|d)? (?:an? )?" + VALUE + r"(?:deal|fee)|reach(?:es|ed)? (?:an )?agreement)(?: with " + SELLER + r")? (?:for|to sign) #player#"),
    ('Agreement reported', SELLER + r" (?:have |has )?accept(?:s|ed)? " + BUYER + r"(?:'s)? " + BID + r" for #player#"),
    ('Bid standing', BUYER + r"'s " + BID + r" for #player# (?:remains|is still) on the table"),
    ('Bid reported', PREFIX + r"(?:submit(?:s|ted)?|table[ds]?|makes?|made) " + BID + r" for " + SELLER + r"'s #player#"),
    ('Bid reported', PREFIX + r"(?:submit(?:s|ted)?|table[ds]?|launch(?:es|ed)?|makes?|made|lodge[ds]?) " + BID + r" for #player#"),
    ('Bid reported', PREFIX + r"(?:bid|bids|offer|offers) (?P<value>" + PRICE + r") for #player#"),
    ('Talks', PREFIX + r"(?:in|open(?:s|ed)?|begin[s]?|began|hold[s]?|held|start(?:s|ed)?|enter(?:s|ed)?) (?:advanced |preliminary |initial |transfer )?(?:talks|negotiations)(?: with " + SELLER + r")? (?:to sign|for|over) #player#"),
    ('Talks', r"#player# (?:is )?in (?:advanced )?talks with " + BUYER),
    ('Medical', r"#player# (?:passes|passed|completes|undergoes) (?:a )?medical (?:with|at) " + BUYER),
    ('Signing reported', PREFIX + r"(?:announce[s]? the signing of|complete[s]? the signing of|signed|signs?) #player#"),
    ('Signing reported', r"#player# (?:has signed for|signs for|joins|joined) " + BUYER),
    ('Reported link', r"#player# (?:has been |is )?offered to " + BUYER),
    ('Reported link', PREFIX + r"(?:heavily )?linked with #player#"),
    ('Reported link', PREFIX + r"(?:been )?linked with (?:a )?(?:surprise |january |summer )?move for " + SELLER + r"(?:'s)? (?:midfielder|forward|defender|winger|goalkeeper|striker) #player#"),
    ('Interest', PREFIX + r"(?:remain[s]? interested in|eyeing (?:a )?move to sign|in the market for|targeting) #player#"),
    ('Interest', PREFIX + r"(?:interested in|target[s]?|tracking|monitoring|eyeing|keen on|want[s]? to sign) (?:signing )?" + SELLER + r"'s (?:[a-z-]+ ){0,2}#player#"),
    ('Agreement reported', SELLER + r" (?:has |have )?agree(?:s|d)? to sell #player# to " + BUYER),
    ('Interest', PREFIX + r"(?:target[s]?|shortlist(?:s|ed)?|track[s]?|monitor[s]?|show[s]? interest in|express(?:es|ed)? interest in) " + PLAYER),
    ('Interest', r"#player# (?:is )?(?:a |one of )?" + BUYER + r"(?:'s)? (?:main |top |transfer ){0,2}targets?"),
]
PATTERNS = [(label, re.compile(r'(?<!\w)' + pattern + r"(?!\w)")) for label, pattern in RULES]
UNCERTAIN = re.compile(r"\?|\b(?:if|may|might|could|would|should|will|must|not|never|no|unlikely|yet to|expected to|set to|preparing|considering|planning|urged|denies|denied|deny|rumour debunked|last summer|last year|previously|recalls?|round.up|reportedly false)\b|n't\b")
EXTRA = re.compile(r"\b(?:add.ons?|bonus|wages?|salary|per week|per year|valuation|worth up to|release clause|market value)\b|/wk")

def parse_event(line, clubs):
    """The input is one normalized clause with the subject and clubs masked."""
    if UNCERTAIN.search(line) or line.count('#player#') != 1:
        return
    for stage, pattern in PATTERNS:
        match = pattern.search(line)
        if not match:
            continue
        fields = match.groupdict()
        buyer = clubs[fields['buyer']]
        seller = clubs.get(fields.get('seller'))
        if not seller and stage!='Bid rejected':
            origin = re.match(r' from (@\d+)(?!\w)', line[match.end():])
            if origin:
                seller = clubs[origin[1]]
        if re.search(r'\b(?:in (?:the )?(?:summer|winter|january|july|august)|back in|ago|20[12]\d)\b', line) and stage=='Signing reported':
            return
        if re.search(r'\b(?:to stay|to remain|new contract|contract extension)\b', line):
            return
        if buyer == seller or set(clubs.values()) - {buyer, seller}:
            return
        if stage not in ('Bid rejected', 'Talks stalled') and re.search(
                r'\b(?:rejected|turned down|failed|withdrawn|collapsed|broken down|stalled|off the table|refused)\b', line):
            return
        value = fields.get('value')
        event = dict(club=buyer, stage=stage)
        if seller:
            event['origin'] = seller
        qualified = re.search(r"\b(?:up to|around|including|plus|approx(?:imately)?|over|at least|nearly)\b",line)
        if value and not qualified and len(re.findall(r'[£€$]',line)) == 1 and not EXTRA.search(line):
            event['amount'] = value.replace(' ', '').replace('million','m').replace('billion','bn')
            event['amount_type'] = 'Bid' if re.search(r'\b(?:bids?|offers?)\b', match[0]) else 'Reported fee'
        return event


def write_moves(folder, items, name, extract, slug):
    """Build all pages together so the latest event survives sorting and pagination."""
    groups = defaultdict(list)
    seen = set()
    for row in items:
        key = article_key(row.get('url'))
        at = parse_date(row.get('date'))
        if not at or not key or key in seen:
            continue
        seen.add(key)
        for event in extract(row, name):
            code = slug(event['club'])
            if not code:
                continue
            report = {k: row[k] for k in ('date','url','source','title','author','title_en','language','translation_source') if row.get(k)}
            report.update(event)
            groups[code].append(report)

    summaries = []
    for code, reports in groups.items():
        reports.sort(key=lambda r: parse_date(r['date']), reverse=True)
        origins = {r['origin'] for r in reports if r.get('origin')}
        # Conflicting origins are never blended into one deal. Keep unspecified
        # origins in a separate thread when more than one seller is reported.
        threads = defaultdict(list)
        for report in reports:
            origin = report.get('origin') if len(origins)>1 else next(iter(origins), None)
            threads[origin].append(report)
        for origin, thread in threads.items():
            token = code + ('-from-' + slug(origin) if len(origins)>1 and origin else '')
            latest = thread[0]
            publishers = {urlsplit(r['url']).hostname.lower().removeprefix('www.') for r in thread}
            summary = dict(key=token, club=latest['club'], origin=origin, stage=latest['stage'],
                           latest=latest['date'], earliest=thread[-1]['date'], reports=len(thread),
                           outlets=len(publishers))
            priced = next((r for r in thread if r.get('amount')), None)
            if priced:
                summary['price'] = {k: priced[k] for k in ('date','amount','amount_type','url','stage')}
            summaries.append(summary)
            for i in range(0,len(thread),100):
                part = dict(schema=1, key=token, items=thread[i:i+100])
                atomic_write(folder / f'move-{token}-{i//100+1}.json', json.dumps(part,ensure_ascii=False).encode())
    return sorted(summaries, key=lambda s: parse_date(s['latest']), reverse=True)
