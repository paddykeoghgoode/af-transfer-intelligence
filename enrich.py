import json,re,unicodedata
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlsplit
from collect import CLUBS
COUNTRIES={"uk":"United Kingdom","it":"Italy","es":"Spain","fr":"France","de":"Germany","pt":"Portugal","br":"Brazil","ar":"Argentina","nl":"Netherlands","be":"Belgium","tr":"Turkey","jp":"Japan","kr":"South Korea","mx":"Mexico","co":"Colombia","cl":"Chile","pl":"Poland","hr":"Croatia","rs":"Serbia","se":"Sweden","no":"Norway","dk":"Denmark","gr":"Greece","ro":"Romania","cz":"Czechia","ng":"Nigeria","gh":"Ghana","za":"South Africa"}
LEAGUES={"Premier League":"Manchester United|Manchester City|Arsenal|Liverpool|Chelsea|Tottenham|Newcastle United|Aston Villa|West Ham|Everton|Leeds United|Brighton|Fulham|Brentford|Crystal Palace|Nottingham Forest|Wolves","Serie A":"AC Milan|Inter Milan|Juventus|Napoli|Roma|Lazio|Fiorentina|Atalanta|Bologna","La Liga":"Real Madrid|Barcelona|Atletico Madrid|Valencia|Sevilla|Real Betis|Villarreal","Ligue 1":"Paris Saint-Germain|Marseille|Lyon|Monaco|Lille","Bundesliga":"Bayern Munich|Borussia Dortmund|Bayer Leverkusen|Eintracht Frankfurt|RB Leipzig|VfB Stuttgart|Werder Bremen|Hamburg|Borussia Monchengladbach|Wolfsburg","Eredivisie":"Ajax|PSV|Feyenoord|AZ Alkmaar|FC Twente","Primeira Liga":"Benfica|Porto|Sporting CP","Super Lig":"Galatasaray|Fenerbahce|Besiktas|Trabzonspor"}
LEAGUE={c:l for l,cs in LEAGUES.items() for c in cs.split("|")}
def norm(s): return "".join(c for c in unicodedata.normalize("NFKD",s.lower()) if not unicodedata.combining(c))
def names(s):
    out=[]
    for m in re.finditer(r"(?<!\w)[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:[-'][A-ZÀ-ÖØ-Þ]?[a-zà-öø-ÿ]+)?\s+[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:[-'][A-ZÀ-ÖØ-Þ]?[a-zà-öø-ÿ]+)?(?!\w)",s):
        n=m.group(); words=norm(n).split()
        if any(w in {"transfer","news","report","latest","exclusive","united","city","football","club","premier","league","serie","real","madrid","milan","sport","summer","january","according","former","coach","manager","deal","star","target","update","manchester","arsenal","chelsea","liverpool"} for w in words): continue
        if any(norm(n) in norm(c) or norm(c) in norm(n) for c in CLUBS): continue
        out.append(n)
    return list(dict.fromkeys(out))[:5]
def main():
    p=Path("data.json"); d=json.loads(p.read_text()); groups=defaultdict(list)
    state=Path("discovery-state.json")
    discovery=json.loads(state.read_text()) if state.exists() else {}
    for s in d["sources"]:
        h=(urlsplit(s["url"]).hostname or "").removeprefix("www.")
        s["country"]=COUNTRIES.get(h.split(".")[-1],"Unknown")
        if discovery.get(h,{}).get("feed"): s["validated_at"]=discovery[h].get("checked")
    for x in d["items"]:
        h=x.get("publisher_domain") or (urlsplit(x["url"]).hostname or "")
        x["country"]=COUNTRIES.get(h.split(".")[-1],"Unknown")
        x["league"]=LEAGUE.get(x["club"],"Other / unclassified")
        if x["kind"]!="transfer": continue
        x["possible_players"]=names(x.get("title_en") or x["title"])
        if x["club"]!="Other clubs" and len(x["possible_players"])==1:
            groups[(x["club"],norm(x["possible_players"][0]))].append(x)
    for (club,player),rows in groups.items():
        urls={x["url"] for x in rows}; pubs={x.get("publisher_domain") or x["source"] for x in rows}
        earliest=min(rows,key=lambda x:x["date"])
        for x in rows:
            x.update(related_reports=len(urls),related_publishers=len(pubs),earliest_detected_source=earliest["source"],english_match_detected=any(y["language"]=="English" for y in rows),story_key=club+"|"+player)
    d["discovery_summary"]={"tested":len(discovery),"validated":sum(bool(v.get("feed")) for v in discovery.values())}
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
