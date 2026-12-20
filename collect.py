import concurrent.futures as cf
import datetime as dt
import email.utils
import hashlib
import json
import re
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

FEEDS = [
("BBC Sport","English","https://feeds.bbci.co.uk/sport/football/rss.xml"),
("The Guardian","English","https://www.theguardian.com/football/rss"),
("The Peoples Person","English","https://thepeoplesperson.com/feed/"),
("United in Focus","English","https://www.unitedinfocus.com/feed/"),
("Stretty News","English","https://strettynews.com/feed/"),
("Football Italia","English","https://football-italia.net/feed/"),
("Get French Football News","English","https://www.getfootballnewsfrance.com/feed/"),
("Afrik-Foot","French","https://www.afrik-foot.com/feed"),
("Foot Mercato","French","https://www.footmercato.net/feed"),
("Fussball Transfers","German","https://www.fussballtransfers.com/feed"),
("Fichajes","Spanish","https://www.fichajes.net/rss.xml"),
("Calciomercato","Italian","https://www.calciomercato.com/rss"),
("Africafoot","French","https://africafoot.com/feed/"),
("Sport Witness","English","https://sportwitness.co.uk/feed/"),
]
CLUBS = {"Manchester United":r"manchester united|man utd|man united|manchester utd","Arsenal":r"\barsenal\b","Liverpool":r"\bliverpool\b","Chelsea":r"\bchelsea\b","Real Madrid":r"real madrid","Barcelona":r"\bbarcelona\b|\bbarça\b","AC Milan":r"\bac milan\b|\bmilan\b","Juventus":r"\bjuventus\b","Bayern Munich":r"\bbayern\b","Manchester City":r"manchester city|man city","Tottenham":r"tottenham|\bspurs\b","Newcastle United":r"newcastle"}
TRANSFER = re.compile(r"transfer|signing|signs|loan|bid|mercato|transfert|fichaj|traspas|calciomercato|cessione|prestito|wechsel|verpflicht|contrata|empréstimo|negotiat|target",re.I)
NOW = dt.datetime.now(dt.timezone.utc)
def date(s):
    try:
        try: d=email.utils.parsedate_to_datetime(s)
        except Exception: d=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
        if d.tzinfo is None: return None
        return d.astimezone(dt.timezone.utc)
    except Exception: return None
def fetch(feed):
    name,lang,url=feed
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"AFTransferPrototype/0.2 (RSS reader)"})
        with urllib.request.urlopen(req,timeout=12) as r: raw=r.read(2000001)
        if len(raw)>2000000 or b"<!DOCTYPE" in raw.upper(): raise ValueError("unsafe or oversized XML")
        root=ET.fromstring(raw)
        for e in root.iter(): e.tag=e.tag.split("}")[-1]
        rows=[]
        for e in (root.findall(".//item")+root.findall(".//entry"))[:80]:
            title=(e.findtext("title") or "").strip()
            link=e.findtext("link") or next((x.get("href","") for x in e.findall("link") if x.get("rel","alternate")=="alternate"),"")
            d=date(e.findtext("pubDate") or e.findtext("published") or e.findtext("updated") or "")
            if not title or not link.startswith("https://") or not d or not NOW-dt.timedelta(days=3)<=d<=NOW+dt.timedelta(minutes=10): continue
            clubs=[c for c,p in CLUBS.items() if re.search(p,title,re.I)]
            if not clubs and name in ("The Peoples Person","United in Focus","Stretty News"): clubs=["Manchester United"]
            if not clubs: continue
            u=urllib.parse.urlsplit(link)
            canonical=urllib.parse.urlunsplit((u.scheme,u.netloc,u.path,u.query,""))
            for club in clubs:
                rows.append(dict(id=hashlib.sha256((canonical+club).encode()).hexdigest()[:20],title=title,club=club,language=lang,source=name,kind="transfer" if TRANSFER.search(title) else "news",url=canonical,date=d.isoformat()))
        return rows,dict(title=name,language=lang,url=url,status="reachable",reports=len(rows))
    except Exception as e:
        print(name,type(e).__name__,str(e)[:150])
        return [],dict(title=name,language=lang,url=url,status="failed",reports=0)
def main():
    with cf.ThreadPoolExecutor(max_workers=5) as pool: results=list(pool.map(fetch,FEEDS))
    sources=[s for _,s in results]
    if not any(s["status"]=="reachable" for s in sources): raise SystemExit("All feeds failed; preserving existing data")
    path=Path("data.json")
    old=json.loads(path.read_text()) if path.exists() else {}
    rows={} 
    for x in ([] if old.get("demo") else old.get("items",[]))+[x for batch,_ in results for x in batch]:
        d=date(x.get("date",""))
        if d and NOW-dt.timedelta(days=3)<=d<=NOW+dt.timedelta(minutes=10): rows[x["id"]]=x
    seen=set(); items=[]
    for x in sorted(rows.values(),key=lambda x:x["date"],reverse=True):
        key=(x["club"],re.sub(r"\W+"," ",x["title"].lower()).strip())
        if key not in seen: items.append(x);seen.add(key)
    path.write_text(json.dumps(dict(demo=False,updated=NOW.isoformat(),items=items[:1500],sources=sources),ensure_ascii=False,indent=2))
    print(len(items),"reports;",sum(s["status"]=="reachable" for s in sources),"reachable feeds")
if __name__=="__main__": main()
