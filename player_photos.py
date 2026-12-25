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
def priorities(folder=Path('clubs')):
    active=set()
    for path in folder.glob('*.json'):
        for row in json.loads(path.read_text()).get('items',[]):
            pid=row.get('portrait_id') or row.get('player_id') or ''
            if isinstance(pid,str) and pid.startswith('wikidata:Q'):active.add(pid.split(':')[1])
    return active

def main():
    root=Path('player-photos');root.mkdir(exist_ok=True)
    index={}
    cache=json.loads(Path('wikidata-identities.json').read_text())
    attempts=0
    # Rotate within each tier so a failed thumbnail cannot permanently block its peers.
    active=priorities()
    entries=list(cache.values())
    start=(int(time.time()//3600)*19)%max(len(entries),1)
    ordered=sorted(entries[start:]+entries[:start],key=lambda e:e.get('qid') not in active)
    for entry in ordered:
        qid=entry.get('qid','');p=entry.get('photo') or {}
        if not re.fullmatch(r'Q[1-9][0-9]*',qid):continue
        if not re.fullmatch(r'(?:CC BY(?:-SA)? [1-4]\.0|CC0|Public domain)',p.get('license',''),re.I):continue
        url=p.get('thumbnail_url','');source=p.get('source_url','')
        if not trusted(url,'upload.wikimedia.org') or not trusted(source,'commons.wikimedia.org'):continue
        author=plain(p.get('author_html',''))
        license_url=p.get('license_url','')
        if not author or not trusted(license_url,'creativecommons.org'):continue
        import hashlib
        key=hashlib.sha256(url.encode()).hexdigest()[:16]
        existing=next((x for x in root.glob(qid+'-'+key+'.*') if x.suffix in ('.jpg','.png','.webp')),None)
        if existing is None:
            if attempts>=20:continue
            attempts+=1
            try:
                req=Request(url,headers={'User-Agent':'AFTransferIntelligence/1.0 (https://www.attackingfootball.com/)'})
                with urlopen(req,timeout=10) as response:
                    if not trusted(response.geturl(),'upload.wikimedia.org'):continue
                    data=response.read(524289)
                if len(data)>524288:continue
                ext='.jpg' if data.startswith(b'\xff\xd8\xff') else '.png' if data.startswith(b'\x89PNG\r\n\x1a\n') else '.webp' if data[:4]==b'RIFF' and data[8:12]==b'WEBP' else ''
                if not ext:continue
                existing=root/(qid+'-'+key+ext)
                tmp=existing.with_suffix('.tmp');tmp.write_bytes(data);tmp.replace(existing)
            except (OSError,ValueError):continue
            finally:time.sleep(0.5)
        index['wikidata:'+qid]={'file':existing.name,'author':author,'license':p['license'],'license_url':license_url,'source_url':source}
    print('Portraits indexed:',len(index),'active:',sum('wikidata:'+qid in index for qid in active),'of',len(active))
    tmp=root/'index.tmp';tmp.write_text(json.dumps(index,ensure_ascii=False));tmp.replace(root/'index.json')
if __name__=='__main__':main()
