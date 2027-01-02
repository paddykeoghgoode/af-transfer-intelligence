import concurrent.futures as cf
import datetime as dt
import email.utils
import hashlib
from functools import lru_cache
from league_desks import league_desks
import html
import os
import json
import re
import socket
import time
import urllib.error
import urllib.request
from tempfile import NamedTemporaryFile
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from article_url import article_key
from source_recovery import ALTERNATIVES, RETIRED, active_feeds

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
FEEDS += [["CalcioNapoli24","Italian","https://www.calcionapoli24.it/feed/"],["Spazio Napoli","Italian","https://spazionapoli.it/feed"],["Tutto Napoli","Italian","https://www.tuttonapoli.net/rss/"],["Kicker","German","https://newsfeed.kicker.de/news/fussball"],["Cult of Calcio","English","https://cultofcalcio.com/feed"],["GialloRossi","Italian","https://www.giallorossi.net/feed/"],["Roma News","Italian","https://www.romanews.eu/feed"],["TeleRadioStereo","Italian","https://www.teleradiostereo.it/feed/"],["Transfermarkt de","German","https://www.transfermarkt.de/rss/news"],["Transfermarkt at","German","https://www.transfermarkt.at/rss/news"],["Transfermarkt ch","German","https://www.transfermarkt.ch/rss/news"],["Transfermarkt com.tr","Turkish","https://www.transfermarkt.com.tr/rss/news"],["Transfermarkt it","Italian","https://www.transfermarkt.it/rss/news"],["Transfermarkt pl","Polish","https://www.transfermarkt.pl/rss/news"],["Transfermarkt co.uk","English","https://www.transfermarkt.co.uk/rss/news"],["Transfermarkt es","Spanish","https://www.transfermarkt.es/rss/news"],["Transfermarkt nl","Dutch","https://www.transfermarkt.nl/rss/news"],["Transfermarkt pt","Portuguese","https://www.transfermarkt.pt/rss/news"]]
FEEDS = [f for f in FEEDS if f[2] not in ("https://www.footmercato.net/feed","https://www.fussballtransfers.com/feed")]
FEEDS += [("Foot Mercato","French","https://www.footmercato.net/flux-rss"),("Fussball Transfers","German","https://www.fussballtransfers.com/rss-feed")]
# Additional publisher-published feeds. Unreachable endpoints are surfaced by RSS Monitor.
FEEDS += [
    ("Eyefootball Transfers", "English", "https://www.eyefootball.com/rss_news_transfers.xml"),
    ("Maxifoot Transfers", "French", "https://rss.maxifoot.com/football-transfert.xml"),
    ("Le Monde Football", "English", "https://www.lemonde.fr/en/football/rss_full.xml"),
    ("myKhel Football", "English", "https://www.mykhel.com/rss/feeds/sports-football-fb.xml"),
    ("The Hindu Football", "English", "https://www.thehindu.com/sport/football/feeder/default.rss"),
    ("The Guardian Women's Football", "English", "https://www.theguardian.com/football/womensfootball/rss"),
    ("She Kicks", "English", "https://shekicks.net/feed"),
    ("WSL Full-Time", "English", "https://fawslfulltime.co.uk/feed"),
    ("Our Game Magazine", "English", "https://www.ourgamemag.com/feed"),
    ("Scottish Women's Football", "English", "https://scotwomensfootball.com/feed"),
    ("The Guardian Championship", "English", "https://www.theguardian.com/football/championship/rss"),
]
FEEDS = list({f[2]: f for f in FEEDS}.values())
CLUBS = {"Manchester United":r"manchester united|man utd|man united|manchester utd","Arsenal":r"\barsenal\b","Liverpool":r"\bliverpool\b","Chelsea":r"\bchelsea\b","Real Madrid":r"real madrid","Barcelona":r"\bbarcelona\b|\bbarça\b","AC Milan":r"\bac milan\b|(?<!inter )\bmilan\b","Juventus":r"\bjuventus\b","Bayern Munich":r"\bbayern\b","Manchester City":r"manchester city|man city","Tottenham":r"tottenham|\bspurs\b","Newcastle United":r"newcastle"}
CLUBS.update({"Torino":r"\btorino(?: fc)?\b","Inter Milan":r"inter milan|internazionale|\binter\b(?! miami)","Napoli":r"\bnapoli\b","Roma":r"\bas roma\b|\broma\b","Lazio":r"\blazio\b","Fiorentina":r"\bfiorentina\b","Atalanta":r"\batalanta\b","Bologna":r"\bbologna\b","Atletico Madrid":r"atl[eé]tico(?: de)? madrid","Valencia":r"\bvalencia\b","Sevilla":r"\bsevilla\b","Real Betis":r"\bbetis\b","Villarreal":r"\bvillarreal\b","Paris Saint-Germain":r"\bpsg\b|paris saint.germain","Marseille":r"\bmarseille\b","Lyon":r"\blyon\b","Monaco":r"\bmonaco\b","Lille":r"\blosc\b|\blille\b","Borussia Dortmund":r"\bdortmund\b|\bbvb\b","Bayer Leverkusen":r"\bleverkusen\b","Benfica":r"\bbenfica\b","Sporting CP":r"sporting (?:cp|lisbon|clube de portugal)","Porto":r"\bfc porto\b","Ajax":r"\bajax\b","PSV":r"\bpsv\b","Feyenoord":r"\bfeyenoord\b","Celtic":r"\bceltic\b","Rangers":r"\brangers\b","Aston Villa":r"aston villa","West Ham":r"west ham","Everton":r"\beverton\b","Leeds United":r"leeds united","Brighton":r"\bbrighton\b","Fulham":r"\bfulham\b","Brentford":r"\bbrentford\b","Crystal Palace":r"crystal palace","Nottingham Forest":r"nottingham forest","Wolves":r"wolverhampton|\bwolves\b"})
CLUB_SOURCES={"Manchester United":["thepeoplesperson.com","unitedinfocus.com","strettynews.com","utddistrict.co.uk","manutd.com","unitedrant.co.uk","stretfordpaddock.com"],"AC Milan":["milannews.it","milannews24.com","sempremilan.com","pianetamilan.it","milanlive.it","spaziomilan.it"],"Inter Milan":["fcinternews.it","fcinter1908.it","sempreinter.com","internews24.com","passioneinter.com"],"Juventus":["tuttojuve.com","juventusnews24.com","juventibus.com","spazioj.it"],"Napoli":["tuttonapoli.net","calcionapoli24.it","areanapoli.it","spazionapoli.it"],"Roma":["romanews.eu","vocegiallorossa.it","laroma24.it","forzaroma.info"],"Lazio":["lazionews24.com","lalaziosiamonoi.it","cittaceleste.it"],"Barcelona":["barcauniversal.com","barcablaugranes.com","fcbarcelonanoticias.com"],"Real Madrid":["madriduniversal.com","managingmadrid.com","bernabeudigital.com","defensacentral.com"],"Paris Saint-Germain":["culturepsg.com","parisfans.fr","canal-supporters.com"],"Marseille":["lephoceen.fr","omactu.fr"],"Liverpool":["thisisanfield.com","anfieldwatch.co.uk","empireofthekop.com","rousingthekop.com"],"Arsenal":["dailycannon.com","arseblog.news","goonertalk.com"],"Chelsea":["thechelseachronicle.com","talkchelsea.net","chelsea-news.co"],"Tottenham":["spurs-web.com","tothelaneandback.com"],"Newcastle United":["themag.co.uk","nufcblog.co.uk"]}
CLUBS.update({"Eintracht Frankfurt":r"eintracht|frankfurt","RB Leipzig":r"rb leipzig|rasenballsport","VfB Stuttgart":r"stuttgart","Schalke":r"schalke","Werder Bremen":r"werder|bremen","Hamburg":r"hamburger sv|\bhsv\b","Borussia Monchengladbach":r"gladbach|mönchengladbach","Wolfsburg":r"wolfsburg","Galatasaray":r"galatasaray","Fenerbahce":r"fenerbah[çc]e","Besiktas":r"be[şs]ikta[şs]","Trabzonspor":r"trabzonspor","AZ Alkmaar":r"az alkmaar","FC Twente":r"\btwente\b","Club Brugge":r"club brugge|club bruges","Anderlecht":r"anderlecht","Genk":r"\bgenk\b","Gent":r"\bkaa gent\b","River Plate":r"river plate","Boca Juniors":r"boca juniors","Flamengo":r"flamengo","Palmeiras":r"palmeiras","Corinthians":r"corinthians","Santos":r"santos fc|santos futebol","Botafogo":r"botafogo","Fluminense":r"fluminense"})
CLUB_SOURCES.update({"Bayern Munich":["bavarianfootballworks.com","fcbinside.de","fcbayern.com"],"Borussia Dortmund":["schwatzgelb.de","bvb.de","bvbwld.de"],"Bayer Leverkusen":["bayer04.de","werkself.de"],"Ajax":["ajaxshowtime.com","ajax1.nl","ajax.nl"],"PSV":["psvfans.nl","psv.nl","psvinside.nl"],"Feyenoord":["fr12.nl","feyenoordpings.nl","1908.nl","feyenoord.nl"],"Galatasaray":["habersarikirmizi.com","galatasaray.org"],"Fenerbahce":["fenerbahce.org","ajans1907.com"],"Besiktas":["haber1903.com","bjk.com.tr"],"River Plate":["lapaginamillonaria.com","riverelmasgrande.com","cariverplate.com.ar"],"Boca Juniors":["planetabj.com","lanumero12.com.ar","bocajuniors.com.ar"],"Flamengo":["colunadofla.com","mundorubronegro.com"],"Palmeiras":["nossopalestra.com.br","verdazzo.com.br"],"Corinthians":["meutimao.com.br","centraldotimao.com.br"]})
# Additional coverage for domestic leagues and clubs outside the original core.
CLUBS.update({
    "Shamrock Rovers": r"shamrock rovers", "Bohemians": r"\bbohemians(?: fc)?\b",
    "St Patrick's Athletic": r"st\.? patrick[’']?s athletic|st pat[’']?s athletic",
    "Derry City": r"derry city", "Shelbourne": r"\bshelbourne\b", "Dundalk": r"\bdundalk\b",
    "Galway United": r"galway united", "Drogheda United": r"drogheda united", "Sligo Rovers": r"sligo rovers",
    "Cork City": r"cork city", "Waterford": r"waterford (?:fc|united)", "Cobh Ramblers": r"cobh ramblers",
    "Inter Miami": r"inter miami", "LA Galaxy": r"la galaxy", "LAFC": r"\blafc\b|los angeles fc",
    "Toronto FC": r"toronto fc", "Vancouver Whitecaps": r"vancouver whitecaps",
    "CF Montréal": r"cf montr[eé]al", "Seattle Sounders": r"seattle sounders",
    "New York Red Bulls": r"new york red bulls", "New York City FC": r"new york city fc|\bnycfc\b",
    "Forge FC": r"forge fc", "Halifax Wanderers": r"halifax wanderers", "Atlético Ottawa": r"atl[eé]tico ottawa",
    "Winnipeg Ember": r"winnipeg ember", "AFC Toronto": r"afc toronto", "Montréal Roses": r"montr[eé]al roses",
    "Gotham FC": r"gotham fc", "Portland Thorns": r"portland thorns",
    "Washington Spirit": r"washington spirit", "San Diego Wave": r"san diego wave",
    "Kaizer Chiefs": r"kaizer chiefs", "Orlando Pirates": r"orlando pirates",
    "Mamelodi Sundowns": r"mamelodi sundowns", "Al Ahly": r"al ahly", "Zamalek": r"\bzamalek\b",
    "Kerala Blasters": r"kerala blasters", "Mohun Bagan": r"mohun bagan", "Mumbai City": r"mumbai city",
    "Bengaluru FC": r"bengaluru fc", "Vissel Kobe": r"vissel kobe", "Urawa Red Diamonds": r"urawa red diamonds"
})
TRANSFER = re.compile(r"transfer|\bsign(?:ing|ed|s)?\b(?! of\b| off\b| autographs?\b)|\bloan(?:ed|s)?\b|\bbid\b(?! to (?:win|avoid|keep|reach|save|end|beat|lift|stay|return|secure victory)\b)|\bcontract extension\b|\bfree agent\b|\b(?:agrees?|agreed) (?:a )?deal\b|mercato|transfert|fichaj|traspas|calciomercato|cessione|prestito|wechsel|verpflicht|contrata|empréstimo|negotiat|\btransfer target\b|transferência|contratação|overgang|overstap|transferts|transfery|fichaje|mercado|انتقال|移籍|трансфер|transferi|bonservis|kiralık|přestup|μεταγραφ|värvning|övergång|siirto",re.I)
TRANSFER_PATH = re.compile(r"(?:^|[/_-])(?:transfers?|transfer[-_]window|calciomercato|mercato|fichajes?|traspasos?|transferencias?|transfermarkt|transferts?|wechsel|transfery|transfernews)(?:[/_.-]|$)",re.I)
TRANSFER_PHRASES = re.compile(r"\b(?:linked (?:with|to)|in talks (?:with|to sign)|contract (?:renewal|extension)|renew(?:s|ed)? (?:his |her )?contract|(?:transfer|loan) move|(?:transfer|loan) interest|pista de fichaje|pr[eê]t[ée] par|recrutement|inter[eé]s por fichar)\b",re.I)
# Restrict extra signals to transfer language. Match results, ordinary goals
# and generic phrases such as "in talks" alone are too ambiguous.
MOVE_PHRASES = re.compile(
    r"\b(?:agrees? personal terms|personal terms agreed|undergo(?:es)? (?:a )?medical (?:at|ahead of)|"
    r"closing in on (?:a )?(?:deal|signing)|(?:open|opens|opened) talks (?:for|to sign)|"
    r"weigh(?:s|ing)? up (?:a )?(?:january |summer )?move for|make(?:s)? (?:an )?approach for|"
    r"(?:decision on|in talks over) selling|held talks with .{1,55} agent|(?:set |expected )?to leave in (?:january|the summer)|"
    r"willing to offload|ready to offload|willing to sell|(?:january|summer) exit|sale sanctioned|handed in a transfer request|"
    r"prepared to sell|ready to loan out|ready to sell|open to selling|put up for sale|hands in (?:a )?transfer request|"
    r"set to join|agrees? to join|release clause|accept(?:s|ed)? (?:an? )?offer for|(?:submits?|tables?|makes?) (?:an? )?offer for|"
    r"explor(?:e|es|ing) (?:a )?(?:deal|move) for|(?:linked with|plotting) (?:a )?move (?:for|to)|"
    r"prêt avec option d.achat|accord de principe pour le transfert|offre pour le recrutement|"
    r"opci[oó]n de compra|cl[aá]usula de rescisi[oó]n|opzione di riscatto|diritto di riscatto|"
    r"empr[eé]stimo com op[cç][aã]o de compra|ausstiegsklausel|kaufoption)\b", re.I)
# Require a transfer-specific object or time window. A cup exit, a
# tactical move and a club's January fixtures are ordinary news.
WINDOW_INTEREST = (r"(?:consider(?:s|ing)? (?:a )?(?:january |summer )?move for|"
                   r"(?:ready to )?(?:(?:reignite|revive|rekindle)(?:s|d)?|renew(?:s|ed)?) (?:their )?interest in|"
                   r"(?:remain(?:s)? )?keen on (?:a )?(?:january|summer) move for)")
WINDOW_NEWS = re.compile(
    r"\b(?:"+WINDOW_INTEREST+r"|(?:players?|stars?|targets?) considered by [\w .'-]{2,35} ahead of (?:the )?(?:january|summer) window|"
    r"wants? (?:to leave [\w .'-]{2,32}|[\w .'-]{2,32} exit) in (?:january|the summer)|"
    r"(?:could|may|might|set to) join [\w .'-]{2,32} in (?:january|the summer)|"
    r"(?:agent|representative) responds to [\w .'-]{2,32} links|"
    r"(?:keeping|keep|keeps) a keen eye on (?:this |a )?(?:[\w-]+ ){0,3}(?:forward|winger|striker|defender|midfielder|goalkeeper))\b",re.I)

# Shortlists for awards, managers and squads are not player transfer claims.
SHORTLIST = re.compile(r"\b(?:shortlist(?:ed|s|ing)?|short list)\b",re.I)
NON_TRANSFER_LIST = re.compile(r"\b(?:award|prize|ballon d.or|manager|coach|managerial|squad|player of the|goal of the|young player of)\b",re.I)

def is_transfer(title,url="",feed_url=""):
    # Keep the publisher description and send these items to player
    # enrichment instead of dropping the only named subject as general news.
    if re.search(r"\b(?:explore|explores|exploring|weigh up|weighing up|consider|considering|eye|eyeing|make|making) (?:a |an )?(?:january |summer |loan )?(?:move|bid|offer|approach) for\b",title,re.I):
        return True
    if (SHORTLIST.search(title) and not NON_TRANSFER_LIST.search(title)
            and any(p.search(title) for p in STORY_TEAMS)):
        return True
    # Some transfer categories also syndicate unrelated match reactions.
    if "/reactions/" in urllib.parse.urlsplit(url).path:
        feed_url=""
    if re.search(r"\bcontract talks\b", title, re.I) and not re.search(r"\b(?:manager|coach|boss|sponsor|broadcast)\b", title, re.I):
        return True
    return bool(TRANSFER.search(title) or TRANSFER_PHRASES.search(title) or MOVE_PHRASES.search(title) or WINDOW_NEWS.search(title) or
        any(TRANSFER_PATH.search(urllib.parse.urlsplit(link).path) for link in (url,feed_url) if link))

MATCH_NOISE = re.compile(r"(?:[–—-]\s*live\s*$|\blive\s*(?:blog|updates|commentary|scores?)\b|^live\s*:|(?:^|\s)wsl\s*:|\bmatch\s+(?:report|highlights|preview)\b|\b(?:minute by minute|as it happened)\b)",re.I)
MATCH_EXTRA = re.compile(r"\b(?:en vivo|en directo|ao vivo|em direto|liv(e|e) ticker|liveticker|liveblog|live stream|live streaming|today live|free transmission|where to watch|d[oó]nde ver|onde assistir|diretta live|in diretta|en direct|live verslag|VI live)\b|,\s*live\s*:|^\w+\s+live\s*:|\b(?:defeats?|thrashes?|beats?|edges?|draws with|verslaat|besiegt|golea|derrota|vence)\b|\b\d+\s*[-:]\s*\d+\b",re.I)
# A general news publisher serves the same catalogue on its transfer-tag URL.
# Require football context on the article itself, including on retained editions.
WELSH_FOOTBALL = re.compile(
    r"\b(?:football|footballer|soccer|cymru premier|premier league|wrexham (?:afc|fc)|"
    r"swansea city|cardiff city|newport county|welsh fa|faw|goalkeeper|midfielder|striker)\b", re.I)


def excluded(title,url):
    parsed = urllib.parse.urlsplit(url)
    # These transfer-tag feeds sometimes mirror the publisher's entire news desk.
    if title and (parsed.hostname or '').removeprefix('www.')=='irishpost.com':
        if not (parsed.path.startswith('/sport/') or WELSH_FOOTBALL.search(title)):
            return True
    if (title and (parsed.hostname or '').removeprefix('www.') == 'nation.cymru'
            and not WELSH_FOOTBALL.search(title + ' ' + parsed.path.replace('-', ' '))):
        return True
    return bool(MATCH_NOISE.search(title) or (MATCH_EXTRA.search(title) and not is_transfer(title,url)) or re.search(r"/(?:liveblog|live-blog|live-score|match-report)(?:/|$)|/report/\d+(?:/|$)",urllib.parse.urlsplit(url).path,re.I))
NOW = dt.datetime.now(dt.timezone.utc)
def date(s):
    try:
        try: d=email.utils.parsedate_to_datetime(s)
        except Exception: d=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
        if d.tzinfo is None: return None
        return d.astimezone(dt.timezone.utc)
    except Exception: return None
def article_date(entry):
    return next((parsed for field in ("pubDate","published","date","updated")
                 if (parsed:=date((entry.findtext(field) or "").strip()))), None)


def feed_excerpt(item, title):
    """Use only the publisher's short summary, never the full content element."""
    raw = item.findtext("description") or item.findtext("summary") or ""
    body = html.unescape(raw[:4096])
    body = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", body, flags=re.I | re.S)
    body = " ".join(re.sub(r"<[^>]*>", " ", body).split())
    body = re.split(r"(?i)\b(?:the post .+? appeared first on|continue reading|read more\b)", body)[0].strip()
    if body.casefold().startswith(title.casefold()):
        body = body[len(title):].lstrip(" .–—-:")
    if len(body) < 35 or re.search(r"https?://|[<>]", body):
        return ""
    return body if len(body) <= 200 else body[:199].rsplit(" ", 1)[0].rstrip(".,") + "…"


def transient_error(error):
    if isinstance(error, urllib.error.HTTPError):
        return error.code in (408, 500, 502, 503, 504) and not (error.headers or {}).get("Retry-After")
    reason = getattr(error, "reason", error)
    return (isinstance(reason, (TimeoutError, ConnectionResetError, ConnectionAbortedError))
            or isinstance(reason, socket.gaierror) and reason.errno == socket.EAI_AGAIN)


def cached_feed(path, digest, now, validators=None):
    """Reuse only an identical response. Re-evaluate the rolling publication boundary."""
    try:
        if path.stat().st_size>4000000:
            return None
        entry=json.loads(path.read_text())
        if digest is not None and entry['digest']!=digest:
            return None
        if not now-dt.timedelta(hours=6)<date(entry['at'])<=now:
            return None
        latest=date(entry['latest'])
        if latest is None or latest>now+dt.timedelta(minutes=10):
            return None
        rows=[]
        for row in entry['items']:
            if not isinstance(row,dict) or not all(isinstance(row[k],str) for k in ('id','title','url','club','date','kind','source','language')):
                return None
            if now-dt.timedelta(days=3)<=date(row['date'])<=now+dt.timedelta(minutes=10):
                rows.append(row)
        if validators is not None:
            for header in ('If-None-Match','If-Modified-Since'):
                value=entry.get('validators',{}).get(header)
                if isinstance(value,str) and 0<len(value)<=512 and value.isascii() and value.isprintable():
                    validators[header]=value
            return rows,latest,entry['digest']
        return rows,latest
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return None


def fetch(feed):
    name,lang,url=feed
    source = dict(title=name, language=lang, url=url, status="failed", reports=0,
                  attempts=0, freshness="unknown", latest_entry=None)
    try:
        def reuse(rows, latest, validated=False):
            return rows,dict(source,status='reachable',reports=len(rows),latest_entry=latest.isoformat(),
                             freshness='recent' if latest>=NOW-dt.timedelta(days=3) else 'stale',
                             reused=True,not_modified=validated)
        cache_path=None
        cached=None
        validators={}
        if os.getenv('AF_RSS_CACHE')=='1':
            cache_path=Path('.af-rss')/(hashlib.sha256(json.dumps(list(feed)).encode()).hexdigest()+'.json')
            cached=cached_feed(cache_path,None,NOW,validators)
        req=urllib.request.Request(url,headers={"User-Agent":"AFTransferPrototype/0.2 (RSS reader)"})
        if cached:
            for key,value in validators.items():
                req.add_unredirected_header(key,value)
        for attempt in (1, 2):
            source["attempts"] = attempt
            try:
                with urllib.request.urlopen(req, timeout=12) as response:
                    raw = response.read(2000001)
                    headers=getattr(response,'headers',{}) or {}
                break
            except OSError as error:
                if isinstance(error, urllib.error.HTTPError) and error.code==304 and cached and validators:
                    error.close()
                    return reuse(*cached[:2],validated=True)
                if attempt == 2 or not transient_error(error):
                    raise
                time.sleep(1)
        if len(raw)>2000000:
            source['failure_detail']='size_limit'
            raise ValueError('oversized XML')
        if b"<!DOCTYPE" in raw.upper():
            source['failure_detail']='doctype'
            raise ValueError('unsafe XML')
        if cache_path:
            digest=hashlib.sha256(raw).hexdigest()
            if cached and cached[2]==digest:
                return reuse(*cached[:2])
            validators={'If-None-Match':headers.get('ETag'),'If-Modified-Since':headers.get('Last-Modified')}
        cacheable=True
        try:
            root=ET.fromstring(raw.lstrip())
        except ET.ParseError:
            # Tolerate bare query-string ampersands without changing CDATA or
            # resolving unknown entities. All other malformed XML still fails.
            if b'<![CDATA[' in raw or b'<!ENTITY' in raw.upper():
                raise
            repaired=re.sub(rb'&(?=[A-Za-z0-9_.-]{1,64}=)',b'&amp;',raw)
            if repaired==raw:raise
            root=ET.fromstring(repaired.lstrip())
        if root.tag.split('}')[-1] not in ('rss','feed','RDF'):
            source['failure_detail']='not_feed'
            raise ValueError('not a feed')
        for e in root.iter(): e.tag=e.tag.split("}")[-1]
        rows=[]
        latest = None
        for e in (root.findall(".//item")+root.findall(".//entry"))[:80]:
            title=clean_feed_title(e.findtext("title") or "")
            author=" ".join(html.unescape(e.findtext("creator") or e.findtext("author/name") or e.findtext("author") or "").split())[:160]
            if "@" in author or "<" in author: author=""
            link=article_link(e, url)
            d=article_date(e)
            if d and d>NOW+dt.timedelta(minutes=10):
                cacheable=False
            if not title or not link or not d or d > NOW + dt.timedelta(minutes=10):
                continue
            if latest is None or d > latest:
                latest = d
            if d < NOW - dt.timedelta(days=3):
                continue
            if excluded(title,link): continue
            # A section name alone cannot make an article transfer news.
            transfer=is_transfer(title,link,'' if feed_key(url) in EXTRA_KEYS else url)
            clubs=story_clubs(title,url,transfer)
            if not clubs and transfer: clubs=["Other clubs"]
            if not clubs: continue
            u=urllib.parse.urlsplit(link)
            query=urllib.parse.urlencode([(k,v) for k,v in urllib.parse.parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')])
            canonical=urllib.parse.urlunsplit((u.scheme,u.netloc,u.path,query,""))
            excerpt = feed_excerpt(e, title) if transfer else ""
            for club in clubs:
                rows.append(dict(id=hashlib.sha256((canonical+club).encode()).hexdigest()[:20],title=title,author=author,club=club,language=lang,source=name,kind="transfer" if transfer else "news",publisher_domain=(u.hostname or '').removeprefix('www.'),url=canonical,date=d.isoformat()))
                if excerpt:
                    rows[-1].update(snippet=excerpt, snippet_type="publisher_description")
        if latest:
            source["latest_entry"] = latest.isoformat()
            source["freshness"] = "recent" if latest >= NOW - dt.timedelta(days=3) else "stale"
        if cache_path and latest and cacheable:
            try:
                cache_path.parent.mkdir(exist_ok=True)
                write_snapshot(cache_path,dict(digest=digest,at=NOW.isoformat(),latest=latest.isoformat(),items=rows,validators=validators))
            except OSError:
                pass
        return rows, dict(source, status="reachable", reports=len(rows))
    except Exception as e:
        print(name,type(e).__name__,str(e)[:150])
        if isinstance(e, urllib.error.HTTPError): source["http_status"] = e.code
        return [], dict(source, error_type=type(e).__name__)
# Targeted coverage for underserved clubs; RSS Monitor records unreachable candidates.
CLUBS.update({"Southampton":"\\bsouthampton\\b","Leicester City":"\\bleicester(?: city)?\\b","Wrexham":"\\bwrexham\\b","Birmingham City":"\\bbirmingham city\\b","Bournemouth":"\\bbournemouth\\b","Burnley":"\\bburnley\\b","Sunderland":"\\bsunderland\\b","Hull City":"\\bhull city\\b","Coventry City":"\\bcoventry city\\b","Ipswich Town":"\\bipswich(?: town)?\\b","England":"\\b(?:england squad|england national team|three lions|england international team)\\b","Ireland":"\\b(?:republic of ireland|ireland squad|ireland national team|boys in green)\\b"})
FEEDS.extend([["BBC Sport Southampton","English","https://feeds.bbci.co.uk/sport/football/teams/southampton/rss.xml"],["BBC Sport Leicester City","English","https://feeds.bbci.co.uk/sport/football/teams/leicester-city/rss.xml"],["BBC Sport Wrexham","English","https://feeds.bbci.co.uk/sport/football/teams/wrexham/rss.xml"],["BBC Sport Birmingham City","English","https://feeds.bbci.co.uk/sport/football/teams/birmingham-city/rss.xml"],["BBC Sport Bournemouth","English","https://feeds.bbci.co.uk/sport/football/teams/afc-bournemouth/rss.xml"],["BBC Sport Burnley","English","https://feeds.bbci.co.uk/sport/football/teams/burnley/rss.xml"],["BBC Sport Sunderland","English","https://feeds.bbci.co.uk/sport/football/teams/sunderland/rss.xml"],["BBC Sport Hull City","English","https://feeds.bbci.co.uk/sport/football/teams/hull-city/rss.xml"],["BBC Sport Coventry City","English","https://feeds.bbci.co.uk/sport/football/teams/coventry-city/rss.xml"],["BBC Sport Ipswich Town","English","https://feeds.bbci.co.uk/sport/football/teams/ipswich-town/rss.xml"],["BBC Sport Brentford","English","https://feeds.bbci.co.uk/sport/football/teams/brentford/rss.xml"],["BBC Sport Crystal Palace","English","https://feeds.bbci.co.uk/sport/football/teams/crystal-palace/rss.xml"],["BBC Sport Fulham","English","https://feeds.bbci.co.uk/sport/football/teams/fulham/rss.xml"],["BBC Sport Brighton","English","https://feeds.bbci.co.uk/sport/football/teams/brighton-and-hove-albion/rss.xml"],["BBC Sport Nottingham Forest","English","https://feeds.bbci.co.uk/sport/football/teams/nottingham-forest/rss.xml"],["BBC Sport Leeds United","English","https://feeds.bbci.co.uk/sport/football/teams/leeds-united/rss.xml"],["BBC Sport England","English","https://feeds.bbci.co.uk/sport/football/teams/england/rss.xml"],["BBC Sport Ireland","English","https://feeds.bbci.co.uk/sport/football/teams/republic-of-ireland/rss.xml"],["TWTD","English","https://www.twtd.co.uk/rss"],["Paris Team","French","https://www.paristeam.fr/feed"],["Le Parisien PSG","French","https://feeds.leparisien.fr/leparisien/rss/sports/football/psg"]])
FEED_CLUB_CONTEXT = {"https://feeds.bbci.co.uk/sport/football/teams/southampton/rss.xml":"Southampton","https://feeds.bbci.co.uk/sport/football/teams/leicester-city/rss.xml":"Leicester City","https://feeds.bbci.co.uk/sport/football/teams/wrexham/rss.xml":"Wrexham","https://feeds.bbci.co.uk/sport/football/teams/birmingham-city/rss.xml":"Birmingham City","https://feeds.bbci.co.uk/sport/football/teams/afc-bournemouth/rss.xml":"Bournemouth","https://feeds.bbci.co.uk/sport/football/teams/burnley/rss.xml":"Burnley","https://feeds.bbci.co.uk/sport/football/teams/sunderland/rss.xml":"Sunderland","https://feeds.bbci.co.uk/sport/football/teams/hull-city/rss.xml":"Hull City","https://feeds.bbci.co.uk/sport/football/teams/coventry-city/rss.xml":"Coventry City","https://feeds.bbci.co.uk/sport/football/teams/ipswich-town/rss.xml":"Ipswich Town","https://feeds.bbci.co.uk/sport/football/teams/brentford/rss.xml":"Brentford","https://feeds.bbci.co.uk/sport/football/teams/crystal-palace/rss.xml":"Crystal Palace","https://feeds.bbci.co.uk/sport/football/teams/fulham/rss.xml":"Fulham","https://feeds.bbci.co.uk/sport/football/teams/brighton-and-hove-albion/rss.xml":"Brighton","https://feeds.bbci.co.uk/sport/football/teams/nottingham-forest/rss.xml":"Nottingham Forest","https://feeds.bbci.co.uk/sport/football/teams/leeds-united/rss.xml":"Leeds United","https://feeds.bbci.co.uk/sport/football/teams/england/rss.xml":"England","https://feeds.bbci.co.uk/sport/football/teams/republic-of-ireland/rss.xml":"Ireland","https://www.twtd.co.uk/rss":"Ipswich Town","https://www.paristeam.fr/feed":"Paris Saint-Germain","https://feeds.leparisien.fr/leparisien/rss/sports/football/psg":"Paris Saint-Germain"}

FEEDS.extend([["HammyEnd","English","https://hammyend.com/index.php/feed"],["Roker Report","English","https://rokerreport.sbnation.com/rss/index.xml"],["We Are Brighton","English","https://wearebrighton.com/newsopinion/feed/"],["East Anglian Daily Times","English","https://www.eadt.co.uk/sport/ipswich-town/rss/"],["Ipswich Star","English","https://www.ipswichstar.co.uk/sport/ipswich-town/rss/"],["Leicester Mercury","English","https://www.leicestermercury.co.uk/all-about/leicester-city-fc?service=rss"],["Hull Live","English","https://www.hulldailymail.co.uk/all-about/hull-city-afc?service=rss"],["Coventry Live","English","https://www.coventrytelegraph.net/all-about/coventry-city-fc?service=rss"],["Birmingham Live","English","https://www.birminghammail.co.uk/all-about/birmingham-city-fc?service=rss"],["North Wales Live","English","https://www.dailypost.co.uk/all-about/wrexham-fc?service=rss"],["Leeds Live","English","https://www.leeds-live.co.uk/all-about/leeds-united-fc?service=rss"],["Nottinghamshire Live","English","https://www.nottinghampost.com/all-about/nottingham-forest-fc?service=rss"]])
FEED_CLUB_CONTEXT.update({"https://hammyend.com/index.php/feed":"Fulham","https://rokerreport.sbnation.com/rss/index.xml":"Sunderland","https://wearebrighton.com/newsopinion/feed/":"Brighton","https://www.eadt.co.uk/sport/ipswich-town/rss/":"Ipswich Town","https://www.ipswichstar.co.uk/sport/ipswich-town/rss/":"Ipswich Town","https://www.leicestermercury.co.uk/all-about/leicester-city-fc?service=rss":"Leicester City","https://www.hulldailymail.co.uk/all-about/hull-city-afc?service=rss":"Hull City","https://www.coventrytelegraph.net/all-about/coventry-city-fc?service=rss":"Coventry City","https://www.birminghammail.co.uk/all-about/birmingham-city-fc?service=rss":"Birmingham City","https://www.dailypost.co.uk/all-about/wrexham-fc?service=rss":"Wrexham","https://www.leeds-live.co.uk/all-about/leeds-united-fc?service=rss":"Leeds United","https://www.nottinghampost.com/all-about/nottingham-forest-fc?service=rss":"Nottingham Forest"})

# Additional English-language regional and team-specific RSS candidates.
FEEDS.extend([["Beesotted","English","https://beesotted.com/feed"],["Bees United","English","https://beesunited.org.uk/feed"],["Guardian Southampton","English","https://www.theguardian.com/football/southampton/rss"],["Guardian Brentford","English","https://www.theguardian.com/football/brentford/rss"],["Guardian Crystal Palace","English","https://www.theguardian.com/football/crystalpalace/rss"],["Guardian Fulham","English","https://www.theguardian.com/football/fulham/rss"],["Guardian Burnley","English","https://www.theguardian.com/football/burnley/rss"],["Guardian Sunderland","English","https://www.theguardian.com/football/sunderland/rss"],["Guardian Bournemouth","English","https://www.theguardian.com/football/bournemouth/rss"],["Guardian Leicester","English","https://www.theguardian.com/football/leicestercity/rss"],["Guardian Ipswich","English","https://www.theguardian.com/football/ipswichtown/rss"],["Guardian Nottingham Forest","English","https://www.theguardian.com/football/nottinghamforest/rss"],["Guardian Brighton","English","https://www.theguardian.com/football/brightonfootball/rss"],["Guardian Leeds","English","https://www.theguardian.com/football/leedsunited/rss"],["Daily Echo Saints","English","https://www.dailyecho.co.uk/sport/saints/rss/"],["Bournemouth Echo","English","https://www.bournemouthecho.co.uk/sport/cherries/rss/"],["RTÉ Soccer","English","https://www.rte.ie/feeds/rss/?index=/sport/soccer/"],["Athletic Brentford","English","https://www.nytimes.com/athletic/rss/football/brentford/"],["Athletic Crystal Palace","English","https://www.nytimes.com/athletic/rss/football/crystal-palace/"],["Athletic Fulham","English","https://www.nytimes.com/athletic/rss/football/fulham/"],["Athletic Sunderland","English","https://www.nytimes.com/athletic/rss/football/sunderland/"]])
FEED_CLUB_CONTEXT.update({"https://beesotted.com/feed":"Brentford","https://beesunited.org.uk/feed":"Brentford","https://www.theguardian.com/football/southampton/rss":"Southampton","https://www.theguardian.com/football/brentford/rss":"Brentford","https://www.theguardian.com/football/crystalpalace/rss":"Crystal Palace","https://www.theguardian.com/football/fulham/rss":"Fulham","https://www.theguardian.com/football/burnley/rss":"Burnley","https://www.theguardian.com/football/sunderland/rss":"Sunderland","https://www.theguardian.com/football/bournemouth/rss":"Bournemouth","https://www.theguardian.com/football/leicestercity/rss":"Leicester City","https://www.theguardian.com/football/ipswichtown/rss":"Ipswich Town","https://www.theguardian.com/football/nottinghamforest/rss":"Nottingham Forest","https://www.theguardian.com/football/brightonfootball/rss":"Brighton","https://www.theguardian.com/football/leedsunited/rss":"Leeds United","https://www.dailyecho.co.uk/sport/saints/rss/":"Southampton","https://www.bournemouthecho.co.uk/sport/cherries/rss/":"Bournemouth","https://www.nytimes.com/athletic/rss/football/brentford/":"Brentford","https://www.nytimes.com/athletic/rss/football/crystal-palace/":"Crystal Palace","https://www.nytimes.com/athletic/rss/football/fulham/":"Fulham","https://www.nytimes.com/athletic/rss/football/sunderland/":"Sunderland"})
# Additional club-specific feeds; normal collector validation and deduplication apply.
FEEDS.extend([["BBC Sport Aston Villa","English","https://feeds.bbci.co.uk/sport/football/teams/aston-villa/rss.xml"],["BBC Sport Everton","English","https://feeds.bbci.co.uk/sport/football/teams/everton/rss.xml"],["BBC Sport Wolves","English","https://feeds.bbci.co.uk/sport/football/teams/wolverhampton-wanderers/rss.xml"],["BBC Sport Newcastle United","English","https://feeds.bbci.co.uk/sport/football/teams/newcastle-united/rss.xml"],["BBC Sport Chelsea","English","https://feeds.bbci.co.uk/sport/football/teams/chelsea/rss.xml"],["BBC Sport Arsenal","English","https://feeds.bbci.co.uk/sport/football/teams/arsenal/rss.xml"],["BBC Sport Liverpool","English","https://feeds.bbci.co.uk/sport/football/teams/liverpool/rss.xml"],["BBC Sport Tottenham Hotspur","English","https://feeds.bbci.co.uk/sport/football/teams/tottenham-hotspur/rss.xml"],["BBC Sport West Ham United","English","https://feeds.bbci.co.uk/sport/football/teams/west-ham-united/rss.xml"],["BBC Sport Manchester City","English","https://feeds.bbci.co.uk/sport/football/teams/manchester-city/rss.xml"]])
FEED_CLUB_CONTEXT.update({"https://feeds.bbci.co.uk/sport/football/teams/aston-villa/rss.xml":"Aston Villa","https://feeds.bbci.co.uk/sport/football/teams/everton/rss.xml":"Everton","https://feeds.bbci.co.uk/sport/football/teams/wolverhampton-wanderers/rss.xml":"Wolves","https://feeds.bbci.co.uk/sport/football/teams/newcastle-united/rss.xml":"Newcastle United","https://feeds.bbci.co.uk/sport/football/teams/chelsea/rss.xml":"Chelsea","https://feeds.bbci.co.uk/sport/football/teams/arsenal/rss.xml":"Arsenal","https://feeds.bbci.co.uk/sport/football/teams/liverpool/rss.xml":"Liverpool","https://feeds.bbci.co.uk/sport/football/teams/tottenham-hotspur/rss.xml":"Tottenham Hotspur","https://feeds.bbci.co.uk/sport/football/teams/west-ham-united/rss.xml":"West Ham United","https://feeds.bbci.co.uk/sport/football/teams/manchester-city/rss.xml":"Manchester City"})
# Independent club publications; feed health is checked by the collector.
FEEDS.extend([["West Ham World","English","https://westhamworld.co.uk/feed"],["Geordie Boot Boys","English","https://geordiebootboys.com/feed"],["ToffeeWeb","English","https://toffeeweb.com/feed"],["AVillaFan","English","https://avillafan.com/feed"],["Filbertway","English","https://filbertway.com/feed"],["Arsenal News","English","https://arsenalnews.co.uk/feed"],["Man City News","English","https://mancitynews.com/feed"]])
FEED_CLUB_CONTEXT.update({"https://westhamworld.co.uk/feed":"West Ham United","https://geordiebootboys.com/feed":"Newcastle United","https://toffeeweb.com/feed":"Everton","https://avillafan.com/feed":"Aston Villa","https://filbertway.com/feed":"Leicester City","https://arsenalnews.co.uk/feed":"Arsenal","https://mancitynews.com/feed":"Manchester City"})

# Club feeds can carry headlines which refer to the team only by nickname.
# General publications must still match a club through the usual rules.
for team, bbc, guardian in [
    ("Manchester United", "manchester-united", "manchesterunited"),
    ("Arsenal", None, "arsenal"), ("Liverpool", None, "liverpool"),
    ("Chelsea", None, "chelsea"), ("Manchester City", None, "manchestercity"),
    ("Tottenham", None, "tottenham-hotspur"), ("Newcastle United", None, "newcastleunited"),
    ("Everton", None, "everton"), ("Aston Villa", None, "aston-villa"),
    ("West Ham", None, "westhamunited"), ("Wolves", None, "wolves"),
]:
    if bbc:
        url = f"https://feeds.bbci.co.uk/sport/football/teams/{bbc}/rss.xml"
        FEEDS.append(("BBC Sport", "English", url))
        FEED_CLUB_CONTEXT[url] = team
    url = f"https://www.theguardian.com/football/{guardian}/rss"
    FEEDS.append(("The Guardian", "English", url))
    FEED_CLUB_CONTEXT[url] = team

for publisher, domain in [
    ("UtdDistrict", "utddistrict.co.uk"), ("The Republik of Mancunia", "therepublikofmancunia.com"),
    ("Man Utd News", "manutdnews.com"),
    ("Manchester United Latest News", "manchesterunitedlatestnews.com"),
    ("The Busby Babe", "thebusbybabe.sbnation.com"),
    ("Red Devil Armada", "reddevilarmada.com"),
]:
    host = domain.removeprefix("www.")
    if host not in CLUB_SOURCES["Manchester United"]:
        CLUB_SOURCES["Manchester United"].append(host)
    path = "/rss/index.xml" if host.endswith("sbnation.com") else "/feed/"
    FEEDS.append((publisher, "English", "https://" + domain + path))

for publisher, domain in [
    ("The Football Faithful", "thefootballfaithful.com"), ("Football Talk", "football-talk.co.uk"),
    ("EPL Index", "eplindex.com"),
    ("Just Arsenal", "www.justarsenal.com"), ("Anfield Index", "anfieldindex.com"),
    ("Chelsea News", "chelsea.news"), ("The Boy Hotspur", "theboyhotspur.com"),
    ("The Pride of London", "theprideoflondon.com"), ("PSG Talk", "psgtalk.com"),
    ("The Real Champs", "therealchamps.com"), ("JuveFC", "www.juvefc.com"),
    ("Football Whispers", "footballwhispers.com"), ("Football Transfer News", "www.footballtransfernews.net"),
    ("101 Great Goals", "www.101greatgoals.com"), ("The 4th Official", "the4thofficial.net"),
]:
    FEEDS.append((publisher, "English", "https://" + domain + "/feed/"))


FEEDS.extend([
    ("Barça Blaugranes", "English", "https://www.barcablaugranes.com/rss/index.xml"),
    ("talkSPORT", "English", "https://talksport.com/football/feed/"),
])


# Club-specific sources can refer to their own side only by nickname.
# Keep general feeds outside this mapping. Reachability is measured per run.
for team, publisher, domain in [
    ("Manchester United", "CentreDevils", "centredevils.co.uk"),
    ("Manchester United", "Old Trafford Faithful", "oldtraffordfaithful.com"),
    ("Manchester United", "We All Follow United", "weallfollowunited.com"),
    ("Manchester United", "The United Devils", "theuniteddevils.co.uk"),
    ("Manchester United", "Red Rants", "redrants.com"),
    ("Arsenal", "Arsenal Insider", "www.arsenalinsider.com"),
    ("Liverpool", "Liverpool Offside", "liverpooloffside.sbnation.com"),
    ("Manchester City", "City Xtra", "cityxtra.co.uk"),
    ("Chelsea", "Chelsea FC Online", "www.chelseafconline.com"),
    ("Tottenham", "Spurs Community", "www.spurscommunity.co.uk"),
    ("Newcastle United", "NUFC Blog", "www.nufcblog.co.uk"),
    ("Aston Villa", "Aston Villa News", "www.astonvillanews.co.uk"),
    ("Everton", "Royal Blue Mersey", "royalbluemersey.sbnation.com"),
    ("West Ham", "West Ham Zone", "www.westhamzone.com"),
    ("Leeds United", "Leeds United News", "www.leedsunited.news"),
]:
    path = "/rss/index.xml" if domain.endswith(".sbnation.com") else "/feed/"
    url = "https://" + domain + path
    FEEDS.append((publisher, "English", url))
    FEED_CLUB_CONTEXT[url] = team

FEEDS.extend([
    ("TBR Football", "English", "https://tbrfootball.com/feed/"),
    ("The Athletic · Manchester United", "English", "https://www.nytimes.com/athletic/rss/football/manchester-united/"),
    ("The Guardian · European football", "English", "https://www.theguardian.com/football/europeanfootball/rss"),
    ("Bundesliga News", "English", "https://bulinews.com/rss"),
    ("Football Portugal", "English", "https://portugoal.net/?format=feed&type=rss"),
    ("Futebol 365", "Portuguese", "https://www.futebol365.pt/rss/"),
    ("Fichajes.net · England", "Spanish", "https://www.fichajes.net/rss/inglaterra"),
])
FEED_CLUB_CONTEXT["https://www.nytimes.com/athletic/rss/football/manchester-united/"] = "Manchester United"

# Exact sections only. Preserve the query so a general feed on the same host
# never inherits one of these desks. Monitor new candidates on each run.
for team, publisher, section in [
    ("Manchester United", "utdreport", "utdreport.co.uk/category/transfers/feed/"),
    ("Manchester United", "utdreport", "utdreport.co.uk/feed/"),
    ("Arsenal", "Arseblog", "arseblog.com/feed/"),
    ("Arsenal", "Arsenal Mania", "arsenal-mania.com/feed/"),
    ("Arsenal", "Fresh Arsenal", "fresharsenal.com/feed/"),
    ("Arsenal", "Gooner News", "goonernews.com/blog/feed/"),
    ("Arsenal", "Arsenal News", "arsenalnews.co.uk/category/transfers/feed/"),
    ("Leeds United", "LeedsAllOver", "leedsallover.com/category/transfers/feed/"),
    ("Arsenal", "football.london", "www.football.london/arsenal-fc/?service=rss"),
    ("Chelsea", "football.london", "www.football.london/chelsea-fc/?service=rss"),
    ("Tottenham", "football.london", "www.football.london/tottenham-hotspur-fc/?service=rss"),
    ("West Ham", "football.london", "www.football.london/west-ham-united-fc/?service=rss"),
    ("Crystal Palace", "football.london", "www.football.london/crystal-palace-fc/?service=rss"),
    ("Manchester United", "Manchester Evening News", "www.manchestereveningnews.co.uk/all-about/manchester-united-fc?service=rss"),
    ("Manchester City", "Manchester Evening News", "www.manchestereveningnews.co.uk/all-about/manchester-city-fc?service=rss"),
    ("Everton", "Liverpool Echo", "www.liverpoolecho.co.uk/all-about/everton-fc?service=rss"),
    ("Liverpool", "Liverpool Echo", "www.liverpoolecho.co.uk/all-about/liverpool-fc?service=rss"),
    ("Newcastle United", "Chronicle Live", "www.chroniclelive.co.uk/all-about/newcastle-united-fc?service=rss"),
    ("Sunderland", "Chronicle Live", "www.chroniclelive.co.uk/all-about/sunderland-afc?service=rss"),
    ("Aston Villa", "Birmingham Live", "www.birminghammail.co.uk/all-about/aston-villa-fc?service=rss"),
]:
    url="https://"+section
    FEEDS.append((publisher,"English",url))
    FEED_CLUB_CONTEXT[url]=team

for team, tag in [
    ("Hull City","hullcity"), ("Coventry City","coventry"),
    ("Real Madrid","realmadrid"), ("Barcelona","barcelona"), ("Bayern Munich","bayernmunich"),
    ("Borussia Dortmund","borussiadortmund"), ("Juventus","juventus"), ("Inter Milan","internazionale"),
    ("Atletico Madrid","atleticomadrid"), ("Ajax","ajax"), ("Benfica","benfica"), ("Napoli","napoli"),
]:
    url=f"https://www.theguardian.com/football/{tag}/rss"
    FEEDS.append(("The Guardian","English",url))
    FEED_CLUB_CONTEXT[url]=team
FEED_CLUB_CONTEXT.update({
    "https://manutd.one/rss.xml":"Manchester United",
    "https://www.manchestereveningnews.co.uk/all-about/manchester-united-transfer-news?service=rss":"Manchester United",
    "https://www.liverpoolecho.co.uk/all-about/liverpool-fc-transfer-news?service=rss":"Liverpool",
})
FEEDS.extend([
    ("ManUtd.One", "Russian", "https://manutd.one/rss.xml"),
    ("Eyefootball", "English", "https://www.eyefootball.com/rss_news_main.xml"),
    ("The Hard Tackle", "English", "https://thehardtackle.com/category/transfers/feed/"),
])

CLUBS.update({
    "Manchester United":r"\b(?:man(?:chester)?\.?\s+(?:united|utd)|manutd|mufc)\b",
    "Manchester City":r"\b(?:man(?:chester)?\.?\s+city|mcfc)\b",
    "Newcastle United":r"\b(?:newcastle(?! jets\b| united jets\b)(?: (?:utd|united))?|nufc)\b",
    "Tottenham":r"\b(?:tottenham(?: hotspur)?|spurs|thfc)\b",
    "West Ham":r"\b(?:west ham(?: united| utd)?|whufc)\b",
    "Leeds United":r"\b(?:leeds(?: united| utd)?|lufc)\b",
    "Nottingham Forest":r"\b(?:nott(?:ingham|['’]?m|s) forest|nffc)\b",
    "Paris Saint-Germain":r"\b(?:psg|paris (?:saint|st)[ -]germain|paris sg)\b",
})
for team, code in [("Liverpool","lfc"),("Aston Villa","avfc"),("Brighton","bhafc"),
                   ("Crystal Palace","cpfc"),("Ipswich Town","itfc")]:
    CLUBS[team]+=rf"|\b{code}\b"

# Team desks use the exact feed URL. A publisher home page does not
# establish a relationship to any club or a player's destination.
CLUBS.update({
    'Real Betis':r'\b(?:real )?betis(?: balompi[eé])?\b',
    'Rangers':r"(?<!park )(?<!park-)(?<!sligo )(?<!york )\brangers\b",
    'Inter Milan':r'\b(?:inter milan|internazionale|inter(?![ -]miami\b))\b',
    'AC Milan':r'\bac milan\b|(?<!inter )(?<!inter-)\bmilan\b',
})
# Distinctive football aliases. Keep ambiguous city names, initials and
# nicknames out of the general news matcher unless the context is clear.
CLUBS.update({
    'Hull City': r'\bhull(?: city(?: afc)?)?\b(?![\s-]+(?:fc|kr|kingston rovers|rugby|university)\b)|\bhcafc\b',
    'Coventry City': r'\bcoventry(?: city)?\b(?![\s-]+(?:rugby|university|united|bears|blaze)\b)',
    'Wolves': r'\bwolverhampton(?: wanderers)?\b|\bwolves\b',
    'Wrexham': r'\bwrexham\b|\bwxmafc\b',
    'Fulham': r'\bfulham\b|\bcottagers\b',
    'Brentford': r'\bbrentford\b|\bbrentfordfc\b',
})
CLUB_DESKS = [
    ('The Athletic', 'https://www.nytimes.com/athletic/rss/football/'+key+'/', team)
    for key,team in [
        ('arsenal','Arsenal'), ('aston-villa','Aston Villa'), ('bournemouth','Bournemouth'),
        ('brighton-and-hove-albion','Brighton'), ('chelsea','Chelsea'), ('everton','Everton'),
        ('leeds-united','Leeds United'), ('liverpool','Liverpool'),
        ('manchester-city','Manchester City'), ('newcastle-united','Newcastle United'),
        ('nottingham-forest','Nottingham Forest'), ('tottenham-hotspur','Tottenham'),
        ('west-ham-united','West Ham'), ('wolverhampton-wanderers','Wolves'),
        ('real-madrid','Real Madrid'), ('bayern-munich','Bayern Munich'),
    ]
] + [
    ('BBC Sport','https://feeds.bbci.co.uk/sport/football/teams/celtic/rss.xml','Celtic'),
    ('BBC Sport','https://feeds.bbci.co.uk/sport/football/teams/rangers/rss.xml','Rangers'),
    ('The Guardian','https://www.theguardian.com/football/celtic/rss','Celtic'),
    ('The Guardian','https://www.theguardian.com/football/rangers/rss','Rangers'),
    ('The Guardian','https://www.theguardian.com/football/parisstgermain/rss','Paris Saint-Germain'),
    ('Arsenal Station','https://www.arsenalstation.com/feed/','Arsenal'),
    ('Grand Old Team','https://www.grandoldteam.com/feed/','Everton'),
    ('Celtic Quick News','https://www.celticquicknews.co.uk/feed/','Celtic'),
    ('Green Street Hammers','https://greenstreethammers.com/feed/','West Ham'),
    ('West London Sport','https://www.westlondonsport.com/feed/',None),
    ('Man United News','https://manunitednews.com/feed/','Manchester United'),
    ('Mirror Football','https://www.mirror.co.uk/all-about/manchester-united-fc?service=rss','Manchester United'),
    ('Mirror Football','https://www.mirror.co.uk/sport/football/transfer-news/?service=rss',None),
    ('Manchester Evening News','https://www.manchestereveningnews.co.uk/all-about/manchester-city-transfer-news?service=rss','Manchester City'),
    ('Liverpool Echo','https://www.liverpoolecho.co.uk/all-about/everton-fc-transfer-news?service=rss','Everton'),
    ('Birmingham Live','https://www.birminghammail.co.uk/all-about/aston-villa-transfer-news?service=rss','Aston Villa'),
    ('Anfield Watch','https://www.anfieldwatch.co.uk/liverpool-fc/news/feed/','Liverpool'),
    ('CaughtOffside','https://www.caughtoffside.com/tags/premier-league/manchester-united/feed/','Manchester United'),
    ('The Athletic','https://www.nytimes.com/athletic/rss/football/fc-barcelona/','Barcelona'),
]
def feed_key(url):
    u=urllib.parse.urlsplit(url)
    return (u.netloc.lower().removeprefix("www."),u.path.rstrip("/"),u.query)

# Only dedicated club sections may supply a missing club. Regional football
# pages still need an explicit club match. A section never proves a transfer.
REGIONAL_FEEDS = (
    ('The Leader · Wrexham AFC','English','https://www.leaderlive.co.uk/sport/wrexham_afc/rss/','Wrexham'),
    ('North Wales Live · Wrexham','English','https://www.dailypost.co.uk/all-about/wrexham-afc?service=rss','Wrexham'),
    ('Talking Wolves','English','https://talkingwolves.co.uk/feed/','Wolves'),
    ('REAL TOTAL','German','https://www.realtotal.de/feed/','Real Madrid'),
    ('Hull Live · Football','English','https://www.hulldailymail.co.uk/sport/football/?service=rss',None),
    ('Coventry Live · Football','English','https://www.coventrytelegraph.net/sport/football/?service=rss',None),
    ('Tutto Bologna Web','Italian','https://www.tuttobolognaweb.it/feed','Bologna'),
    ('Firenze Viola','Italian','https://www.firenzeviola.it/rss/','Fiorentina'),
    ('Calcio Napoli 1926','Italian','https://www.calcionapoli1926.it/feed','Napoli'),
    ('FC Inter 1908','Italian','https://www.fcinter1908.it/feed','Inter Milan'),
    ('FootMarseille','French','https://www.footmarseille.com/feed','Marseille'),
    ('Fútbol Francés','Spanish','https://www.futbolfrances.com/feed/',None),
)
for label, language, endpoint, team in REGIONAL_FEEDS:
    FEEDS.append((label,language,endpoint))
    if team: FEED_CLUB_CONTEXT[endpoint]=team

_existing_keys={feed_key(url) for _,_,url in FEEDS} | {feed_key(url) for _,url,_ in CLUB_DESKS}
EXTRA_DESKS=[desk for desk in league_desks() if feed_key(desk[1]) not in _existing_keys]
CLUB_DESKS.extend(EXTRA_DESKS)
for label, endpoint, team in CLUB_DESKS:
    FEEDS.append((label,'English',endpoint))
    if team: FEED_CLUB_CONTEXT[endpoint]=team

CANONICAL_TEAMS={"Tottenham Hotspur":"Tottenham","West Ham United":"West Ham"}
FEED_CLUB_CONTEXT={url:CANONICAL_TEAMS.get(team,team) for url,team in FEED_CLUB_CONTEXT.items()}
CONTEXT={feed_key(url):team for url,team in FEED_CLUB_CONTEXT.items()}

EXTRA_KEYS={feed_key(url) for _,url,_ in EXTRA_DESKS}
DESK_KEYS={feed_key(url) for _,url,_ in CLUB_DESKS}
REGIONAL_KEYS={feed_key(url) for _,_,url,_ in REGIONAL_FEEDS}
DESK_KEYS.update(REGIONAL_KEYS)
EXTRA_KEYS.update(REGIONAL_KEYS)
# Carry the desk only to its reviewed replacement, never to the entire host.
for old_url, replacement in ALTERNATIVES.items():
    if old_url in FEED_CLUB_CONTEXT:
        CONTEXT[feed_key(replacement)] = FEED_CLUB_CONTEXT[old_url]
        DESK_KEYS.add(feed_key(replacement))


def off_topic_transfer(row):
    """Apply the same checks to incoming, retained and historical feed rows."""
    # These general publishers return their whole news feed on transfer tag URLs.
    host = (urllib.parse.urlsplit(row.get("url") or "").hostname or "").removeprefix("www.")
    if host in {"bhaz.com.br", "ndmais.com.br", "nation.cymru", "nationcymru.dev"}:
        text = (row.get("title") or "") + " " + (row.get("snippet") or "")
        if not (is_transfer(text, row.get("url") or "") or re.search(
                r"\b(?:contrata(?:ção|ções|r|do)?|reforço|empréstimo|renova|negocia|assina|transferência|acerto)\b",
                text, re.I)):
            return True
    return topic_check(row.get('title') or '',row.get('snippet') or '',row.get('club'),row.get('article_direction'))

@lru_cache(maxsize=65536)
def topic_check(headline,snippet,club,direction):
    title=html.unescape(headline)
    summary=html.unescape(snippet)
    if re.search(r'\b(?:bid to sell alcohol|licen[cs]e to sell alcohol|promotion bid back on track|sponsor issues|team of the year|likely lineups? .{0,6}tv info)\b',title,re.I):
        return True
    if re.search(r'\bmarket[- ]value rankings?\b',title,re.I) and not re.search(
            r'\b(?:bid|offer|talks|targeting|interest in|move for|signing)\b',title,re.I):
        return True
    # An article in a transfer section still needs to be about a current move.
    if re.search(r"\b(?:red card tackle|duels won|finest game|(?:breathless|goalless) draw|recurring [\w ]+ problem|things (?:we )?(?:spotted|learned)|player ratings|match reaction|post[- ]match verdict|highlights? and goals|starting (?:xi|line[- ]?up)|predicted (?:xi|line[- ]?up)|player of the match)\b",title,re.I):
        if (not is_transfer(title) and not is_transfer(summary)
                and not re.search(r'\b(?:offer|talks|shortlisted|approach|move for|interested in|targeting|exit|sale|agent|contract|pursuit)\b',title+' '+summary,re.I)):
            return True
    if re.search(r"\b(?:story of signing|looking back (?:at|on)|years? on from|months? on from|anniversary of|on this day)\b",title,re.I):
        if not (TRANSFER_PHRASES.search(title) or MOVE_PHRASES.search(title) or WINDOW_NEWS.search(title)):
            return True
    if re.search(r'\b(?:plus (?:the )?premier league round[- ]?up and all the latest updates|several transfer stories including|round[- ]?up of (?:all )?the latest transfer)',summary,re.I):
        return True
    # Shared league guides and rolling live blogs can be syndicated to every desk.
    if re.search(r"\btransfer tiers\b",title,re.I) and re.search(r"\b(?:experts?|top \d+ options|introducing)\b",title,re.I):
        return True
    if re.search(r"^(?:breaking\s+)?transfer (?:news|updates) live\s*:",title,re.I):
        return True
    if re.search(r"\b(?:runs through the biggest transfer headlines|this week.s transfer round[- ]?up)\b",summary,re.I):
        return True
    if title.count(',')>=2 and re.search(r'(?:&|and) more[.!…]*$',title,re.I):
        return True
    pattern=CLUBS.get(club)
    if not pattern or club=='Other clubs':return False
    text=title+' '+summary
    former=r'\b(?:ex|former|one[- ]time)[\s‑–-]+(?:'+pattern+r')\b'
    active=re.sub(former,'',text,flags=re.I)
    if re.search(pattern,active,re.I):return False
    if active!=text:return True
    # Feed tags alone cannot add a third club to a two-club story.
    if direction in ('arrival','departure'):return False
    return sum(bool(m.search(title)) for m in STORY_TEAMS)>=2

# Unambiguous local names. Keep generic nicknames out of the global matcher.
for team, local in {
    "Juventus":r"\bjuve\b|ユヴェントス|ユーヴェ",
    "Bayern Munich":"バイエルン",
    "Liverpool":"リヴァプール|リバプール",
    "Arsenal":"アーセナル",
    "Manchester United":"マンチェスター・ユナイテッド",
    "Manchester City":"マンチェスター・シティ",
    "Real Madrid":"レアル・マドリード",
}.items():
    CLUBS[team] += "|" + local

STORY_TEAMS=[re.compile(p,re.I) for c,p in CLUBS.items() if c!='Other clubs']

def clean_feed_title(raw):
    title=" ".join(html.unescape(raw).split())
    if title.startswith("<![CDATA[") and title.endswith("]]>"):
        title=title[9:-3].strip()
    return title


def story_clubs(title,url,transfer):
    clubs=[club for club,pattern in CLUBS.items() if re.search(pattern,title,re.I)]
    host=(urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    if transfer:
        # Restrict nicknames to football phrasing and exclude common collisions.
        for club, alias, collision in (
            ('Brentford', r'\bthe bees\b', r'\bbarnet\b'),
            ('Coventry City', r'\bsky blues\b', r'\b(?:man(?:chester)? city|sydney|mcfc|lazio)\b'),
            ('Wrexham', r'\bred dragons\b', r'\b(?:wales|welsh national team)\b'),
        ):
            if (not re.search(collision, title, re.I)
                    and re.search(alias + r'\s+(?:eye|target|sign|bid|agree|plot|want|land|chase|join|seal|offer|set to|linked)\b', title, re.I)):
                clubs.append(club)
    key=feed_key(url)
    context=CONTEXT.get(key)
    # Club desks sometimes carry unrelated roundups. Prefer the named teams.
    if not clubs or (transfer and key not in DESK_KEYS):
        if context: clubs.append(context)
        clubs.extend(c for c,domains in CLUB_SOURCES.items() if host in domains)
    return list(dict.fromkeys(clubs))

def article_link(entry,feed):
    candidates=[]
    for node in entry.findall("link"):
        if node.get("rel","alternate")=="alternate":
            candidates.append(node.get("href") or node.text or "")
    guid=entry.find("guid")
    if guid is not None and guid.get("isPermaLink","true").lower()=="true":
        candidates.append(guid.text or "")
    for value in candidates:
        value=value.strip()
        if value.startswith("/") and not value.startswith("//"):
            value=urllib.parse.urljoin(feed,value)
        try:
            if value.startswith("https://") and urllib.parse.urlsplit(value).hostname:
                return value
        except ValueError:
            continue
    return ""

def merge_report(previous,current):
    if not previous:return current
    # Do not let later fetch order demote a transfer or rewind a newer headline.
    older,newer=sorted((previous,current),key=lambda row:date(row["date"]))
    result={**older,**newer}
    if older["kind"]=="transfer" and "/reactions/" not in urllib.parse.urlsplit(newer["url"]).path:
        result["kind"]="transfer"
    return result

FEEDS = list({feed[2].rstrip("/"): feed for feed in FEEDS}.values())


def retain_reports(rows, limit=10000, stats=None):
    # Feed timestamps can represent the same instant in different time zones.
    # Deduplicate newest first and re-evaluate the retained news backlog too.
    seen=set()
    articles={}
    for row in sorted(rows,key=lambda x:date(x["date"]),reverse=True):
        key=(row["club"],re.sub(r"\W+"," ",row["title"].lower()).strip())
        url_key = article_key(row["url"])
        if not url_key: continue
        identity = (row["club"], url_key)
        # A newer duplicate title must not hide an older transfer classification
        # on the very same URL. Keep different clubs as separate associations.
        if identity not in articles and key in seen: continue
        seen.add(key)
        if row["kind"]=="news" and is_transfer(row["title"],row["url"]):
            row=dict(row,kind="transfer")
        if identity not in articles:
            articles[identity] = row
        elif row["kind"] == "transfer" and "/reactions/" not in urllib.parse.urlsplit(articles[identity]["url"]).path:
            articles[identity] = dict(articles[identity], kind="transfer")
    if stats is not None:
        stats.update(limit=limit, eligible=len(articles), dropped=max(0,len(articles)-limit),
                     transfers_dropped=max(0,sum(x["kind"]=="transfer" for x in articles.values())-limit))
    ranked=sorted(articles.values(),key=lambda x:x["kind"]!="transfer")
    # Keep one transfer per named club before filling a saturated edition.
    # Never displace a transfer with general news or exceed the caller's cap.
    if len(ranked)>limit:
        first={}
        for i,row in enumerate(ranked):
            if row["kind"]=="transfer" and row["club"] in CLUBS:
                first.setdefault(row["club"],i)
        if len(first)<=limit:
            reserved=set(first.values())
            ranked=[ranked[i] for i in first.values()]+[r for i,r in enumerate(ranked) if i not in reserved]
    if len(ranked)>limit:
        print("Retention cap reached, dropped",len(ranked)-limit,"deduplicated reports")
    retained=ranked[:limit]
    retained.sort(key=lambda x:date(x["date"]),reverse=True)
    return retained

def unique_feeds(feeds):
    # Configured feeds come first, before any discovered aliases.
    unique={}
    for feed in feeds:
        path=urllib.parse.urlsplit(feed[2]).path.lower()
        if '/comments/feed' in path: continue
        unique.setdefault(feed_key(feed[2]),feed)
    return list(unique.values())


FEEDS = unique_feeds(active_feeds(FEEDS, feed_key))
RETIRED_KEYS = {feed_key(url) for url in RETIRED}


def write_snapshot(path, snapshot):
    # A failed serialization or interrupted write must leave the last edition intact.
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
        temporary = Path(out.name)
        try:
            json.dump(snapshot, out, ensure_ascii=False, indent=2)
            out.close()
            temporary.chmod(0o644)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def source_health(sources, previous, now):
    """Feed health survives partial outages without advancing the source clock."""
    prior = {feed_key(s['url']): s for s in previous
             if isinstance(s, dict) and isinstance(s.get('url'), str)}
    counts = dict(total=len(sources), recent=0, stale=0, unknown=0, failed=0,
                  recovered=0, repeated_failures=0, retries=0)
    for source in sources:
        old = prior.get(feed_key(source['url']), {})
        streak = old.get('consecutive_failures', 0)
        if type(streak) is not int or streak < 0:
            streak = 0
        ok = source['status'] == 'reachable'
        last = date(old.get('last_success'))
        source['last_success'] = (now.isoformat() if ok else
                                  last.isoformat() if last and last <= now else None)
        source['consecutive_failures'] = 0 if ok else min(streak + 1, 1000000)
        counts[source['freshness'] if ok else 'failed'] += 1
        counts['retries'] += int(source.get('attempts', 1) > 1)
        counts['recovered'] += int(ok and streak > 0)
        counts['repeated_failures'] += int(not ok and streak >= 2)
    return counts


def report_health(counts, sources):
    line = ' · '.join(f"{key.replace('_', ' ')} {value}" for key, value in counts.items())
    print('RSS health:', line)
    failures = {}
    for source in sources:
        if source['status'] != 'failed':
            continue
        reason = ('HTTP ' + str(source['http_status']) if 'http_status' in source
                  else source.get('failure_detail') or source.get('error_type', 'Unknown'))
        failures[reason] = failures.get(reason, 0) + 1
    if failures:
        breakdown = ' · '.join(f'{key} {count}' for key, count in sorted(failures.items()))
        print('Failure breakdown:', breakdown)
        line += '\n\n' + breakdown
    if counts['recent'] == 0 or counts['failed'] * 2 >= counts['total']:
        print('::warning::RSS collection degraded. Check the source health summary.')
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as out:
            out.write('### RSS collection health\\n\\n' + line + '\\n')


PRIORITY_CLUBS = ('Manchester United','Chelsea','Arsenal','Liverpool','Barcelona','Real Madrid')


def priority_hosts():
    return {domain for club in PRIORITY_CLUBS for domain in CLUB_SOURCES.get(club, ())}


def priority_order(feeds):
    hosts=priority_hosts()
    def tier(i):
        key=feed_key(feeds[i][2])
        return not (key[0] in hosts or CONTEXT.get(key) in PRIORITY_CLUBS)
    return sorted(range(len(feeds)),key=tier)


def rss_batch(feeds, previous, now, segmented, limit=240, priority=48):
    """Select by persisted check time, so delayed or missed triggers never skip a shard."""
    order = priority_order(feeds)
    last_full = date((previous.get('collection') or {}).get('last_full'))
    updated = date(previous.get('updated'))
    if (not segmented or len(order) <= limit or previous.get('demo') or not previous.get('items')
            or not updated or not now-dt.timedelta(hours=1) < updated <= now
            or not last_full or not now-dt.timedelta(hours=6) < last_full <= updated):
        return order, {}
    prior = {row['url']:row for row in previous.get('sources') or [] if isinstance(row,dict) and row.get('url')}
    known, checked, new = {}, {}, []
    for i in order:
        title, language, url = feeds[i]
        row = prior.get(url, {})
        stamp = date(row.get('last_checked'))
        if (not stamp or stamp > now or row.get('title') != title or row.get('language') != language
                or row.get('status') not in ('reachable','failed')):
            new.append(i)
        else:
            known[i], checked[i] = row, stamp
    if len(new) > limit // 2:
        return order, {}
    # Stable ties favour club specialists. Reserve most capacity for oldest checks.
    active = [i for i, row in known.items() if row['status']=='reachable'
              and row['language']=='English' and row.get('transfer_reports',0)>0
              and (date(row.get('latest_entry')) or last_full-dt.timedelta(days=1)) >= now-dt.timedelta(hours=6)]
    active.sort(key=lambda i: -known[i]['transfer_reports'])
    chosen = set(new + active[:priority])
    rotation = sorted((i for i in known if i not in chosen), key=checked.get)
    chosen.update(rotation[:limit-len(chosen)])
    return [i for i in order if i in chosen], {i:row for i,row in known.items() if i not in chosen}


def combine_health(results, skipped, previous, now):
    current = [s for _,s in results.values()]
    health = source_health(current, previous, now)
    for source in current:
        source['last_checked'] = now.isoformat()
    by_index = {i:s for i,(_,s) in results.items()}
    for i, old in skipped.items():
        row = by_index[i] = old.copy()
        latest = date(row.get('latest_entry'))
        if row['status']=='failed':
            health['failed'] += 1
            health['repeated_failures'] += int(row.get('consecutive_failures',0)>=3)
        else:
            row['freshness'] = ('unknown' if not latest else
                                'recent' if latest>=now-dt.timedelta(days=3) else 'stale')
            health[row['freshness']] += 1
    health.update(total=len(by_index), checked=len(current), skipped=len(skipped))
    return [by_index[i] for i in sorted(by_index)], health


def main(publish_health=False):
    state=Path('discovery-state.json')
    if state.exists():
        FEEDS.extend(v['feed'] for v in json.loads(state.read_text()).values() if v.get('feed'))
    # Do not request a publisher twice for www or trailing-slash aliases.
    FEEDS[:]=unique_feeds(f for f in FEEDS if feed_key(f[2]) not in RETIRED_KEYS)
    # Dispatch specialists first, preserve canonical merge order and source identity.
    path=Path("data.json")
    old=json.loads(path.read_text()) if path.exists() else {}
    order, skipped=rss_batch(FEEDS,old,NOW,os.getenv('AF_RSS_SEGMENTED')=='1')
    print(f"RSS {'rotation' if skipped else 'full scan'}: checking {len(order)}/{len(FEEDS)}")
    with cf.ThreadPoolExecutor(max_workers=16) as pool:
        fetched=dict(zip(order,pool.map(fetch,[FEEDS[i] for i in order])))
    results=[fetched[i] for i in sorted(fetched)]
    sources=[s for _,s in results]
    print('Unchanged feeds reused:',sum(bool(s.pop('reused',False)) for s in sources),
          'HTTP 304:',sum(bool(s.pop('not_modified',False)) for s in sources))
    for batch,source in results:
        source['transfer_reports']=len({key for x in batch if x['kind']=='transfer' and (key:=article_key(x['url']))})
        source['unique_reports']=len({key for x in batch if (key:=article_key(x['url']))})
    all_sources,health=combine_health(fetched, skipped, old.get('sources') or [], NOW)
    if publish_health:
        report_health(health, all_sources)
    if not any(s["status"]=="reachable" for s in sources): raise SystemExit("All feeds failed; preserving existing data")
    print("Feed freshness:", {state: sum(s["freshness"] == state for s in sources)
                              for state in ("recent", "stale", "unknown")})
    if not any(s["freshness"] == "recent" for s in sources):
        raise SystemExit("No recent feed entries; preserving existing data")
    rows={} 
    for x in ([] if old.get("demo") else old.get("items",[]))+[x for batch,_ in results for x in batch]:
        if "CDATA[" in x["title"]: x["title"]=clean_feed_title(x["title"])
        if excluded(x["title"],x["url"]) or excluded(x.get("title_en",""),x["url"]): continue
        if x.get("kind")=="transfer" and off_topic_transfer(x): continue
        d=date(x.get("date",""))
        if d and NOW-dt.timedelta(days=3)<=d<=NOW+dt.timedelta(minutes=10): rows[x["id"]]=merge_report(rows.get(x["id"]),x)
    retention={}
    retained=retain_reports(rows.values(),stats=retention)
    if not retained or not any(batch for batch,_ in results):
        raise SystemExit('No usable RSS reports; preserving existing data')
    snapshot=dict(retention=retention,demo=False,updated=NOW.isoformat(),items=retained,sources=all_sources,source_health=health,
                  collection=dict(mode='rotation' if skipped else 'full',checked=len(order),total=len(FEEDS),
                                  last_full=old['collection']['last_full'] if skipped else NOW.isoformat()))
    for meta_key in ("player_metadata","article_extraction_summary","discovery_summary"):
        if meta_key in old: snapshot[meta_key]=old[meta_key]
    write_snapshot(path, snapshot)
    print(len(retained),"reports;",sum(s["status"]=="reachable" for s in sources),"reachable feeds this run")
if __name__=="__main__": main(publish_health=True)
