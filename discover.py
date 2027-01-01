import json, re, time, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import socket, ipaddress
import os

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        p=urllib.parse.urlsplit(newurl)
        if p.scheme!='https' or p.username or p.password or p.port or host(newurl)!=host(req.full_url): return None
        if not all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(p.hostname,443)): return None
        return super().redirect_request(req,fp,code,msg,headers,newurl)
opener=urllib.request.build_opener(NoRedirect())
def host(url): return (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
def read(url,domain):
    p=urllib.parse.urlsplit(url)
    if p.scheme!="https" or p.username or p.password or p.port or host(url)!=domain: raise ValueError("invalid URL")
    if not all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(p.hostname,443)): raise ValueError("nonpublic host")
    with opener.open(urllib.request.Request(url,headers={"User-Agent":"AFTransfer RSS discovery"}),timeout=4) as r:
        raw=r.read(1000001)
    if len(raw)>1000000: raise ValueError("oversized")
    return raw
class Links(HTMLParser):
    def __init__(self): super().__init__();self.urls=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="link" and a.get("type") in ("application/rss+xml","application/atom+xml") and a.get("href"): self.urls.append(a["href"])
        if tag=="a" and a.get("href") and re.search(r"(?:rss|atom|/feed)(?:[/?._-]|$)",a["href"],re.I): self.urls.append(a["href"])
LANG={"en":"English","fr":"French","es":"Spanish","it":"Italian","de":"German","pt":"Portuguese","nl":"Dutch","tr":"Turkish","pl":"Polish","ar":"Arabic","ja":"Japanese","ru":"Russian","sv":"Swedish","no":"Norwegian","da":"Danish","el":"Greek","cs":"Czech","ro":"Romanian","fi":"Finnish","hr":"Croatian","sr":"Serbian","id":"Indonesian","ko":"Korean","vi":"Vietnamese","th":"Thai","zh":"Chinese"}
def probe(domain, existing=(), language=None, extra=False, supplied=()):
    from collect import is_transfer,article_date,article_link,NOW,CLUB_SOURCES,excluded
    specialist=any(domain in ds for ds in CLUB_SOURCES.values())
    transfer_words=re.compile(r"\b(rumou?rs?|swoop|linked|interest|deal|agreement|offer|oferta|inter[eé]s|fichar|refuerzo|refor[cç]o|contrataci[oó]n|trattativa|acquisto|rinnovo|cessioni|arriv[eé]e|d[eé]part|recrue|recrutement|verpflichtung|neuzugang|ger[uü]cht|geruchten|aanwinst|overeenkomst)\b",re.I)
    deadline=time.monotonic()+float(os.environ.get("AF_PROBE_SECONDS","35"))
    for base in ("https://"+domain,"https://www."+domain):
        links=Links()
        try: links.feed(read(base,domain).decode("utf-8","replace"))
        except Exception: pass
        # Follow publisher-advertised RSS directories, not arbitrary external links.
        for directory in list(dict.fromkeys(links.urls))[:3]:
            if time.monotonic()>deadline: break
            try:
                page=urllib.parse.urljoin(base,directory)
                nested=Links()
                nested.feed(read(page,domain).decode("utf-8","replace"))
                links.urls.extend(urllib.parse.urljoin(page,u) for u in nested.urls)
            except Exception: pass
        for url in list(dict.fromkeys(list(supplied)+[urllib.parse.urljoin(base,u) for u in links.urls[:16]]+[base+"/feed/",base+"/rss.xml",base+"/rss",base+"/category/transfers/feed/",base+"/category/transfer-news/feed/",base+"/category/transfer-rumours/feed/",base+"/tag/transfer-news/feed/",base+"/transfers/feed/",base+"/mercato/feed/",base+"/category/football/feed/",base+"/rss/",base+"/feed",base+"/rss.xml/",base+"/feeds/posts/default",base+"/football/rss",base+"/sport/football/rss",base+"/rss/football",base+"/calciomercato/feed/",base+"/flux-rss",base+"/rss-feed",base+"/rss.php",base+"/rss/index.xml",base+"/atom.xml"])):
            if time.monotonic()>deadline: break
            if url.rstrip("/") in {u.rstrip("/") for u in existing}: continue
            if extra and not any(k in url.lower() for k in ("transfer","mercato","fichaj","wechsel","football","futbol","calcio")): continue
            try:
                raw=read(url,domain)
                if b"<!DOCTYPE" in raw.upper(): continue
                root=ET.fromstring(raw)
                if root.tag.split("}")[-1] not in ("rss","feed","RDF"): continue
                for e in root.iter(): e.tag=e.tag.split("}")[-1]
                channel=root.find("channel")
                lang=(root.get("{http://www.w3.org/XML/1998/namespace}lang") or (channel.findtext("language") if channel is not None else "") or "").lower().split("-")[0]
                if lang not in LANG:
                    suffix=domain.split(".")[-1]
                    lang={"uk":"en","ie":"en","au":"en","nz":"en","ng":"en","gh":"en","ke":"en","in":"en","lk":"en","np":"en","sg":"en","my":"en","us":"en","hn":"es","ni":"es","za":"en","ca":"en","at":"de","mx":"es","ar":"es","cl":"es","co":"es","uy":"es","pe":"es","pt":"pt","br":"pt","fr":"fr","it":"it","es":"es","de":"de","nl":"nl","pl":"pl","tr":"tr","gr":"el","cz":"cs","ro":"ro","fi":"fi","se":"sv","no":"no","dk":"da","hr":"hr","rs":"sr","jp":"ja","ru":"ru","id":"id","kr":"ko","vn":"vi","th":"th"}.get(suffix,"")
                if lang not in LANG and language: lang=next((k for k,v in LANG.items() if v==language),"")
                if lang not in LANG: continue
                recent=set()
                fresh=False
                for e in (root.findall(".//item")+root.findall(".//entry"))[:80]:
                    title=e.findtext("title") or ""
                    d=article_date(e)
                    link=article_link(e,url)
                    if not link.startswith("https://") or host(link)!=domain or excluded(title,link): continue
                    if d and 0<=(NOW-d).total_seconds()<14*86400 and (is_transfer(title,link) or (specialist and transfer_words.search(title))):
                        recent.add(title.lower())
                        if (NOW-d).total_seconds()<7*86400: fresh=True
                if len(recent)>=2 and fresh: return {"checked":time.time(),"feed":[domain,LANG[lang],url],"status":"validated"}
            except Exception: pass
    return {"checked":time.time(),"status":"unverified"}
def priority_batch(ordered, preferred, limit):
    """Prefer specialist hosts while reserving capacity for general publishers."""
    if limit<=0:
        return []
    first=[d for d in ordered if d in preferred][:(limit+1)//2]
    rest=[d for d in ordered if d not in preferred]
    return (first+rest+[d for d in ordered if d in preferred and d not in first])[:limit]


def main():
    from collect import FEEDS, CLUB_SOURCES, priority_hosts
    preferred=priority_hosts()
    path=Path("discovery-state.json")
    state=json.loads(path.read_text()) if path.exists() else {}
    domains=list(dict.fromkeys(Path("discovery-domains.txt").read_text().split()))
    snapshot=Path('data.json')
    previous=json.loads(snapshot.read_text()) if snapshot.exists() else {}
    known={host(f['url']) for f in previous.get('sources',[]) if f.get('status')=='reachable'}
    # Don't double down on access restrictions or rate limits. Keep these
    # endpoints visible to the regular collector with the original error.
    failed_urls={}
    for row in previous.get('sources',[]):
        domain=host(row['url'])
        if row.get('status')!='failed': continue
        if row.get('http_status') in (401,403,429):
            known.add(domain)
        else:
            failed_urls.setdefault(domain,[]).append(row['url'])
    failed=set(failed_urls)-known
    specialists={d for ds in CLUB_SOURCES.values() for d in ds}
    domains=list(dict.fromkeys(sorted(failed)+domains+sorted(preferred)))
    failed_lang={host(f["url"]):f.get("language") for f in previous.get("sources",[]) if f.get("status")=="failed"}
    candidates=[d for d in domains if d not in known and re.fullmatch(r"[a-z0-9.-]+",d) and (d in failed or not state.get(d,{}).get("feed")) and time.time()-state.get(d,{}).get("checked",0)>(86400 if d in failed else 7*86400)]
    ordered=sorted(candidates,key=lambda d:state.get(d,{}).get("checked",0))
    priority=([d for d in ordered if d in failed]+[d for d in ordered if d in specialists and d not in failed])[:48]
    limit=int(os.environ.get("AF_DISCOVERY_BATCH","120"))
    batch=priority_batch(priority+[d for d in ordered if d not in priority],preferred,limit)
    with ThreadPoolExecutor(max_workers=24) as pool:
        for d,result in zip(batch,pool.map(lambda d:probe(d,existing=failed_urls.get(d,()),language=failed_lang.get(d),
                supplied=['https://www.'+d+path for path in ('/rss/news.xml','/rss.xml','/feed/','/rss.php')] if d in failed else []),batch)):
            if result.get("feed") or not state.get(d,{}).get("feed"): state[d]=result
            else: state[d]["checked"]=result["checked"]
    # Explicit publisher URLs supplied by the editor; same validation as discovery.
    supplied=["https://feeds.bbci.co.uk/sport/football/rss.xml","https://www.theguardian.com/football/transfer-window/rss","https://talksport.com/football/transfers/feed/","https://www.caughtoffside.com/tags/transfer-news/feed/","https://www.football365.com/transfer-gossip/feed","https://www.teamtalk.com/feed","https://www.90min.com/posts.rss","https://www.skysports.com/rss/12040","https://www.eyefootball.com/rss","https://www.sportsmole.co.uk/football/transfer-talk/rss.xml","https://www.justarsenal.com/category/arsenal-transfer-rumours/feed","https://www.thisisanfield.com/liverpool-fc-transfer-rumours/feed/","https://thepeoplesperson.com/feed/","https://strettynews.com/feed/","https://cityxtra.co.uk/feed/","https://www.chelsea-news.co/feed/","https://www.spurs-web.com/feed/","https://www.themag.co.uk/feed/","https://www.football-espana.net/feed","https://football-italia.net/feed/","https://www.getfootballnewsfrance.com/feed/","https://www.getfootballnewsitaly.com/feed/","https://www.getfootballnewsgermany.com/feed/"]
    pending=[u for u in supplied if time.time()-state.get("supplied:"+u,{}).get("checked",0)>7*86400]
    def supplied_probe(u):
        return probe(host(u),language="English",supplied=[u])
    with ThreadPoolExecutor(max_workers=12) as pool:
        for u,result in zip(pending,pool.map(supplied_probe,pending)):
            state["supplied:"+u]=result
    # Separate records allow additional topical feeds from already reachable publishers.
    byhost={}
    for f in previous.get("sources",[]):
        if f.get("status")=="reachable": byhost.setdefault(host(f["url"]),[]).append(f)
    extra_domains=priority_batch([d for d in sorted(byhost,key=lambda d:state.get("extra:"+d,{}).get("checked",0)) if d and time.time()-state.get("extra:"+d,{}).get("checked",0)>2*86400],preferred,int(os.environ.get("AF_EXTRA_BATCH","24")))
    def extra_probe(d):
        urls=[f["url"] for f in byhost[d]]+[f[2] for f in FEEDS if host(f[2])==d]+[v["feed"][2] for v in state.values() if v.get("feed") and host(v["feed"][2])==d]
        return probe(d,urls,byhost[d][0].get("language"),True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for d,result in zip(extra_domains,pool.map(extra_probe,extra_domains)): 
            if result.get("feed"):
                state["feed:"+result["feed"][2]]=result
            state["extra:"+d]={"checked":time.time(),"status":"checked"}
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state,indent=2))
    tmp.replace(path)
    print("Priority publishers checked",len(preferred.intersection(batch+extra_domains)), "of",len(batch)+len(extra_domains))
    print("Candidates",len(domains),"tested",len(state),"validated",sum(bool(v.get("feed")) for v in state.values()))
if __name__=="__main__": main()
