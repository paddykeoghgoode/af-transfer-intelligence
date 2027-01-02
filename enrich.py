from functools import lru_cache
import json,re,unicodedata
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlsplit
from collect import CLUBS, date
from article_url import article_key
COUNTRIES={"ie":"Ireland","ca":"Canada","ke":"Kenya","au":"Australia","nz":"New Zealand","in":"India","id":"Indonesia","vn":"Vietnam","my":"Malaysia","sg":"Singapore","th":"Thailand","lk":"Sri Lanka","np":"Nepal","uy":"Uruguay","py":"Paraguay","ec":"Ecuador","hn":"Honduras","ni":"Nicaragua","us":"United States","kr":"South Korea","uk":"United Kingdom","it":"Italy","es":"Spain","fr":"France","de":"Germany","pt":"Portugal","br":"Brazil","ar":"Argentina","nl":"Netherlands","be":"Belgium","tr":"Turkey","jp":"Japan","kr":"South Korea","mx":"Mexico","co":"Colombia","cl":"Chile","pl":"Poland","hr":"Croatia","rs":"Serbia","se":"Sweden","no":"Norway","dk":"Denmark","gr":"Greece","ro":"Romania","cz":"Czechia","ng":"Nigeria","gh":"Ghana","za":"South Africa"}
DOMAIN_COUNTRIES = {
    "northerntribune.ca": "Canada", "pepeta.co.ke": "Kenya", "extratime.com": "Ireland",
    "canadasoccer.com": "Canada", "onesoccer.ca": "Canada", "mlssoccer.com": "United States",
    "theblazingmusket.com": "United States", "phillysoccerpage.net": "United States",
    "thecup.us": "United States", "uslchampionship.com": "United States",
    "shekicks.net": "United Kingdom", "fawslfulltime.co.uk": "United Kingdom",
    "scotwomensfootball.com": "United Kingdom", "mykhel.com": "India",
    "thehindu.com": "India", "thepapare.com": "Sri Lanka", "goalnepal.com": "Nepal",
    "bola.com": "Indonesia", "bolalob.com": "Indonesia", "superball.id": "Indonesia",
    "bongda24h.vn": "Vietnam", "eyefootball.com": "United Kingdom",
    "lemonde.fr": "France", "maxifoot.fr": "France", "maxifoot.com": "France",
}
def publisher_country(host):
    host=host.removeprefix("www.")
    for domain,country in DOMAIN_COUNTRIES.items():
        if host==domain or host.endswith("."+domain): return country
    return COUNTRIES.get(host.split(".")[-1],"Unknown")

LEAGUES={"Premier League":"Manchester United|Manchester City|Arsenal|Liverpool|Chelsea|Tottenham|Newcastle United|Aston Villa|Everton|Leeds United|Brighton|Fulham|Brentford|Crystal Palace|Nottingham Forest|Sunderland|Bournemouth|Hull City|Coventry City|Ipswich Town","Serie A":"AC Milan|Inter Milan|Juventus|Napoli|Roma|Lazio|Fiorentina|Atalanta|Bologna","La Liga":"Real Madrid|Barcelona|Atletico Madrid|Valencia|Sevilla|Real Betis|Villarreal","Ligue 1":"Paris Saint-Germain|Marseille|Lyon|Monaco|Lille","Bundesliga":"Bayern Munich|Borussia Dortmund|Bayer Leverkusen|Eintracht Frankfurt|RB Leipzig|VfB Stuttgart|Werder Bremen|Hamburg|Borussia Monchengladbach|Wolfsburg","Eredivisie":"Ajax|PSV|Feyenoord|AZ Alkmaar|FC Twente","Primeira Liga":"Benfica|Porto|Sporting CP","Super Lig":"Galatasaray|Fenerbahce|Besiktas|Trabzonspor"}
# 2026/27 season. The dashboard reads current coverage, not historical standings.
LEAGUES.update({
    "Championship": "West Ham|Wolves|Burnley",
    "League of Ireland": "Shamrock Rovers|Bohemians|St Patrick's Athletic|Derry City|Shelbourne|Dundalk|Galway United|Drogheda United|Sligo Rovers|Cork City|Waterford|Cobh Ramblers",
    "MLS": "Inter Miami|LA Galaxy|LAFC|Toronto FC|Vancouver Whitecaps|CF Montréal|Seattle Sounders|New York Red Bulls|New York City FC",
    "Canadian Premier League": "Forge FC|Halifax Wanderers|Atlético Ottawa",
    "NWSL": "Gotham FC|Portland Thorns|Washington Spirit|San Diego Wave",
    "Indian Super League": "Kerala Blasters|Mohun Bagan|Mumbai City|Bengaluru FC",
    "J.League": "Vissel Kobe|Urawa Red Diamonds",
})
LEAGUE={c:l for l,cs in LEAGUES.items() for c in cs.split("|")}
WOMENS_SOURCES={"The Guardian Women's Football","She Kicks","WSL Full-Time","Our Game Magazine","Scottish Women's Football"}
def report_league(row):
    title=row.get("title","")+" "+row.get("title_en","")
    if row.get("source") in WOMENS_SOURCES or re.search(r"\b(?:women(?:'s|’s)?|WSL|NWSL|frauen|f[eé]minin|femenino)\b",title,re.I):
        return LEAGUE[row["club"]] if LEAGUE.get(row["club"])=="NWSL" else "Women's football / unclassified"
    canonical={"West Ham United":"West Ham","Tottenham Hotspur":"Tottenham","AFC Bournemouth":"Bournemouth"}
    return LEAGUE.get(canonical.get(row["club"],row["club"]),"Other / unclassified")
@lru_cache(maxsize=65536)
def norm(s): return "".join(c for c in unicodedata.normalize("NFKD",s.lower().replace("’","'")) if not unicodedata.combining(c))
# Capitalized-word runs with optional surname particles; still a heuristic, not entity verification.
NAME_PARTICLES={"de","da","do","dos","das","del","di","van","von","der","den","al","bin","la","le","du"}
NAME_BLOCK=set("""transfer transfers mercato news report reports latest exclusive united city football club clubs premier league serie real madrid milan sport sports summer winter january december according former coach manager deal deals star target update manchester arsenal chelsea liverpool england france italy spain germany brazil portugal argentina scotland ireland wales world cup champions europa athletic afc fc cf sc international national daily evening morning today breaking official confirmed signing signs signed sign loan move agreement offers player players goalkeeper defender midfielder striker winger forward new york north south footballer rumours rumor rumour rumors transfermarkt sky man utd says sets set wants wants linked link liverpool joins join contract fee latest good bad new shock interest watch clear message first second third last next canadian american british french spanish german italian brazilian portuguese irish dutch belgian turkish african kenyan indian japanese in on at for from with to the of by as an a is are has have after before through into over plus says said sees makes made wants will can could may might reportedly potential starting lineup ratcliffe glazer glazers sir urges urge tipped relegation survival verdict shortlist replacement enquiry enquiries inquiry negotiations opportunity terminated unimpressed christmas eve promise failed dismal grim realities""".split())
NAME_TOKEN=re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*",re.UNICODE)
# Separate transfer vocabulary from names in title-case international headlines.
NAME_BLOCK.update("calciomercato juve trattativa colpo acquisto prestito offerta accordo mercato transfert transferts accord fichaje fichajes fichar fichó oferta fichou reforço contratação".split())
NAME_BLOCK.update(norm(word) for word in tuple(NAME_BLOCK))

def names(s):
    out=[]
    blocked={norm(c) for c in CLUBS}|{"fabrizio romano","david ornstein","matteo moretto","gianluca di marzio","florian plettenberg"}
    def add(parts):
        while parts and norm(parts[-1]) in NAME_PARTICLES: parts.pop()
        if not 2<=len(parts)<=4: return
        n=" ".join(parts); key=norm(n)
        if key in blocked or any((key in c and len(key)>5) or (" "+c+" ") in (" "+key+" ") for c in blocked): return
        out.append(n)
    run=[]
    last_end=None
    for m in NAME_TOKEN.finditer(s):
        token=m.group(); key=norm(token)
        if last_end is not None and not s[last_end:m.start()].isspace():
            add(run); run=[]
        last_end=m.end()
        if key in NAME_BLOCK:
            add(run); run=[]
        elif token[0].isupper() and len(token)>1 and any(c.islower() for c in token[1:]):
            run.append(token)
        elif run and key in NAME_PARTICLES:
            run.append(token)
        else:
            add(run); run=[]
    add(run)
    return list(dict.fromkeys(out))[:8]
def attribute_group(club, player, rows):
    """Earliest observed publication in this group, not proof of authorship."""
    valid = [(date(x.get('date')), article_key(x.get('url')), x) for x in rows]
    valid = [(when,key,x) for when,key,x in valid if when and key]
    if not valid:
        return
    when, _, first = min(valid, key=lambda entry: (entry[0],entry[1]))
    urls = {key for _,key,_ in valid}
    publishers = {urlsplit(x['url']).hostname.removeprefix('www.') for _,_,x in valid}
    english = any(x.get('language')=='English' for _,_,x in valid)
    for _,_,x in valid:
        x.update(related_reports=len(urls), related_publishers=len(publishers),
                 earliest_detected_source=first['source'], earliest_detected_url=first['url'],
                 earliest_detected_at=when.isoformat(), english_match_detected=english,
                 story_key=club+'|'+player)


def main():
    p=Path("data.json"); d=json.loads(p.read_text())
    state=Path("discovery-state.json")
    discovery=json.loads(state.read_text()) if state.exists() else {}
    enrich_data(d, discovery)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2))


def enrich_data(d, discovery):
    """Apply identical headline analysis to the public wire and private snapshots."""
    groups=defaultdict(list)
    for s in d["sources"]:
        h=(urlsplit(s["url"]).hostname or "").removeprefix("www.")
        s["country"]=publisher_country(h)
        if discovery.get(h,{}).get("feed"): s["validated_at"]=discovery[h].get("checked")
    for x in d["items"]:
        h=x.get("publisher_domain") or (urlsplit(x["url"]).hostname or "")
        x["country"]=publisher_country(h)
        x["league"]=report_league(x)
        if x["kind"]!="transfer": continue
        # Keep candidates from both original and translated headlines, deduplicated by spelling.
        author_key=norm(x.get("author") or "")
        candidates=[n for n in names(x["title"])+names(x.get("title_en") or "") if not author_key or norm(n)!=author_key]
        existing=x.get("possible_players") or []
        existing_is_author=bool(author_key and len(existing)==1 and isinstance(existing[0],str) and norm(existing[0])==author_key)
        if existing_is_author or not (x.get("player_evidence")==["structured_article"] and len(existing)==1):
            x["possible_players"]=list({norm(n):n for n in candidates}.values())[:8]
            for field in ("player_evidence","article_direction","article_report_type"):
                x.pop(field,None)
        # Collection merges fields from the previous snapshot, so remove stale grouping results.
        for field in ("related_reports","related_publishers","earliest_detected_source","earliest_detected_url","earliest_detected_at","english_match_detected","story_key"):
            x.pop(field,None)
        if x["club"]!="Other clubs" and len(x["possible_players"])==1:
            groups[(x["club"],norm(x["possible_players"][0]))].append(x)
    for (club,player),rows in groups.items():
        attribute_group(club,player,rows)
    d["discovery_summary"]={"tested":len(discovery),"validated":sum(bool(v.get("feed")) for v in discovery.values())}

if __name__=="__main__": main()
