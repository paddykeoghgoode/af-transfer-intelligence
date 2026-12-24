"""Import Wikipedia first-team squad tables, with dated source claims."""
import json, time, re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote, unquote
from html.parser import HTMLParser
from datetime import datetime, timezone

LEAGUES = {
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
                    if name in self.names and len(set(self.links[i+2]))==1:
                        self.player_links[name]={'source_url':'https://en.wikipedia.org'+self.links[i+2][0],'position':c}
                    break

def main():
    path=Path('wiki-roster.json')
    cache=json.loads(path.read_text()) if path.exists() else {}
    clubs=[(league,club) for league,items in LEAGUES.items() for club in items.split('|')]
    now=time.time()
    pending=sorted(clubs,key=lambda x:(bool(cache.get(x[1],{}).get('player_sources')),cache.get(x[1],{}).get('attempted',0)))
    for league,club in pending[:24]:
        old=cache.get(club,{})
        if now-old.get('attempted',0)<86400 and (old.get('player_sources') or now-old.get('attempted',0)<3600): continue
        url='https://en.wikipedia.org/wiki/'+quote(club.replace(' ','_'))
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
    print('Wikipedia squad coverage:',sum(len(x.get('players',[])) for x in cache.values()),'players across',sum(bool(x.get('players')) for x in cache.values()),'clubs')
if __name__=='__main__': main()
