"""Fetch a bounded batch of publisher articles, respecting robots.txt."""
import json, time, socket, ipaddress
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser
from article_extract import extract
from club_snapshots import classify
from history import read_archive, write_archive, parse_date, article_key
from datetime import datetime, timezone, timedelta

AGENT='AFTransferIntelligence'
CACHE=Path('article-cache.json')
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=build_opener(NoRedirect())
def safe(url):
    u=urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (None,443): return False
    return all(ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM))
def fetch(url,limit):
    if not safe(url): raise ValueError('Unsafe URL')
    with opener.open(Request(url,headers={'User-Agent':AGENT}),timeout=5) as r:
        return r.read(limit).decode('utf-8','replace')
def main():
    p=Path('data.json')
    data=json.loads(p.read_text())
    cache=json.loads(CACHE.read_text()) if CACHE.exists() else {}
    roster=[]
    # Official FPL roster: stable season-scoped IDs and dated club membership.
    try:
        payload=json.loads(fetch('https://fantasy.premierleague.com/api/bootstrap-static/',8000000))
        teams={t['id']:t['name'] for t in payload['teams']}
        for p in payload['elements']:
            name=' '.join((p['first_name']+' '+p['second_name']).split())
            roster.append(dict(player_id='fpl:2026-27:'+str(p['id']),name=name,aliases=list({name,p['web_name']}),current_club=teams.get(p['team']),source='official_fpl',observed_at=datetime.now(timezone.utc).isoformat()))
    except (OSError,ValueError,KeyError,TypeError):
        pass
    now=time.time()
    cache={k:v for k,v in cache.items() if now-v.get('checked',0)<14*86400}
    historical, manifest=read_archive(Path('history'))
    cutoff=datetime.now(timezone.utc)-timedelta(days=7)
    recent=[r for r in historical if parse_date(r.get('date')) and parse_date(r['date'])>=cutoff]
    live=data.get('items',[])
    # Alternate live and historical work so neither queue starves.
    from itertools import zip_longest
    rows=[r for pair in zip_longest(live,recent) for r in pair if r is not None]
    rows.sort(key=lambda r: (bool(cache.get(r.get('url',''),{}).get('player')), bool(r.get('possible_players'))))
    robots={}; attempted=0; hosts=set()
    for row in rows:
        if row.get('kind')!='transfer': continue
        url=row.get('url','')
        entry=cache.get(url)
        if not entry or ((not entry.get('player') or 'headings' not in entry or 'snippet' not in entry) and now-entry['checked']>86400):
            if attempted>=12: continue
            host=urlsplit(url).hostname
            if not host or host in hosts: continue
            hosts.add(host); attempted+=1
            entry=dict(entry or {},checked=now)
            try:
                if not safe(url): continue
                origin='https://'+host
                if origin not in robots:
                    rp=RobotFileParser()
                    rp.parse(fetch(origin+'/robots.txt',65536).splitlines())
                    robots[origin]=rp
                if robots[origin].can_fetch(AGENT,url):
                    time.sleep(1)
                    result=extract(fetch(url,1000000),roster)
                    entry['snippet']=result.get('snippet','')
                    if result.get('player'):
                        entry.update(player=result['player'],evidence=['official_roster_article'] if result.get('identity') else ['article_role'] if result.get('role_player')==result.get('player') else ['structured_article'],identity=result.get('identity'))
                        entry['headings']=[h[:500] for h in result.get('headings',[])[:8]]
            except (OSError,ValueError): pass
            cache[url]=entry
        if entry.get('player'):
            row['possible_players']=[entry['player']]
            row['player_evidence']=entry['evidence']
            if entry.get('identity'): row['player_identity']=entry['identity']
    tmp=CACHE.with_suffix('.tmp')
    tmp.write_text(json.dumps(cache,ensure_ascii=False))
    tmp.replace(CACHE)
    # Apply cached evidence to all copies, including those skipped by the request budget.
    for row in rows:
        entry=cache.get(row.get('url',''),{})
        if entry.get('snippet'):
            row['snippet']=entry['snippet']
            row['snippet_type']='publisher_description'
        if entry.get('player'):
            row['possible_players']=[entry['player']]
            row['player_evidence']=entry['evidence']
            if entry.get('identity'): row['player_identity']=entry['identity']
            headline=classify(row)
            inferred={classify(dict(row,title=h)) for h in entry.get('headings',[])}
            inferred.discard(('unclassified','unclassified'))
            if headline==('unclassified','unclassified') and len(inferred)==1:
                direction,kind=inferred.pop()
                row['article_direction']=direction
                row['article_report_type']=kind
    if manifest and recent:
        write_archive(Path('history'),historical,parse_date(manifest['updated']),manifest)
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    tmp.replace(p)
if __name__=='__main__': main()
