"""Publish bounded, attributed club feeds from enriched data.json."""
import json, re, unicodedata
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit

def slug(name):
    s=re.sub(r'[^a-z0-9]+','-',unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower()).strip('-')
    return {'tottenham':'tottenham-hotspur','west-ham':'west-ham-united','brighton-and-hove-albion':'brighton','wolverhampton-wanderers':'wolves','newcastle':'newcastle-united','paris-saint-germain':'psg','republic-of-ireland':'ireland','category-premier-league-crystal-palace':'crystal-palace'}.get(s,s)

def build(data):
    groups={}
    for r in data['items']:
        if str(r.get('language','')).strip().lower() not in ('english','en','en-gb','en-us'): continue
        club=slug(r.get('club',''))
        u=urlsplit(r.get('url',''))
        if not club or club=='other-clubs' or u.scheme not in ('http','https') or not u.hostname or not r.get('title') or not r.get('source'): continue
        try:
            date=datetime.fromisoformat(r['date'].replace('Z','+00:00'))
            if date.tzinfo is None: continue
        except (ValueError,KeyError,TypeError): continue
        if u.hostname.lower().removeprefix('www.')=='attackingfootball.com': continue
        groups.setdefault(club,[]).append((date,r))
    if not data.get('items'): raise ValueError('No input reports; preserving existing feeds')
    for club in ["southampton","arsenal","liverpool","manchester-united","manchester-city","chelsea","real-madrid","barcelona","england","ireland","tottenham-hotspur","newcastle-united","aston-villa","everton","leeds-united","leicester-city","wrexham","birmingham-city","celtic","rangers","bayern-munich","psg","juventus","ac-milan","inter-milan","bournemouth","brentford","brighton","burnley","crystal-palace","fulham","nottingham-forest","sunderland","west-ham-united","wolves","hull-city","coventry-city","ipswich-town"]: groups.setdefault(club,[])
    result={}
    for club,rows in groups.items():
        seen=set(); stories=set(); out=[]
        for date,r in sorted(rows,key=lambda x:x[0],reverse=True):
            key=r.get('story_key') if r.get('kind')=='transfer' else None
            if r['url'] in seen or (key and key in stories): continue
            seen.add(r['url'])
            if key: stories.add(key)
            out.append({k:r[k] for k in ('id','title','url','source','language','kind','date','related_reports','related_publishers','earliest_detected_source') if k in r})
            if len(out)>=30: break
        result[club]={'schema':1,'club':club,'generated_at':datetime.now(timezone.utc).isoformat(),'items':out}
    result['category-premier-league-crystal-palace'] = {**result['crystal-palace'], 'club':'category-premier-league-crystal-palace'}
    return result

def main():
    feeds=build(json.loads(Path('data.json').read_text()))
    if not feeds: raise ValueError('No valid club feeds')
    dest=Path('clubs'); dest.mkdir(exist_ok=True)
    for club,feed in feeds.items():
        p=dest/(club+'.json'); tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(feed,ensure_ascii=False)); tmp.replace(p)
    for p in dest.glob('*.json'):
        if p.stem not in feeds: p.unlink()
if __name__=='__main__': main()
