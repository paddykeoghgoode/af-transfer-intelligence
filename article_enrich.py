"""Fetch a bounded batch of publisher articles, respecting robots.txt."""
import json, time, socket, ipaddress
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser
from article_extract import extract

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
    now=time.time()
    cache={k:v for k,v in cache.items() if now-v.get('checked',0)<14*86400}
    robots={}; attempted=0; hosts=set()
    for row in data.get('items',[]):
        if row.get('kind')!='transfer': continue
        url=row.get('url','')
        entry=cache.get(url)
        if not entry or (not entry.get('player') and now-entry['checked']>86400):
            if attempted>=12: continue
            host=urlsplit(url).hostname
            if not host or host in hosts: continue
            hosts.add(host); attempted+=1
            entry={'checked':now}
            try:
                if not safe(url): continue
                origin='https://'+host
                if origin not in robots:
                    rp=RobotFileParser()
                    rp.parse(fetch(origin+'/robots.txt',65536).splitlines())
                    robots[origin]=rp
                if robots[origin].can_fetch(AGENT,url):
                    time.sleep(1)
                    result=extract(fetch(url,1000000))
                    if result.get('player'):
                        entry.update(player=result['player'],evidence=['structured_article'])
            except (OSError,ValueError): pass
            cache[url]=entry
        if entry.get('player'):
            row['possible_players']=[entry['player']]
            row['player_evidence']=entry['evidence']
    tmp=CACHE.with_suffix('.tmp')
    tmp.write_text(json.dumps(cache,ensure_ascii=False))
    tmp.replace(CACHE)
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
