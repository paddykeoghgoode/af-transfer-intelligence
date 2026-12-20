import concurrent.futures as cf
import datetime as dt
import email.utils
import hashlib
import json
import re
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

FEEDS = [
("BBC Sport","English","https://feeds.bbci.co.uk/sport/football/rss.xml"),
("The Guardian","English","https://www.theguardian.com/football/rss"),
("The Peoples Person","English","https://thepeoplesperson.com/feed/"),
("United in Focus","English","https://www.unitedinfocus.com/feed/"),
("Stretty News","English","https://strettynews.com/feed/"),
("Football Italia","English","https://football-italia.net/feed/"),
("Get French Football News","English","https://www.getfootballnewsfrance.com/feed/"),
("Afrik-Foot","French","https://www.afrik-foot.com/feed"),
("Foot Mercato","French","https://www.footmercato.net/feed"),
("Fussball Transfers","German","https://www.fussballtransfers.com/feed"),
("Fichajes","Spanish","https://www.fichajes.net/rss.xml"),
("Calciomercato","Italian","https://www.calciomercato.com/rss"),
("Africafoot","French","https://africafoot.com/feed/"),
("Sport Witness","English","https://sportwitness.co.uk/feed/"),
]
FEEDS += [["The Guardian Transfer Window","English","https://www.theguardian.com/football/transfer-window/rss"],["Get French Football News Transfers","English","https://www.getfootballnewsfrance.com/category/transfers/feed/"],["Get German Football News Transfers","English","https://www.getfootballnewsgermany.com/category/transfers/feed/"],["Get Italian Football News Transfers","English","https://www.getfootballnewsitaly.com/category/transfers/feed/"],["Tuttosport","Italian","https://www.tuttosport.com/rss/calcio/calciomercato"],["TuttoMercatoWeb","Italian","https://www.tuttomercatoweb.com/rss/"],["Manchester Evening News MUFC Transfers","English","https://www.manchestereveningnews.co.uk/all-about/manchester-united-transfer-news?service=rss"],["Liverpool Echo","English","https://www.liverpoolecho.co.uk/all-about/liverpool-fc-transfer-news?service=rss"],["Daily Record","English","https://www.dailyrecord.co.uk/sport/football/football-transfer-news/?service=rss"],["Voetbal Primeur","Dutch","https://www.voetbalprimeur.nl/rss.xml"],["Voetbal International","Dutch","https://www.vi.nl/rss"],["ge Futebol","Portuguese","https://ge.globo.com/rss/ge/futebol/"],["Gazeta Esportiva","Portuguese","https://www.gazetaesportiva.com/feed/"],["Futebol Interior","Portuguese","https://www.futebolinterior.com.br/feed/"],["FogaoNET","Portuguese","https://www.fogaonet.com/feed/"],["Futbol Argentino","Spanish","https://www.futbolargentino.com/rss/"],["Turkish Football","English","https://turkish-football.com/feed/"],["Voetbalprimeur Belgium","Dutch","https://www.voetbalprimeur.be/rss.xml"],["FC Update","Dutch","https://www.fcupdate.nl/rss"],["Maisfutebol","Portuguese","https://maisfutebol.iol.pt/rss.xml"],["Foot Mercato RSS","French","https://www.footmercato.net/flux-rss"],["Foot Sur 7","French","https://www.foot-sur7.fr/feed"],["Parisfans","French","https://www.parisfans.fr/feed"],["FCB Inside","German","https://fcbinside.de/feed/"],["AS","Spanish","https://feeds.as.com/mrss-s/pages/as/site/as.com/section/futbol/portada/"],["Football Espana","English","https://www.football-espana.net/feed"],["Calciomercato IT","Italian","https://www.calciomercato.it/feed/"],["Forza Roma","Italian","https://www.forzaroma.info/feed/"],["Napoli Calcio Live","Italian","https://www.napolicalciolive.com/feed/"],["Alfredo Pedulla","Italian","https://www.alfredopedulla.com/feed/"],["Suomifutis","Finnish","https://www.suomifutis.com/feed/"],["Weszlo","Polish","https://weszlo.com/feed/"],["Sportske","Croatian","https://sportske.jutarnji.hr/sn/feed"],["Novosti","Serbian","https://www.novosti.rs/rss/sport/fudbal"],["Digi Sport","Romanian","https://www.digisport.ro/rss"],["Ghana Soccernet","English","https://www.ghanasoccernet.com/feed"],["Football Ghana","English","https://footballghana.com/feed"],["Soccernet NG","English","https://www.soccernet.ng/feed"],["Africa Top Sports","French","https://www.africatopsports.com/feed/"],["KingFut","English","https://www.kingfut.com/feed/"],["FarPost","English","https://farpost.co.za/feed/"],["iDiski Times","English","https://www.idiskitimes.co.za/feed/"],["ESPN Soccer","English","https://www.espn.com/espn/rss/soccer/news"],["SBI Soccer","English","https://sbisoccer.com/feed"],["Soccer America","English","https://www.socceramerica.com/feed/"],["Canadian Soccer Daily","English","https://canadiansoccerdaily.com/feed/"],["Soccer King","Japanese","https://www.soccer-king.jp/feed"],["Football Zone","Japanese","https://www.football-zone.net/feed"],["Football Channel","Japanese","https://www.footballchannel.jp/feed/"],["A Leagues","English","https://aleagues.com.au/feed/"],["Friends of Football","English","https://www.friendsoffootballnz.com/feed/"],["Arriyadiyah","Arabic","https://www.arriyadiyah.com/rss"],["Sport KSA","Arabic","https://www.sportksa.net/main/feed"],["HiHi2","Arabic","https://hihi2.com/feed"],["Teamtalk","English","https://www.teamtalk.com/feed"],["CaughtOffside","English","https://www.caughtoffside.com/feed/"],["Football Insider","English","https://www.footballinsider247.com/feed/"],["Sky Sports","English","https://www.skysports.com/rss/11095"],["BBC Gossip","English","https://feeds.bbci.co.uk/sport/football/gossip/rss.xml"],["Scotsman","English","https://www.scotsman.com/sport/football/rss"],["Balls.ie","English","https://www.balls.ie/football/feed"],["World Soccer Talk","English","https://worldsoccertalk.com/feed/"],["Soccer News","English","https://www.soccernews.com/feed/"],["Football Oranje","English","https://www.football-oranje.com/feed/"],["Transfer Tavern","English","https://www.footballtransfertavern.com/feed/"],["Netflu","Portuguese","https://www.netflu.com.br/feed/"],["Coluna do Fla","Portuguese","https://www.colunadofla.com/feed/"],["El Futbolero","Spanish","https://www.elfutbolero.com.mx/rss.xml"],["Racing de Alma","Spanish","https://www.racingdealma.com.ar/feed/"],["Soy del Rojo","Spanish","https://www.soydelrojo.com/feed/"],["Kick442","English","https://www.kick442.com/feed/"],["Les Transferts","French","https://www.les-transferts.com/feed"],["Wiwsport","French","https://wiwsport.com/feed/"],["Sportschau","German","https://www.sportschau.de/fussball/index~rss2.xml"],["4-4-2","German","https://www.4-4-2.com/feed/"],["Sporten","Norwegian","https://www.sporten.com/feed/"],["Sportsbibelen","Norwegian","https://www.sportsbibelen.no/feed/"],["PL Bold","Danish","https://www.plbold.dk/feed/"],["Voetbalkrant","Dutch","https://www.voetbalkrant.com/rss"],["PSV Inside","Dutch","https://www.psvinside.nl/feed/"],["Sportime","Greek","https://www.sportime.gr/feed/"],["UA Football","Russian","https://www.ua-football.com/rss/all.xml"],["Championat","Russian","https://www.championat.com/rss/news/football/"],["Football Pakistan","English","https://footballpakistan.com/feed/"],["Zambian Football","English","https://zambianfootball.co.zm/feed/"]]
FEEDS += [["football365.com","English","https://www.football365.com/transfer-gossip/feed"],["getfootballnewsspain.com","English","https://www.getfootballnewsspain.com/category/transfers/feed/"],["arseblog.news","English","https://arseblog.news/category/transfers/feed/"],["readastonvilla.com","English","https://readastonvilla.com/category/transfers/feed/"],["dailycannon.com","English","https://dailycannon.com/category/arsenal-transfer-news/feed/"],["goonertalk.com","English","https://goonertalk.com/category/transfers/feed/"],["talkchelsea.net","English","https://www.talkchelsea.net/category/transfers/feed/"],["ibroxnoise.com","English","https://www.ibroxnoise.com/category/transfers/feed/"],["tuttojuve.com","Italian","https://www.tuttojuve.com/rss/"],["milannews.it","Italian","https://www.milannews.it/rss/"],["fcinternews.it","Italian","https://www.fcinternews.it/rss/"],["lalaziosiamonoi.it","Italian","https://www.lalaziosiamonoi.it/rss/"],["bernabeudigital.com","Spanish","https://www.bernabeudigital.com/rss/"],["getfootballnewsgermany.com","English","https://www.getfootballnewsgermany.com/feed/"],["getfootballnewsitaly.com","English","https://www.getfootballnewsitaly.com/feed/"],["getfootballnewsspain.com","English","https://www.getfootballnewsspain.com/feed/"],["calcionews24.com","Italian","https://www.calcionews24.com/feed/"],["internews24.com","Italian","https://www.internews24.com/feed/"],["juventusnews24.com","Italian","https://www.juventusnews24.com/feed/"],["milannews24.com","Italian","https://www.milannews24.com/feed/"],["lazionews24.com","Italian","https://www.lazionews24.com/feed/"],["sampnews24.com","Italian","https://www.sampnews24.com/feed/"],["cagliarinews24.com","Italian","https://www.cagliarinews24.com/feed/"],["prosport.ro","Romanian","https://www.prosport.ro/feed"],["completesports.com","English","https://www.completesports.com/feed/"],["kawowo.com","English","https://www.kawowo.com/feed/"],["khelnow.com","English","https://khelnow.com/feed"],["kleagueunited.com","English","https://www.kleagueunited.com/feeds/posts/default"],["insidefutbol.com","English","https://insidefutbol.com/feed/"],["thehardtackle.com","English","https://thehardtackle.com/feed/"],["football365.com","English","https://www.football365.com/feed"],["thisisanfield.com","English","https://www.thisisanfield.com/feed/"],["anfieldwatch.co.uk","English","https://anfieldwatch.co.uk/feed/"],["spurs-web.com","English","https://www.spurs-web.com/feed/"],["themag.co.uk","English","https://www.themag.co.uk/feed/"],["claretandhugh.info","English","https://www.claretandhugh.info/feed/"],["sempremilan.com","English","https://sempremilan.com/feed/"],["sempreinter.com","English","https://sempreinter.com/feed/"],["madriduniversal.com","English","https://madriduniversal.com/feed/"],["barcauniversal.com","English","https://barcauniversal.com/feed/"],["footballleagueworld.co.uk","English","https://footballleagueworld.co.uk/feed/"],["empireofthekop.com","English","https://www.empireofthekop.com/feed/"],["rousingthekop.com","English","https://www.rousingthekop.com/feed/"],["thechelseachronicle.com","English","https://www.thechelseachronicle.com/feed/"],["tothelaneandback.com","English","https://tothelaneandback.com/feed/"],["thewesthamway.com","English","https://thewesthamway.com/feed/"],["hammers.news","English","https://www.hammers.news/feed/"],["goodisonnews.com","English","https://www.goodisonnews.com/feed/"],["thecelticstar.com","English","https://thecelticstar.com/feed/"],["planetfootball.com","English","https://www.planetfootball.com/feed"],["footballfancast.com","English","https://www.footballfancast.com/feed/"],["sportsworldghana.com","English","https://sportsworldghana.com/feed/"],["sportsration.com","English","https://sportsration.com/feed/"],["soka25east.com","English","https://soka25east.com/feed/"],["fotbolldirekt.se","Swedish","https://fotbolldirekt.se/feed/"],["index.hr","Croatian","https://www.index.hr/rss/sport"],["telegraf.rs","Serbian","https://www.telegraf.rs/rss/sport"]]
FEEDS += [["foot-national.com","French","https://www.foot-national.com/rss"],["butfootballclub.fr","French","https://www.butfootballclub.fr/feed"],["foot01.com","French","https://www.foot01.com/rss"],["foot11.com","French","https://www.foot11.com/feed/"],["football365.fr","French","https://www.football365.fr/feed"],["zerozero.pt","Portuguese","https://www.zerozero.pt/rss.php"],["ojogo.pt","Portuguese","https://www.ojogo.pt/rss/"],["record.pt","Portuguese","https://www.record.pt/rss"],["mundodeportivo.com","Spanish","https://www.mundodeportivo.com/rss/futbol.xml"],["sport.es","Spanish","https://www.sport.es/es/rss/futbol/rss.xml"],["estadiodeportivo.com","Spanish","https://www.estadiodeportivo.com/rss/"],["eldesmarque.com","Spanish","https://www.eldesmarque.com/feed/"],["tycsports.com","Spanish","https://www.tycsports.com/rss.xml"],["ole.com.ar","Spanish","https://www.ole.com.ar/rss/"],["futbolred.com","Spanish","https://www.futbolred.com/rss"],["encancha.cl","Spanish","https://www.encancha.cl/rss/"],["ligainsider.de","German","https://www.ligainsider.de/rss/"],["fussball.news","German","https://www.fussball.news/feed/"],["reviersport.de","German","https://www.reviersport.de/rss/"],["ajaxshowtime.com","Dutch","https://www.ajaxshowtime.com/rss"],["fr12.nl","Dutch","https://www.fr12.nl/rss"],["transfery.info","Polish","https://transfery.info/rss"],["meczyki.pl","Polish","https://www.meczyki.pl/rss"],["efotbal.cz","Czech","https://www.efotbal.cz/rss"],["sdna.gr","Greek","https://www.sdna.gr/rss.xml"],["gazzetta.gr","Greek","https://www.gazzetta.gr/rss.xml"],["fanatik.com.tr","Turkish","https://www.fanatik.com.tr/rss"],["fotomac.com.tr","Turkish","https://www.fotomac.com.tr/rss/anasayfa.xml"],["footballtoday.com","English","https://www.footballtoday.com/feed/"],["footballscotland.co.uk","English","https://www.footballscotland.co.uk/?service=rss"],["unitedrant.co.uk","English","https://www.unitedrant.co.uk/feed/"],["manutd.com","English","https://www.manutd.com/en/rss"],["manchesterworld.uk","English","https://www.manchesterworld.uk/sport/football/manchester-united/rss"]]
FEEDS = list({f[2]: f for f in FEEDS}.values())
CLUBS = {"Manchester United":r"manchester united|man utd|man united|manchester utd","Arsenal":r"\barsenal\b","Liverpool":r"\bliverpool\b","Chelsea":r"\bchelsea\b","Real Madrid":r"real madrid","Barcelona":r"\bbarcelona\b|\bbarça\b","AC Milan":r"\bac milan\b|\bmilan\b","Juventus":r"\bjuventus\b","Bayern Munich":r"\bbayern\b","Manchester City":r"manchester city|man city","Tottenham":r"tottenham|\bspurs\b","Newcastle United":r"newcastle"}
TRANSFER = re.compile(r"transfer|signing|signs|loan|bid|mercato|transfert|fichaj|traspas|calciomercato|cessione|prestito|wechsel|verpflicht|contrata|empréstimo|negotiat|target|transferência|contratação|overgang|overstap|transferts|transfery|fichaje|mercado|انتقال|移籍|трансфер|transferi|bonservis|kiralık|přestup|μεταγραφ|värvning|övergång|siirto",re.I)
NOW = dt.datetime.now(dt.timezone.utc)
def date(s):
    try:
        try: d=email.utils.parsedate_to_datetime(s)
        except Exception: d=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
        if d.tzinfo is None: return None
        return d.astimezone(dt.timezone.utc)
    except Exception: return None
def fetch(feed):
    name,lang,url=feed
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"AFTransferPrototype/0.2 (RSS reader)"})
        with urllib.request.urlopen(req,timeout=12) as r: raw=r.read(2000001)
        if len(raw)>2000000 or b"<!DOCTYPE" in raw.upper(): raise ValueError("unsafe or oversized XML")
        root=ET.fromstring(raw)
        if root.tag.split('}')[-1] not in ('rss','feed','RDF'): raise ValueError('not a feed')
        for e in root.iter(): e.tag=e.tag.split("}")[-1]
        rows=[]
        for e in (root.findall(".//item")+root.findall(".//entry"))[:80]:
            title=(e.findtext("title") or "").strip()
            link=e.findtext("link") or next((x.get("href","") for x in e.findall("link") if x.get("rel","alternate")=="alternate"),"")
            d=date(e.findtext("pubDate") or e.findtext("published") or e.findtext("updated") or "")
            if not title or not link.startswith("https://") or not d or not NOW-dt.timedelta(days=3)<=d<=NOW+dt.timedelta(minutes=10): continue
            clubs=[c for c,p in CLUBS.items() if re.search(p,title,re.I)]
            if not clubs and name in ("The Peoples Person","United in Focus","Stretty News"): clubs=["Manchester United"]
            if not clubs and TRANSFER.search(title): clubs=["Other clubs"]
            if not clubs: continue
            u=urllib.parse.urlsplit(link)
            query=urllib.parse.urlencode([(k,v) for k,v in urllib.parse.parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')])
            canonical=urllib.parse.urlunsplit((u.scheme,u.netloc,u.path,query,""))
            for club in clubs:
                rows.append(dict(id=hashlib.sha256((canonical+club).encode()).hexdigest()[:20],title=title,club=club,language=lang,source=name,kind="transfer" if TRANSFER.search(title) else "news",publisher_domain=(u.hostname or '').removeprefix('www.'),url=canonical,date=d.isoformat()))
        return rows,dict(title=name,language=lang,url=url,status="reachable",reports=len(rows))
    except Exception as e:
        print(name,type(e).__name__,str(e)[:150])
        return [],dict(title=name,language=lang,url=url,status="failed",reports=0)
def main():
    state=Path('discovery-state.json')
    if state.exists():
        FEEDS.extend(v['feed'] for v in json.loads(state.read_text()).values() if v.get('feed'))
    with cf.ThreadPoolExecutor(max_workers=16) as pool: results=list(pool.map(fetch,FEEDS))
    sources=[s for _,s in results]
    for batch,source in results:
        source['transfer_reports']=len({x['url'] for x in batch if x['kind']=='transfer'})
        source['unique_reports']=len({x['url'] for x in batch})
    if not any(s["status"]=="reachable" for s in sources): raise SystemExit("All feeds failed; preserving existing data")
    path=Path("data.json")
    old=json.loads(path.read_text()) if path.exists() else {}
    rows={} 
    for x in ([] if old.get("demo") else old.get("items",[]))+[x for batch,_ in results for x in batch]:
        d=date(x.get("date",""))
        if d and NOW-dt.timedelta(days=3)<=d<=NOW+dt.timedelta(minutes=10): rows[x["id"]]={**rows.get(x["id"],{}),**x}
    seen=set(); items=[]
    for x in sorted(rows.values(),key=lambda x:x["date"],reverse=True):
        key=(x["club"],re.sub(r"\W+"," ",x["title"].lower()).strip())
        if key not in seen: items.append(x);seen.add(key)
    path.write_text(json.dumps(dict(demo=False,updated=NOW.isoformat(),items=items[:3500],sources=sources),ensure_ascii=False,indent=2))
    print(len(items),"reports;",sum(s["status"]=="reachable" for s in sources),"reachable feeds")
if __name__=="__main__": main()
