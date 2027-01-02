"""Read publisher pages in bounded host queues. Never retain body text."""
import json
import re
import time
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from article_enrich import AGENT, fetch, safe
from article_extract import ArticleParser, family_reference
from club_snapshots import (ROUTE_NEGATIVE, ROUTE_OPINION, ROUTE_MATCHER, route_canonical,
                            route_club_key, roster_key, roster_lookup, roster_names, article_targets)
from enrich import norm
from history import parse_date

VERSION = 1
BLOCK = re.compile(r"\b(?:not|no|never|denies|denied|dismissed|failed|rejected|refused|unlikely|staying|ruled out|snubs?|turns down|collapse[ds]?|ended|withdrawn|cool(?:ed)? interest|abandon(?:ed)?|off the table|rejects?|won t|isn t|would|must|should|previously|former|last summer|last season|last year|ago|loan|return|replacement|alternative|compared|better than|instead|similar to|like|injur\w*|renewal|contract extension|round up|roundup|live blog|transfer news live|predictions|quiz|ratings|opinion)\b")
INTENT = re.compile(r'\b(?:transfer|move|offers?|bid|eye|sign|signing|interested|interest|target|talks|enquir\w+|tracking|monitoring|shortlist|want|deal|pursuit|race|approach)\b')
BAD_LINK = re.compile(r'^(?:read (?:also|more|next)|also read|related|more (?:news|stories|on)|sign up|subscribe|follow us|click here|see also|you may also|about the author|recommended)\b')
DENIAL = re.compile(r'\b(?:denies|denied|no longer|rejected|not interested|no interest|withdrawn|deal off|rules? out|not pursuing|denial|dismissed|failed bid|no talks|not for sale)\b')


def blocked(text):
    return ('?' in text or BLOCK.search(roster_key(text)) or ROUTE_NEGATIVE.search(norm(text))
            or ROUTE_OPINION.search(norm(text)))


def scan(row, html, index):
    parser = ArticleParser()
    parser.feed(html[:1000000])
    parser.close()
    parser.structured_metadata()
    authors = {roster_key(a) for a in parser.authors+[row.get('author') or '']}
    lines = [p for p in parser.paragraphs if not BAD_LINK.match(roster_key(p))]
    info = {'status':'no_body' if not lines else 'no_player', 'paragraphs':len(lines)}
    title = row['title']
    lead = title+' '+(row.get('snippet') or '')
    if blocked(title) or DENIAL.search(roster_key(lead)) or row.get('evidence_type')=='opinion':
        return dict(info,status='excluded')
    named = roster_names(title,index)
    slug = roster_key(urlsplit(row['url']).path)
    buyers = {route_canonical(m[0]) for m in ROUTE_MATCHER.finditer(norm(lead))}
    found = {}
    seen = Counter()
    veto = set()
    for pos,paragraph in enumerate(lines,1):
        for sentence in re.split(r'(?<=[.!?])\s+',paragraph):
            words = roster_key(sentence)
            names = roster_names(sentence,index)
            seen.update(names)
            if DENIAL.search(words) or ROUTE_NEGATIVE.search(norm(sentence)):
                veto.update(names)
            if len(names)!=1 or len(sentence)>320 or blocked(sentence) or not INTENT.search(words):
                continue
            name = next(iter(names))
            key = roster_key(name)
            if (index.get(key)!={name} or key in authors or ' '+key+' ' not in ' '+words+' '
                    or family_reference(name,sentence) or (named and named!={name})):
                continue
            if re.search(r'\b(?:if|might|could|advised|urged|report card|fitness|recovery|dream|ideal|linked in|would be|years? ago|expected to stay)\b',words):
                continue
            targets = article_targets(row,name,[sentence])
            if len(targets)!=1:
                continue
            target = targets[0]
            # Require the story itself to be about this player or this buyer.
            anchor = name in named or ' '+key+' ' in ' '+slug+' ' or name in roster_names(lead,index)
            if not anchor and target not in buyers:
                continue
            found.setdefault((name,target),(pos,anchor))
    if seen:
        info.update(status='no_route',players=len(seen))
    if len(found)>1:
        return dict(info,status='ambiguous')
    if not found:
        return info
    (name,target),(pos,anchor) = next(iter(found.items()))
    if name in veto or (not anchor and (seen[name]<2 or len(seen)>4)):
        return dict(info,status='ambiguous')
    return dict(info,status='direct',player=name,buyer=target,paragraph=pos)


def read_host(rows, index, stop, delay=1):
    out={}
    rules=None
    error=None
    previous=0
    for row in rows:
        url=row['url']
        if time.monotonic()>=stop:
            break
        info={}
        try:
            if error:
                info={'status':error}
            elif not safe(url):
                info={'status':'unsafe_url'}
            else:
                if rules is None:
                    robot=RobotFileParser()
                    robot.parse(fetch('https://'+urlsplit(url).hostname+'/robots.txt',65536).splitlines())
                    rules=robot
                    previous=time.monotonic()
                    delay=max(delay,rules.crawl_delay(AGENT) or 0)
                    rate=rules.request_rate(AGENT)
                    if rate and rate.requests:
                        delay=max(delay,rate.seconds/rate.requests)
                if not rules.can_fetch(AGENT,url):
                    info={'status':'robots_disallowed'}
                else:
                    wait=max(0,previous+delay-time.monotonic())
                    if time.monotonic()+wait>=stop:
                        break
                    time.sleep(wait)
                    info=scan(row,fetch(url,1000000),index)
        except HTTPError as exc:
            info={'status':'http_'+str(exc.code)}
            if rules is None or exc.code in (429,503):
                error='host_deferred'
        except (OSError,ValueError,RecursionError,AssertionError):
            info={'status':'fetch_error'}
            if rules is None:
                error='host_deferred'
        previous=time.monotonic()
        out[url]=dict(info,checked=int(time.time()),version=VERSION,title=norm(row['title']))
    return out


def queue(rows,cache,now,limit,per_host):
    hosts=defaultdict(list)
    unique={}
    for row in rows:
        date=parse_date(row.get('date'))
        if (row.get('kind')!='transfer' or row.get('language')!='English' or not date
                or not timedelta(0)<=now-date<=timedelta(days=7) or not row.get('title')):
            continue
        url=row.get('url','')
        host=urlsplit(url).hostname
        if not host or not url.startswith('https://'):
            continue
        old=cache.get(url,{})
        age=now.timestamp()-old.get('checked',0)
        ttl=21600 if old.get('status') in ('host_deferred','fetch_error','http_429','http_503') else 7*86400
        if old.get('version')==VERSION and old.get('title')==norm(row['title']) and 0<=age<ttl:
            continue
        if blocked(row['title']) or row.get('evidence_type')=='opinion':
            continue
        if url not in unique:
            unique[url]=row
    def priority(r):
        return (bool(r.get('from_club') and r.get('to_club')),not bool(INTENT.search(roster_key(r['title']))),
                r['url'] in cache,-parse_date(r['date']).timestamp())
    for r in sorted(unique.values(),key=priority):
        host=urlsplit(r['url']).hostname
        if len(hosts[host])<per_host:
            hosts[host].append(r)
    result=defaultdict(list)
    for n in range(per_host):
        for host,group in hosts.items():
            if n<len(group):
                result[host].append(group[n])
                limit-=1
                if limit==0:
                    return result
    return result


def process(rows,cache,index,now,limit=60,per_host=4,seconds=75):
    groups=queue(rows,cache,now,limit,per_host)
    stop=time.monotonic()+seconds
    new={}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for batch in pool.map(lambda group:read_host(group,index,stop),groups.values()):
            new.update(batch)
    cache.update(new)
    print('Article queue outcomes',dict(Counter(x['status'] for x in new.values())),flush=True)
    return new
