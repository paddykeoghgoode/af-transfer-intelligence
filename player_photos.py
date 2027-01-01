"""Cache licensed Commons thumbnails and publish plain-text attribution."""
import json,re,time
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request,urlopen
from urllib.parse import urlsplit

class Plain(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]
    def handle_data(self,data): self.parts.append(data)
def plain(value):
    p=Plain();p.feed(str(value));return ' '.join(' '.join(p.parts).split())[:1000]
def trusted(url,host):
    u=urlsplit(url)
    return u.scheme=='https' and u.hostname==host and not u.username and not u.password
def trusted_thumbnail(url):
    return trusted(url,'upload.wikimedia.org') or (
        trusted(url,'thumb.wikimedia.org') and url.startswith('https://thumb.wikimedia.org/wikipedia/commons/thumb/'))

# Editorial football coverage only. Exact file, subject and required attribution
# checked on Commons, 2027-01-01. No general exemption for flagged images.
QUANSAH_FILE = 'Jarell_Quansah_England_v_Panama_27_June_26-046.jpg'
REVIEWED = {
    ('Q112813857', QUANSAH_FILE): {
        'thumbnail_url': f'https://upload.wikimedia.org/wikipedia/commons/thumb/a/ae/{QUANSAH_FILE}/250px-{QUANSAH_FILE}',
        'source_url': f'https://commons.wikimedia.org/wiki/File:{QUANSAH_FILE}',
        'license': 'CC BY-SA 4.0', 'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/',
        'author_html': 'Bryan Berlin / WikiPortraits',
    }
}


def portrait_metadata(entry):
    filename = (entry.get('image_filename') or '').replace(' ', '_')
    return REVIEWED.get((entry.get('qid'), filename)) or entry.get('photo') or {}


def priorities(folder=Path('clubs'), archive=Path('archive-index/index.json')):
    active=set()
    for path in folder.glob('*.json'):
        for row in json.loads(path.read_text()).get('items',[]):
            pid=row.get('portrait_id') or row.get('archive_profile') or row.get('player_id') or ''
            if isinstance(pid,str) and pid.startswith('wikidata:Q'):active.add(pid.split(':')[1])
    if archive.is_file():
        index=json.loads(archive.read_text())
        for pid,keys in index.get('verified_player_aliases',{}).items():
            if len(keys)==1 and pid.startswith('wikidata:Q'):active.add(pid.split(':')[1])
        for player in index.get('players',{}).values():
            pid=player.get('portrait_id') or ''
            if pid.startswith('wikidata:Q'):active.add(pid.split(':')[1])
    return active

def refresh_active(cache, active):
    """Only use Commons images claimed by an already matched Wikidata identity."""
    from wiki_roster import api, active_photos
    now=time.time()
    missing={e['qid']:e for e in cache.values() if e.get('qid') in active
             and not portrait_metadata(e) and now-e.get('active_batch_checked',0)>86400}
    ids=sorted(missing,key=lambda q:missing[q].get('active_batch_checked',0))[:50]
    if not ids:return
    try:
        entities=api('https://www.wikidata.org/w/api.php',
                     {'action':'wbgetentities','ids':'|'.join(ids),'props':'claims'})['entities']
    except (OSError,ValueError,KeyError):
        print('Active portrait metadata unavailable')
        return
    candidates={}
    for qid in ids:
        entry=missing[qid]
        if qid not in entities or 'redirects' in entities[qid]:continue
        claims=entities[qid].get('claims',{}).get('P18',[])
        names=[c.get('mainsnak',{}).get('datavalue',{}).get('value') for c in claims
               if c.get('rank')!='deprecated']
        # Check alternatives only from the same entity, within a bounded request budget.
        choices=list(dict.fromkeys(v for v in names if isinstance(v,str) and v and '|' not in v))[:3]
        if choices:
            candidates[qid]=choices
        else:
            entry['active_batch_checked']=now
    files=list(dict.fromkeys(names[0] for names in candidates.values()))
    files.extend(n for names in candidates.values() for n in names[1:] if n not in files)
    photos=active_photos(files[:64])
    for qid,choices in candidates.items():
        entry=missing[qid]
        name=next((n for n in choices if photos.get(n)),None)
        if name:
            entry.update(photo=photos[name],image_filename=name,photo_checked=now)
        # Retry incomplete batches in an hour, including alternatives beyond the cap.
        entry['active_batch_checked']=now if name or all(n in photos for n in choices) else now-23*3600
    print('Active portraits',len(ids),'checked,',len(candidates),'with image claims,',
          sum(bool(p) for p in photos.values()),'eligible,',len(set(files)-photos.keys()),'unavailable')


def prepare():
    path=Path('wikidata-identities.json')
    cache=json.loads(path.read_text())
    refresh_active(cache,priorities())
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(cache,ensure_ascii=False,indent=2))
    tmp.replace(path)


def main():
    root=Path('player-photos');root.mkdir(exist_ok=True)
    index={}
    cache=json.loads(Path('wikidata-identities.json').read_text())
    attempts=0
    # Rotate within each tier so a failed thumbnail cannot permanently block its peers.
    active=priorities()
    entries=list(cache.values())
    start=(int(time.time()//3600)*19)%max(len(entries),1)
    ordered=sorted(entries[start:]+entries[:start],key=lambda e:(e.get('qid') not in active, (e.get('qid'),(e.get('image_filename') or '').replace(' ','_')) not in REVIEWED))
    for entry in ordered:
        qid=entry.get('qid','');p=portrait_metadata(entry)
        if not re.fullmatch(r'Q[1-9][0-9]*',qid):continue
        if not re.fullmatch(r'(?:CC BY(?:-SA)? [1-4]\.0|CC0|Public domain)',p.get('license',''),re.I):continue
        url=p.get('thumbnail_url','');source=p.get('source_url','')
        if not trusted_thumbnail(url) or not trusted(source,'commons.wikimedia.org'):continue
        author=plain(p.get('author_html',''))
        license_url=p.get('license_url','')
        if license_url.startswith('http://creativecommons.org/'):
            license_url='https:'+license_url[5:]
        if not author or not trusted(license_url,'creativecommons.org'):continue
        import hashlib
        key=hashlib.sha256(url.encode()).hexdigest()[:16]
        existing=next((x for x in root.glob(qid+'-'+key+'.*') if x.suffix in ('.jpg','.png','.webp')),None)
        if existing is None:
            if attempts>=32:continue
            attempts+=1
            try:
                req=Request(url,headers={'User-Agent':'AFTransferIntelligence/1.0 (https://www.attackingfootball.com/)'})
                with urlopen(req,timeout=10) as response:
                    if not trusted_thumbnail(response.geturl()):continue
                    data=response.read(524289)
                if len(data)>524288:continue
                ext='.jpg' if data.startswith(b'\xff\xd8\xff') else '.png' if data.startswith(b'\x89PNG\r\n\x1a\n') else '.webp' if data[:4]==b'RIFF' and data[8:12]==b'WEBP' else ''
                if not ext:continue
                existing=root/(qid+'-'+key+ext)
                tmp=existing.with_suffix('.tmp');tmp.write_bytes(data);tmp.replace(existing)
            except (OSError,ValueError):continue
            finally:time.sleep(0.5)
        index['wikidata:'+qid]={'file':existing.name,'author':author,'license':p['license'],'license_url':license_url,'source_url':source}
    print('Active IDs with image claims:',len({e['qid'] for e in entries if e.get('qid') in active and e.get('image_filename')}))
    print('Portraits indexed:',len(index),'active:',sum('wikidata:'+qid in index for qid in active),'of',len(active))
    tmp=root/'index.tmp';tmp.write_text(json.dumps(index,ensure_ascii=False));tmp.replace(root/'index.json')
if __name__=='__main__':main()
