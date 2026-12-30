"""Prospective 60-day transfer observations. Never settle from missing news."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit


def capture(feeds, route, now, path=Path("transfer-observations.json")):
    saved=json.loads(path.read_text()) if path.exists() else {}
    if not isinstance(saved,dict):
        raise ValueError("Invalid observations")
    first={}
    # Restore missing bylines for early captures only on exact article and timestamp.
    authors={}
    for feed in feeds.values():
        for item in feed.get('items',[]):
            author=str(item.get('author') or '').strip().casefold()
            if not author or len(author)>120:
                continue
            try:
                link=urlsplit(item['url'])._replace(query='',fragment='').geturl()
                at=datetime.fromisoformat(item['date'].replace('Z','+00:00')).astimezone(timezone.utc).isoformat()
                authors.setdefault((item.get('player_id'),link,at),set()).add(author)
            except (TypeError,KeyError,ValueError,AttributeError):
                continue
    updated=False
    for row in saved.values():
        hits=authors.get((row.get('player_id'),row.get('source'),row.get('reported_at')),set())
        if 'byline' not in row and len(hits)==1:
            row['byline']=next(iter(hits))
            updated=True
    for club,feed in feeds.items():
        for item in feed.get("items",[]):
            if item.get("direction")!="arrival" or item.get("kind")!="transfer":
                continue
            player=item.get("player_id") or ""
            if not isinstance(player,str) or not re.fullmatch(r"(?:wikidata:Q[1-9]\d*|fpl:20\d\d-\d\d:[1-9]\d*)",player):
                continue
            try:
                at=datetime.fromisoformat(item["date"].replace("Z","+00:00"))
                if not timedelta(0)<=now-at<=timedelta(days=2):
                    continue
                link=urlsplit(item["url"])
                if link.scheme!="https" or not link.hostname or link.username or link.password:
                    continue
                if re.search(r"\b(confirmed|official|signed|completes|completed|joins|loan|permanent deal done)\b",item["title"],re.I):
                    continue
                sides=route(item,now)
                sellers=[s for s,d in sides.items() if d=="departure"]
                if len(sellers)!=1 or sides.get(club)!="arrival" or len(sides)!=2:
                    continue
            except (TypeError,KeyError,ValueError,AttributeError):
                continue
            seller=sellers[0]
            key=f"{player}|{seller}|{club}"
            if key in saved:
                continue
            url=link._replace(query="",fragment="").geturl()
            row=dict(player_id=player,seller=seller,buyer=club,source=url,reported_at=at.astimezone(timezone.utc).isoformat(),
                     observed=now.isoformat(),review_after=(now+timedelta(days=60)).isoformat(),
                     status="awaiting_review", byline=str(item.get("author") or "").strip().casefold()[:120])
            if key not in first or (row["reported_at"],url)<(first[key]["reported_at"],first[key]["source"]):
                first[key]=row
    saved.update(first)
    if first or updated or not path.exists():
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(saved,sort_keys=True,indent=2)+"\n")
        tmp.replace(path)
    print("Transfer observations:",len(saved),"new:",len(first))
    return saved
