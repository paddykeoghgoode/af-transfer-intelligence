"""Import Wikipedia first-team squad tables, with dated source claims."""
import json, time, re, unicodedata
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote, unquote, urlencode
from html.parser import HTMLParser
from datetime import datetime, timezone

LEAGUES = {
'Scottish clubs': 'Celtic F.C.|Rangers F.C.|Heart of Midlothian F.C.|Hibernian F.C.|Aberdeen F.C.|Dundee United F.C.',
'Austrian clubs': 'FC Red Bull Salzburg|SK Sturm Graz|SK Rapid Wien|LASK|FK Austria Wien',
'Swiss clubs': 'FC Basel|BSC Young Boys|FC Zürich|FC Lugano|Servette FC',
'Nordic clubs': 'FC Copenhagen|FC Midtjylland|Brøndby IF|Malmö FF|AIK Fotboll|FK Bodø/Glimt|Rosenborg BK|Molde FK|FC Nordsjælland',
'Additional squads': 'Wrexham A.F.C.|Burnley F.C.|VfL Wolfsburg|SV Darmstadt 98|Girona FC|Olympiacos F.C.|PAOK FC|AEK Athens F.C.|Panathinaikos F.C.|GNK Dinamo Zagreb|Red Star Belgrade|FC Shakhtar Donetsk|FC Dynamo Kyiv',
'Additional first teams': 'Manchester United F.C.|Arsenal F.C.|Fulham F.C.|Chelsea F.C.|Manchester City F.C.|Liverpool F.C.|Crystal Palace F.C.|Tottenham Hotspur F.C.|Newcastle United F.C.|Aston Villa F.C.|Nottingham Forest F.C.|West Ham United F.C.|Brentford F.C.|Everton F.C.|Brighton & Hove Albion F.C.|Leeds United F.C.|Wolverhampton Wanderers F.C.|AFC Bournemouth|Sunderland A.F.C.|Al-Ittihad Club (Jeddah)|Al Qadsiah FC',
'Brazilian clubs': 'Cruzeiro Esporte Clube|Clube de Regatas do Flamengo|Sociedade Esportiva Palmeiras|Santos FC|Sport Club Corinthians Paulista|São Paulo FC|Botafogo de Futebol e Regatas|Fluminense FC|CR Vasco da Gama|Grêmio FBPA|Sport Club Internacional|Esporte Clube Bahia|Clube Atlético Mineiro',
'Argentine clubs': 'Club Atlético River Plate|Boca Juniors|Racing Club de Avellaneda|Club Atlético Independiente|Club Atlético Vélez Sarsfield',
'Turkish clubs': 'Beşiktaş J.K. (football)|Trabzonspor|İstanbul Başakşehir F.K.',
'La Liga': 'Deportivo Alavés|Athletic Bilbao|Atlético Madrid|FC Barcelona|RC Celta de Vigo|Deportivo de La Coruña|Elche CF|RCD Espanyol|Getafe CF|Levante UD|Málaga CF|CA Osasuna|Racing de Santander|Rayo Vallecano|Real Betis|Real Madrid CF|Real Sociedad|Sevilla FC|Valencia CF|Villarreal CF',
'Bundesliga': 'FC Augsburg|1. FC Union Berlin|SV Werder Bremen|Borussia Dortmund|SV Elversberg|Eintracht Frankfurt|SC Freiburg|Borussia Mönchengladbach|Hamburger SV|TSG 1899 Hoffenheim|1. FC Köln|RB Leipzig|Bayer 04 Leverkusen|1. FSV Mainz 05|FC Bayern Munich|SC Paderborn 07|FC Schalke 04|VfB Stuttgart',
'Ligue 1': 'Angers SCO|AJ Auxerre|Stade Brestois 29|Le Havre AC|Le Mans FC|RC Lens|Lille OSC|FC Lorient|Olympique Lyonnais|Olympique de Marseille|AS Monaco FC|OGC Nice|Paris FC|Paris Saint-Germain FC|Stade Rennais FC|RC Strasbourg Alsace|Toulouse FC|ES Troyes AC',
'Additional international clubs': 'Juventus FC|AC Milan|Inter Milan|SSC Napoli|AS Roma|SS Lazio|Atalanta BC|Bologna FC 1909|Como 1907|ACF Fiorentina|SL Benfica|FC Porto|Sporting CP|AFC Ajax|PSV Eindhoven|Feyenoord|Galatasaray S.K. (football)|Fenerbahçe S.K. (football)|Al Hilal SFC|Al Nassr FC|Al Ahli Saudi FC',
'English additional clubs': 'Birmingham City F.C.|Blackburn Rovers F.C.|Bristol City F.C.|Cardiff City F.C.|Charlton Athletic F.C.|Coventry City F.C.|Derby County F.C.|Hull City A.F.C.|Ipswich Town F.C.|Leicester City F.C.|Middlesbrough F.C.|Millwall F.C.|Norwich City F.C.|Oxford United F.C.|Portsmouth F.C.|Preston North End F.C.|Queens Park Rangers F.C.|Sheffield United F.C.|Sheffield Wednesday F.C.|Southampton F.C.|Stoke City F.C.|Swansea City A.F.C.|Watford F.C.|West Bromwich Albion F.C.',
'Italian additional clubs': 'Cagliari Calcio|Genoa CFC|Hellas Verona FC|US Lecce|Parma Calcio 1913|Pisa SC|US Sassuolo Calcio|Torino FC|Udinese Calcio|US Cremonese|Venezia FC|Palermo FC',
'Dutch additional clubs': 'AZ Alkmaar|FC Utrecht|FC Twente|SC Heerenveen|FC Groningen|NEC Nijmegen|Sparta Rotterdam|Go Ahead Eagles|PEC Zwolle|Fortuna Sittard|Heracles Almelo|NAC Breda|Excelsior Rotterdam|FC Volendam|Willem II (football club)',
'Portuguese additional clubs': 'S.C. Braga|Vitória S.C.|FC Famalicão|Casa Pia A.C.|Rio Ave F.C.|Moreirense F.C.|G.D. Estoril Praia|Gil Vicente F.C.|F.C. Arouca|C.D. Nacional|C.D. Santa Clara|C.F. Estrela da Amadora|S.C. Farense|AVS Futebol SAD',
'Belgian clubs': 'Club Brugge KV|R.S.C. Anderlecht|K.R.C. Genk|Royal Antwerp F.C.|Royale Union Saint-Gilloise|K.A.A. Gent|Standard Liège|Cercle Brugge K.S.V.|K.V. Mechelen|K.V.C. Westerlo|Oud-Heverlee Leuven|Royal Charleroi S.C.|Sint-Truidense V.V.|F.C.V. Dender E.H.|K.V. Kortrijk|S.V. Zulte Waregem'
}
WIKI_PAGE_TITLES={'Beşiktaş J.K. (football)':'Beşiktaş J.K.'}

class SquadParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.active=False; self.heading=None; self.parts=[]; self.row=False; self.cell=False; self.player=False; self.names=[]; self.cells=[]; self.buf=[]; self.links=[]; self.player_links={}; self.cell_links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('h2','h3','h4','h5'):
            self.heading=tag; self.parts=[]
        if tag=='tr' and self.active:
            self.row=True; self.cells=[]; self.links=[]
        if tag in ('td','th') and self.row:
            self.cell=True; self.buf=[]; self.cell_links=[]
        if tag=='a' and self.cell:
            href=a.get('href','')
            if href.startswith('./'): href='/wiki/'+href[2:]
            if href.startswith('https://en.wikipedia.org/wiki/'): href=href[len('https://en.wikipedia.org'):]
            if href.startswith('//en.wikipedia.org/wiki/'): href=href[len('//en.wikipedia.org'):]
            if href.startswith('/wiki/') and ':' not in unquote(href[6:]) and '#' not in href:
                self.cell_links.append(href)
    def handle_data(self,data):
        if self.heading: self.parts.append(data)
        if self.cell: self.buf.append(data)
    def handle_endtag(self,tag):
        if tag==self.heading:
            h=' '.join(''.join(self.parts).lower().split()).replace('[edit]','').strip()
            self.active=bool(re.fullmatch(r'(?:current squad|first.team squad|first.team|senior squad|squad|players)',h))
            self.heading=None
        if tag in ('td','th') and self.cell:
            self.cells.append(' '.join(''.join(self.buf).split())); self.cell=False; self.links.append(self.cell_links)
        if tag=='tr' and self.row:
            self.row=False
            for i,c in enumerate(self.cells):
                if c in ('GK','DF','MF','FW') and len(self.cells)>i+2:
                    name=re.sub(r'\s*\(.*','',self.cells[i+2]).strip()
                    if 1<=len(name.split())<=7 and len(name)>2 and not re.search(r'\d|\[',name): self.names.append(name)
                    if name in self.names:
                        links=set(self.links[i+2])
                        matching=[href for href in links if normalized(re.sub(r'\s*\(.*','',unquote(href[6:]).replace('_',' ')))==normalized(name)]
                        chosen=matching[0] if len(matching)==1 else next(iter(links)) if len(links)==1 else None
                        if chosen:
                            self.player_links[name]={'source_url':'https://en.wikipedia.org'+chosen,'position':c}
                    break

def api(endpoint, params):
    req=Request(endpoint+'?'+urlencode(dict(params,format='json')),headers={'User-Agent':'AFTransferIntelligence/1.0 (https://www.attackingfootball.com/)'})
    with urlopen(req,timeout=20) as response:
        return json.load(response)

def normalized(name):
    return ''.join(c for c in unicodedata.normalize('NFKD',name.casefold()) if c.isalnum())

def resolve_photo(filename):
    """Only accept explicitly reusable Commons files with attribution metadata."""
    if not isinstance(filename,str) or not filename or len(filename)>512:return None
    response=api('https://commons.wikimedia.org/w/api.php',{'action':'query','titles':'File:'+filename,'prop':'imageinfo','iiprop':'url|extmetadata|mime','iiurlwidth':192})
    return licensed_image(filename,response.get('query',{}).get('pages',{}).values())


def licensed_image(filename,pages):
    for page in pages:
        for info in page.get('imageinfo',[]):
            meta=info.get('extmetadata',{})
            def value(key):return meta.get(key,{}).get('value','')
            license=value('LicenseShortName')
            if not re.fullmatch(r'(?:CC BY(?:-SA)? [1-4]\.0|CC0|Public domain)',license,re.I):continue
            if value('Restrictions').strip():continue
            url=info.get('thumburl','')
            source=info.get('descriptionurl','')
            if not url.startswith(('https://upload.wikimedia.org/','https://thumb.wikimedia.org/wikipedia/commons/thumb/')) or not source.startswith('https://commons.wikimedia.org/wiki/File:'):continue
            if info.get('mime') not in ('image/jpeg','image/png','image/webp'):continue
            author=value('Attribution') or value('Artist')
            if not author or not value('LicenseUrl'):continue
            return {'filename':filename,'thumbnail_url':url,'source_url':source,'license':license,'license_url':value('LicenseUrl'),'author_html':author,'attribution_required':value('AttributionRequired'),'checked':time.time()}
    return None

def active_photos(filenames):
    """Match exact Commons titles, never page order. Omit failed batches for retry."""
    result={}
    names=sorted({n for n in filenames if isinstance(n,str) and 0<len(n)<=512 and '|' not in n})
    for start in range(0,len(names),8):
        batch=names[start:start+8]
        try:
            response=api('https://commons.wikimedia.org/w/api.php',{
                'action':'query','titles':'|'.join('File:'+n for n in batch),
                'prop':'imageinfo','iiprop':'url|extmetadata|mime','iiurlwidth':250})
            pages={page['title'].replace('_',' '):page for page in response['query']['pages'].values()}
            for name in batch:
                page=pages.get('File:'+name.replace('_',' '))
                if page:
                    result[name]=licensed_image(name,[page])
        except (OSError,ValueError,KeyError):
            continue
    return result


def active_names(path=Path('data.json')):
    """Prioritisation only. Never assign an identity from a headline."""
    if not path.exists():return set()
    return {normalized(name) for row in json.loads(path.read_text()).get('items',[])
            for name in row.get('possible_players') or [] if isinstance(name,str) and len(name.split())>=2}

def resolve_sources(cache):
    # Cache positive evidence independently of club membership observations.
    path=Path('wikidata-identities.json')
    resolved=json.loads(path.read_text()) if path.exists() else {}
    pending={}
    for squad in cache.values():
        for name,source in squad.get('player_sources',{}).items():
            url=source.get('source_url','')
            if url.startswith('https://en.wikipedia.org/wiki/'):
                title=unquote(url.split('/wiki/',1)[1]).replace('_',' ')
                if time.time()-resolved.get(title,{}).get('checked',0)>30*86400:
                    pending.setdefault(title,set()).add(name)
    titles=list(pending)[:500]
    for offset in range(0,len(titles),40):
        batch=titles[offset:offset+40]
        try:
            q=api('https://en.wikipedia.org/w/api.php',{'action':'query','prop':'pageprops','ppprop':'wikibase_item','redirects':1,'titles':'|'.join(batch)})['query']
            redirects={x['from']:x['to'] for x in q.get('normalized',[])+q.get('redirects',[])}
            pages={p['title']:p.get('pageprops',{}).get('wikibase_item') for p in q['pages'].values()}
            mapping={}
            for title in batch:
                target=title
                for _ in range(10):
                    if target not in redirects: break
                    target=redirects[target]
                qid=pages.get(target)
                if qid and re.fullmatch(r'Q[1-9][0-9]*',qid): mapping[title]=qid
            if not mapping: continue
            entities=api('https://www.wikidata.org/w/api.php',{'action':'wbgetentities','ids':'|'.join(sorted(set(mapping.values()))),'props':'labels|aliases|claims','languages':'en'})['entities']
            for title,qid in mapping.items():
                entity=entities.get(qid,{})
                claims=entity.get('claims',{})
                def values(prop):
                    return [s.get('mainsnak',{}).get('datavalue',{}).get('value') for s in claims.get(prop,[]) if s.get('rank')!='deprecated']
                def ids(prop):
                    return {v.get('id') for v in values(prop) if isinstance(v,dict)}
                label=entity.get('labels',{}).get('en',{}).get('value','')
                aliases=[a['value'] for a in entity.get('aliases',{}).get('en',[])]
                if 'Q5' not in ids('P31') or 'Q937857' not in ids('P106'): continue
                if not any(normalized(n) in {normalized(x) for x in [label]+aliases} for n in pending[title]): continue
                resolved[title]={'image_filename':next((v for v in values('P18') if isinstance(v,str)),None),'qid':qid,'name':label,'aliases':aliases,'source_url':'https://www.wikidata.org/wiki/'+qid,'checked':time.time(),'birth_dates':values('P569'),'nationality_ids':sorted(ids('P27')),'position_ids':sorted(ids('P413'))}
            tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(resolved,ensure_ascii=False,indent=2)); tmp.replace(path)
        except (OSError,ValueError,KeyError) as exc:
            print('Wikidata batch deferred:',type(exc).__name__)
        time.sleep(1)

    # Backfill P18 for existing identities without resetting identity verification.
    missing=[entry for entry in resolved.values() if 'image_filename' not in entry and re.fullmatch(r'Q[1-9][0-9]*',entry.get('qid',''))][:400]
    for offset in range(0,len(missing),40):
        batch=missing[offset:offset+40]
        try:
            entities=api('https://www.wikidata.org/w/api.php',{'action':'wbgetentities','ids':'|'.join(sorted({entry['qid'] for entry in batch})),'props':'claims'})['entities']
            for entry in batch:
                entity=entities.get(entry['qid'],{})
                if 'claims' not in entity:continue
                claims=entity['claims'].get('P18',[])
                values=[c.get('mainsnak',{}).get('datavalue',{}).get('value') for c in claims if c.get('rank')!='deprecated']
                entry['image_filename']=next((v for v in values if isinstance(v,str)),None)
            tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(resolved,ensure_ascii=False,indent=2));tmp.replace(path)
        except (OSError,ValueError,KeyError) as exc:
            print('Photo filename backfill deferred:',type(exc).__name__)
        time.sleep(1)

    # Bounded photo metadata enrichment, including previously verified identities.
    # Unchecked portraits first, so repeated refreshes do not starve new squads.
    queue=[(k,v) for k,v in resolved.items() if v.get('image_filename') and time.time()-v.get('photo_checked',0)>30*86400]
    active=active_names()
    def priority(item):
        title,entry=item
        return (normalized(entry.get('name') or title) not in active,entry.get('photo_checked',0))
    for title,entry in sorted(queue,key=priority)[:60]:
        try:
            photo=resolve_photo(entry['image_filename'])
            if photo:entry['photo']=photo
            else:entry.pop('photo',None)
            entry['photo_checked']=time.time()
        except (OSError,ValueError,KeyError) as exc:
            entry['photo_checked']=time.time()-29*86400
            print('Commons metadata deferred:',type(exc).__name__)
        time.sleep(0.5)
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(resolved,ensure_ascii=False,indent=2)); tmp.replace(path)

def main():
    path=Path('wiki-roster.json')
    cache=json.loads(path.read_text()) if path.exists() else {}
    clubs=[(league,club) for league,items in LEAGUES.items() for club in items.split('|')]
    now=time.time()
    pending=sorted(clubs,key=lambda x:(bool(cache.get(x[1],{}).get('player_sources')),cache.get(x[1],{}).get('attempted',0)))
    eligible=[]
    for league,club in pending:
        old=cache.get(club,{})
        if now-old.get('attempted',0)<86400 and (old.get('player_sources') or now-old.get('attempted',0)<3600): continue
        eligible.append((league,club))
    for league,club in eligible[:24]:
        old=cache.get(club,{})
        wiki_title=WIKI_PAGE_TITLES.get(club,club)
        url='https://en.wikipedia.org/wiki/'+quote(wiki_title.replace(' ','_'))
        try:
            req=Request(url,headers={'User-Agent':'AFTransferIntelligence/1.0 (https://www.attackingfootball.com/)'})
            with urlopen(req,timeout=8) as response:
                parser=SquadParser(); parser.feed(response.read(4000000).decode('utf-8','replace'))
                source=response.geturl()
            names=sorted(set(parser.names))
            if 12<=len(names)<=65:
                cache[club]={'league':league,'club':club,'source':source,'observed_at':datetime.now(timezone.utc).isoformat(),'players':names,'player_sources':{n:parser.player_links[n] for n in names if n in parser.player_links},'attempted':now}
            else: cache[club]=dict(old,attempted=now,error='unexpected squad size')
        except Exception as exc:
            cache[club]=dict(old,attempted=now,error=type(exc).__name__)
        time.sleep(0.5)
        tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(cache,ensure_ascii=False,indent=2)); tmp.replace(path)
    print('Squad player source links:',sum(len(x.get('player_sources',{})) for x in cache.values()),'eligible clubs:',len(eligible))
    resolve_sources(cache)
    print('Wikipedia squad coverage:',sum(len(x.get('players',[])) for x in cache.values()),'players across',sum(bool(x.get('players')) for x in cache.values()),'clubs')
if __name__=='__main__': main()
