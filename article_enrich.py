"""Fetch a bounded batch of publisher articles, respecting robots.txt."""
import json, time, socket, ipaddress, re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from collections import Counter
from urllib.robotparser import RobotFileParser
from article_extract import extract, normalise
from html import escape
from fpl_identity import identity_index
from club_snapshots import player_name, invalid_identity
from club_snapshots import classify, article_targets, roster_lookup, roster_names, roster_key, ROUTE_NEGATIVE, ROUTE_OPINION
from enrich import norm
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
def name_index(keys):
    """Shortlist aliases by first word while keeping exact punctuation and boundaries."""
    index={}
    for key in keys:
        match=re.search(r'\w+',key)
        if match:
            pattern=re.compile(r'(?<!\w)'+re.escape(key)+r'(?!\w)')
            index.setdefault(match[0],[]).append((key,pattern))
    return index

def matching_names(index,text):
    for word in set(re.findall(r'\w+',text)):
        for key,pattern in index.get(word,()):
            if pattern.search(text):
                yield key

def season_record(player,team):
    """Use only the official bootstrap already fetched for roster matching."""
    fields={'code':'code','minutes':'minutes','goals':'goals_scored','assists':'assists'}
    record={k:player.get(field) for k,field in fields.items()}
    if not all(type(v) is int and v>=0 for v in record.values()) or not record['code']:
        return {}
    if not re.fullmatch('[A-Z]{3}',team.get('short_name') or ''):
        return {}
    return dict(record,team=team['short_name'])


def intro_target(row,paragraphs,index):
    title=norm(row.get('title',''))
    if ('?' in title or ROUTE_NEGATIVE.search(title) or ROUTE_OPINION.search(title)
            or re.search(r'\b(?:roundup|live|predictions|poll|contract extension)\b',title)):
        return None
    path=roster_key(urlsplit(row.get('url','')).path)
    text=' '.join(paragraphs)
    hits=roster_names(text,index)
    named=roster_names(title,index)
    if named and not named<=hits:return None
    found=[]
    for name in hits:
        key=roster_key(name)
        if index.get(key)!={name} or key==roster_key(row.get('author','')):continue
        targets=article_targets(row,name,paragraphs)
        if targets:found.append((name,targets))
    if len(found)==1:
        name,targets=found[0]
        if (name in named or ' '+roster_key(name)+' ' in ' '+path+' ') and (not named or named=={name}):
            return name,targets
    return None


def article_priority(row):
    # Spend scarce fetches on incomplete transfer reports before routine renewals.
    title=row.get('title','')
    transfer=bool(re.search(r'\b(?:bid|striker|defender|midfielder|winger|sign|signing|shortlist|interest|target|move|loan|talks|offer|deal)\b',title,re.I))
    # Prioritise unnamed players on the live English wire. Keep the existing
    # per-host limit, request budget and interleaving between club queues.
    vague = (not row.get('player_identity') and not row.get('player_evidence')
             and (row.get('language') or '').lower() in ('english','en','en-gb','en-us') and re.search(
                 r'\b(?:(?:talks for|eyes?|targeting|pursuit of) (?:an? |£[\d.]+m |[A-Z]+ ){0,3}(?:midfielder|striker|defender|winger|forward|target|ace)|(?:striker|defender|winger) reunion|(?:PL|Premier League) ace|duo|veteran|teenager|marquee (?:summer )?signing|surprise (?:defensive )?transfer|'
                 r'(?:star|ace|striker|defender|winger|midfielder|forward|goalkeeper) (?:heads|set|as|linked|wanted))\b',
                 title, re.I))
    if (transfer and (row.get('language') or '').lower() in ('english','en','en-gb','en-us')
            and re.search(r'\b(?:talks|enquir\w+|target|pursuit|reunion|move for|approach|shortlist|interest)\b',title,re.I)
            and not (ROUTE_NEGATIVE.search(title) or ROUTE_OPINION.search(title))
            and not re.search(r'\b(?:roundup|live|poll|contract extension)\b',title,re.I)
            and not row.get('to_clubs') and not row.get('player_identity')):
        vague=True
    return (not vague, not transfer, bool(row.get('player_identity')), bool(row.get('snippet')))


def pending_articles(rows,cache,now):
    from collect import PRIORITY_CLUBS
    from itertools import zip_longest
    queues=[[],[]]
    seen=set()
    for row in rows:
        url=row.get('url')
        if not url or row.get('kind')!='transfer' or url in seen:
            continue
        seen.add(url)
        entry=cache.get(url)
        if entry and (now-entry['checked']<=86400 or
                      (entry.get('player') and 'headings' in entry and 'snippet' in entry and (entry.get('intro_checked') or entry.get('article_targets') or article_priority(row)[0]))):
            continue
        queues[int(row.get('club') not in PRIORITY_CLUBS)].append(row)
    for queue in queues:
        queue.sort(key=article_priority)
    for pair in zip_longest(*queues):
        yield from (row for row in pair if row is not None)


def main():
    started=time.monotonic()
    p=Path('data.json')
    data=json.loads(p.read_text())
    cache=json.loads(CACHE.read_text()) if CACHE.exists() else {}
    roster=cache.get('__official_roster__',{}).get('players',[])
    fresh=[]
    profile_metadata=[]
    # Official FPL roster: stable season-scoped IDs, club membership and playing position.
    try:
        payload=json.loads(fetch('https://fantasy.premierleague.com/api/bootstrap-static/',8000000))
        identities=identity_index(payload, '2026-27')
        teams={t['id']:t for t in payload['teams']}
        positions={1:'Goalkeeper',2:'Defender',3:'Midfielder',4:'Forward'}
        observed_at=datetime.now(timezone.utc).isoformat()
        for player in payload['elements']:
            if player.get('has_temporary_code'): continue
            name=' '.join((player['first_name']+' '+player['second_name']).split())
            team=teams.get(player['team'],{})
            club=team.get('name')
            aliases={name,player['web_name']}
            given=player['first_name'].split()
            if given and player['web_name'] in player['second_name'].split():
                aliases.add(given[0]+' '+player['web_name'])
            fresh.append(dict(**identities[player['id']],name=name,aliases=sorted(aliases),
                              current_club=club,position=positions.get(player.get('element_type')),
                              source='official_fpl',observed_at=observed_at))
            if club and positions.get(player.get('element_type')):
                profile_metadata.append(dict(**identities[player['id']],aliases=sorted(aliases),
                                             statistics=season_record(player,team),
                                             name=name,current_club=club,position=positions[player['element_type']],crest_url='https://resources.premierleague.com/premierleague/badges/70/t'+str(team['code'])+'.png',source='official_fpl',observed_at=observed_at))
        if fresh:
            roster=fresh
            cache['__official_roster__']=dict(players=roster,checked=time.time())
            data['player_metadata']={'source':'official_fpl','updated':observed_at,'players':profile_metadata}
    except (OSError,ValueError,KeyError,TypeError):
        pass
    registry_path=Path('player-registry.json')
    registry=json.loads(registry_path.read_text()) if registry_path.exists() else {}
    subject_index=roster_lookup(registry,datetime.now(timezone.utc))
    learned=[entry for entry in registry.values() if not invalid_identity(entry.get('display_name','')) and entry.get('identity_status')!='quarantined' and entry.get('learning_status')=='corroborated' and len(entry.get('article_sources',{}))>=2 and len(entry.get('authoritative_identities',{}))<=1]
    now=time.time()
    cache={k:v for k,v in cache.items() if now-v.get('checked',0)<14*86400}
    historical, manifest=read_archive(Path('history'))
    cutoff=datetime.now(timezone.utc)-timedelta(days=7)
    recent=[r for r in historical if parse_date(r.get('date')) and parse_date(r['date'])>=cutoff]
    live=data.get('items',[])
    # Alternate live and historical work so neither queue starves.
    from itertools import zip_longest
    rows=[r for pair in zip_longest(live,recent) for r in pair if r is not None]
    rows.sort(key=lambda r: (bool(cache.get(r.get('url',''),{}).get('player')), cache.get(r.get('url',''),{}).get('checked',0), bool(r.get('possible_players'))))
    robots={}; attempted=0; hosts=set(); enriched=Counter()
    for row in pending_articles(rows,cache,now):
        url=row.get('url','')
        entry=cache.get(url)
        if not entry or now-entry['checked']>86400:
            if attempted>=12 or time.monotonic()-started>=85: break
            host=urlsplit(url).hostname
            if not host or host in hosts: continue
            hosts.add(host); attempted+=1
            entry=dict(entry or {},checked=now,extraction_status='attempted')
            # A failed retry must not refresh old destination evidence.
            entry.pop('article_targets',None)
            entry.pop('target_headline',None)
            try:
                if not safe(url):
                    entry['extraction_status']='unsafe_url'
                    cache[url]=entry
                    continue
                origin='https://'+host
                if origin not in robots:
                    rp=RobotFileParser()
                    rp.parse(fetch(origin+'/robots.txt',65536).splitlines())
                    robots[origin]=rp
                if robots[origin].can_fetch(AGENT,url):
                    time.sleep(1)
                    author=row.get('author') or ''
                    result=extract(fetch(url,1000000),roster,learned,extra_authors=[author] if author else (),
                                   resolve_targets=lambda name, paragraphs: article_targets(row,name,paragraphs),
                                   resolve_intro=lambda paragraphs: intro_target(row,paragraphs,subject_index))
                    for key in ('player','evidence','identity'):
                        entry.pop(key,None)
                    entry['intro_checked']=True
                    if result['article_targets']:
                        entry.update(article_targets=result['article_targets'],target_headline=norm(row['title']))
                    for key in ('player','article_targets','byline','snippet'):
                        if result.get(key): enriched[key]+=1
                    entry['byline']=result.get('byline','')
                    entry['snippet']=result.get('snippet','')
                    entry['extraction_status']='player_found' if result.get('player') else 'no_player'
                    entry['headings']=[h[:500] for h in result.get('headings',[])[:8]]
                    if result.get('player'):
                        entry.update(player=result['player'],evidence=['official_roster_article'] if result.get('identity') else ['learned_registry_article'] if result.get('learned_player') else ['article_role'] if result.get('role_player')==result.get('player') else ['structured_article'],identity=result.get('identity'))
                else:
                    entry['extraction_status']='robots_disallowed'
            except HTTPError as exc:
                entry['extraction_status']='http_'+str(exc.code)
            except (OSError,ValueError) as exc:
                entry['extraction_status']='error_'+type(exc).__name__
            cache[url]=entry
        author_key=normalise(row.get('author') or '')
        if entry.get('player') and (not author_key or normalise(entry['player'])!=author_key):
            row['possible_players']=[entry['player']]
            row['player_evidence']=entry['evidence']
            if entry.get('identity'): row['player_identity']=entry['identity']
    data['article_extraction_summary']={'attempted_this_run':attempted,'found_this_run':dict(enriched),'cache_outcomes':dict(Counter(v.get('extraction_status','legacy_unknown') for k,v in cache.items() if k.startswith('https://')))}
    tmp=CACHE.with_suffix('.tmp')
    tmp.write_text(json.dumps(cache,ensure_ascii=False))
    tmp.replace(CACHE)
    print('Extracted fields on this run:',dict(enriched),flush=True)
    print('Article requests:',attempted,'elapsed seconds:',round(time.monotonic()-started),flush=True)
    # Avoid scanning every roster alias for each cached excerpt.
    def indexed(records):
        labels={}
        for i,record in enumerate(records):
            for alias in record.get('aliases',[])+[record.get('display_name','')]:
                key=normalise(alias)
                if len(key.split())>=2:labels.setdefault(key,set()).add(i)
        index=name_index(labels)
        def select(text):
            ids={i for key in matching_names(index,text) for i in labels[key]}
            return [records[i] for i in sorted(ids)]
        return select
    official_excerpt=indexed(roster)
    learned_excerpt=indexed(learned)
    # Apply cached evidence to all copies, including those skipped by the request budget.
    for row in rows:
        entry=cache.get(row.get('url',''),{})
        if not row.get('author') and entry.get('byline'):
            row['author']=entry['byline']
            row['author_source']='publisher_article'
        author=row.get('author') or ''
        author_key=normalise(author)
        if entry.get('player') and author_key and normalise(entry['player'])==author_key:
            for field in ('player','evidence','identity'):
                entry.pop(field,None)
            entry['extraction_status']='no_player'
        if entry.get('snippet') and (not entry.get('player') or invalid_identity(entry['player'])):
            excerpt=normalise(entry['snippet'])
            result=extract('<meta name="description" content="'+escape(entry['snippet'],quote=True)+'">',official_excerpt(excerpt),learned_excerpt(excerpt),extra_authors=[author] if author else ())
            if result.get('player') and not invalid_identity(result['player']):
                entry.update(player=result['player'],evidence=['official_roster_article'] if result.get('identity') else ['learned_registry_article'] if result.get('learned_player') else ['article_role'],identity=result.get('identity'))
        # A generic article description should not erase a more useful feed lead.
        if entry.get('snippet') and (not row.get('snippet') or
                (entry.get('player') and normalise(entry['player']) in normalise(entry['snippet']))):
            row['snippet']=entry['snippet']
            row['snippet_type']='publisher_description'
        if entry.get('player') and (not author_key or normalise(entry['player'])!=author_key):
            row['possible_players']=[entry['player']]
            row['player_evidence']=entry['evidence']
            if entry.get('identity'): row['player_identity']=entry['identity']
            headline=classify(row)
            # A sidebar or a different player's subheading cannot set direction.
            inferred={classify(dict(row,title=h)) for h in entry.get('headings',[])
                      if re.search(r'(?<!\w)'+re.escape(normalise(entry['player']))+r'(?!\w)',normalise(h))}
            inferred.discard(('unclassified','unclassified'))
            if headline==('unclassified','unclassified') and len(inferred)==1:
                direction,kind=inferred.pop()
                row['article_direction']=direction
                row['article_report_type']=kind
    # Resolve existing named reports even when publisher fetching is unavailable.
    aliases={}
    for identity in roster:
        for alias in identity.get('aliases',[]):
            key=normalise(alias)
            if len(key.split())>=2:
                aliases.setdefault(key,{})[identity['player_id']]=identity
    # Resolve unique official full-name aliases directly from report text.
    official_keys=set(aliases)
    wiki_path=Path('wiki-roster.json')
    if wiki_path.exists():
        for squad in json.loads(wiki_path.read_text()).values():
            observed=parse_date(squad.get('observed_at'))
            if not observed or datetime.now(timezone.utc)-observed>timedelta(days=7): continue
            for name in squad.get('players',[]):
                key=normalise(name)
                if len(key.split())<2 or key in official_keys: continue
                identity=dict(player_id='wiki:'+key+'|'+normalise(squad['club']),name=name,aliases=[name],current_club=squad['club'],source='wikipedia_squad',source_url=squad['source'],observed_at=squad['observed_at'])
                aliases.setdefault(key,{})[identity['player_id']]=identity
    surnames={}
    for key,identities in aliases.items():
        last=key.split()[-1]
        if len(last)>=5:
            surnames.setdefault(last,{}).update(identities)
    surname_index=name_index(k for k,ids in surnames.items() if len(ids)==1)
    full_index=name_index(aliases)
    for row in rows:
        if row.get('kind')!='transfer': continue
        name=player_name(row)
        matches=aliases.get(normalise(name),{})
        if not row.get('player_evidence'):
            title=normalise(row.get('title','')).split(' instead of ',1)[0]
            for context in (title,normalise(row.get('snippet','')),normalise(urlsplit(row.get('url','')).path.replace('-',' '))):
                found={}
                for key in matching_names(full_index,context):
                    found.update(aliases[key])
                if found:
                    matches=found
                    break
        if not matches and not row.get('player_evidence'):
            title=normalise(row.get('title','')).split(' instead of ',1)[0]
            snippet=normalise(row.get('snippet',''))
            found={}
            for key in matching_names(surname_index,title):
                identity=next(iter(surnames[key].values()))
                club=normalise(identity.get('current_club') or '')
                if club and re.search(r'(?<!\w)'+re.escape(key)+r'(?!\w)',snippet) and re.search(r'(?<!\w)'+re.escape(club)+r'(?!\w)',snippet):
                    found[identity['player_id']]=identity
            matches=found
        if len(matches)==1:
            identity=next(iter(matches.values()))
            if normalise(row.get('author') or '') in {normalise(n) for n in [identity['name'],*identity.get('aliases',[])] if n}:
                continue
            row['player_identity']=identity
            row['possible_players']=[identity['name']]
            row['identity_evidence']='official_roster_name_match' if identity.get('source')=='official_fpl' else 'wikipedia_squad_match'
    tmp=CACHE.with_suffix('.tmp')
    tmp.write_text(json.dumps(cache,ensure_ascii=False))
    tmp.replace(CACHE)
    if manifest and recent:
        write_archive(Path('history'),historical,parse_date(manifest['updated']),manifest)
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    tmp.replace(p)
    print('Article enrichment saved:',len(rows),'rows in',round(time.monotonic()-started),'seconds',flush=True)
if __name__=='__main__': main()
