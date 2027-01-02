"""Publish bounded, attributed club feeds from enriched data.json."""
import html, json, re, unicodedata
from pathlib import Path
from functools import lru_cache
from datetime import datetime, timezone, timedelta
from article_extract import family_reference
from history import read_archive, article_key, parse_date
from enrich import norm
from collect import CLUBS, is_transfer, WINDOW_INTEREST, off_topic_transfer
from urllib.parse import urlsplit, unquote

def verified_portrait(card,entry,now):
    claim=entry.get('portrait_claim') or {}
    observed=parse_date(claim.get('date'))
    if not observed or not timedelta(0)<=now-observed<=timedelta(days=7):return
    if entry.get('identity_status')!='verified' or card.get('player_metadata_source')!='official_fpl':return
    if list(entry.get('authoritative_identities',{}))!=[card.get('player_id')]:return
    if norm(card['player_current_club']) in club_headline_aliases(claim['club']):return claim['id']

def clean_club_name(name):
    if not isinstance(name,str): return name
    return re.sub(r'\s*\((?:football(?: club)?|soccer)\)\s*$','',name).strip()

@lru_cache(maxsize=4096)
def slug(name):
    s=re.sub(r'[^a-z0-9]+','-',unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower()).strip('-')
    return {'tottenham':'tottenham-hotspur','west-ham':'west-ham-united','brighton-and-hove-albion':'brighton','wolverhampton-wanderers':'wolves','newcastle':'newcastle-united','paris-saint-germain':'psg','republic-of-ireland':'ireland','category-premier-league-crystal-palace':'crystal-palace'}.get(s,s)


PUBLISHER_NAMES = {
    'talksport.com':'talkSPORT','theguardian.com':'The Guardian','skysports.com':'Sky Sports',
    'football365.com':'Football365','caughtoffside.com':'CaughtOffside','teamtalk.com':'TEAMtalk',
    'football-espana.net':'Football España','football-italia.net':'Football Italia',
    'manchestereveningnews.co.uk':'Manchester Evening News','liverpoolecho.co.uk':'Liverpool Echo',
    'sportwitness.co.uk':'Sport Witness','eyefootball.com':'Eyefootball','goal.com':'GOAL',
    'marca.com':'Marca','espn.com':'ESPN','espn.in':'ESPN','mirror.co.uk':'The Mirror',
    'thesun.co.uk':'The Sun','thisisanfield.com':'This Is Anfield','justarsenal.com':'Just Arsenal',
    'oldtraffordfaithful.com':'Old Trafford Faithful','90min.com':'90min','tribalfootball.com':'Tribal Football',
    'utdreport.co.uk':'utdreport','utddistrict.co.uk':'UtdDistrict','manutd.one':'ManUtd.One',
    'manutdnews.com':'Man Utd News','thepeoplesperson.com':'The Peoples Person',
    'football.london':'football.london','chroniclelive.co.uk':'Chronicle Live',
    'birminghammail.co.uk':'Birmingham Live','thehardtackle.com':'The Hard Tackle',
    'leedsallover.com':'LeedsAllOver','arsenalnews.co.uk':'Arsenal News',
    'sportbible.com':'SPORTbible','centredevils.co.uk':'CentreDevils',
    'bbc.co.uk':'BBC Sport','bbc.com':'BBC Sport',
    'unitedinfocus.com':'United in Focus','footballtransfers.com':'FootballTransfers',
}

def normalize_publisher(row):
    row=dict(row)
    host=(urlsplit(row.get('url','')).hostname or '').lower().removeprefix('www.')
    row['source']=PUBLISHER_NAMES.get(host,row.get('source',''))
    # Previously collected rows can still carry the old language tag.
    if host=='manutd.one' and re.search(r'[А-Яа-яЁё]',row.get('title','')):
        row['language']='Russian'
    return row

# Explicit aliases only: preserve existing public feed slugs.
CLUB_ALIASES = (
    ('manchester united','man utd','man united','manchester utd','man. utd','man. united','mufc','manutd'),
    ('wolverhampton wanderers','wolves'), ('coventry city','coventry'), ('hull city','hull'),
    ('liverpool','lfc'), ('aston villa','avfc'), ('brighton','brighton & hove albion','bhafc'),
    ('crystal palace','cpfc'), ('ipswich town','ipswich','itfc'), ('leeds united','leeds utd','leeds','lufc'),
    ('bournemouth','afc bournemouth'),
    ('manchester city','man city','man. city','mcfc'),
    ('tottenham hotspur','tottenham','spurs','thfc'),
    ('newcastle united','newcastle','newcastle utd','nufc'),
    ('west ham united','west ham','west ham utd','whufc'),
    ('nottingham forest',"nott'm forest",'nottm forest','notts forest','nffc'),
    ('paris saint-germain','paris saint germain','paris sg','psg','paris st-germain'),
    ('inter milan','inter','internazionale','fc internazionale','inter milano'),
    ('atletico madrid','atletico de madrid','atletico'),
    ('bayern munich','bayern munchen','fc bayern munchen','bayern'),
    ('borussia dortmund','dortmund','bvb'),
    ('barcelona','fc barcelona','barca'),
    ('juventus','juve','juventus fc'),
    ('sporting cp','sporting lisbon','sporting clube de portugal'),
    ('marseille','olympique marseille','olympique de marseille'),
    ('lyon','olympique lyonnais'),
    ('benfica','sl benfica'), ('porto','fc porto'),
    ('ajax','afc ajax'), ('psv','psv eindhoven'),
)
@lru_cache(maxsize=4096)
def club_headline_aliases(name):
    key=norm(clean_club_name(name))
    return next((group for group in CLUB_ALIASES if key in group), (key,))

def classify(row):
    """Classify explicit headline relationships relative to the associated club."""
    title=norm(html.unescape(row.get('title','')))
    club=norm(row.get('club',''))
    return classify_title(title,club)

@lru_cache(maxsize=65536)
def classify_title(title,club):
    names=club_headline_aliases(club)
    if not club: return 'unclassified','unclassified'
    if club in ('inter','inter milan','internazionale'):
        title=re.sub(r'\binter miami\b','',title)
    if club in ('newcastle','newcastle united'):
        title=re.sub(r'\bnewcastle (?:united )?jets\b','',title)
    c=r'\b(?:'+ '|'.join(re.escape(x) for x in sorted(names,key=len,reverse=True))+r')\b'
    if headline_search(r'\b(?:pundit|gary neville teases|urges|should sign|calls for|told to sign|tipped to sign|recommended to sign)\b',title):
        return 'unclassified','pundit_suggestion'
    if headline_search(r'\b(?:new contract|contract extension|contract renewal|renew his contract)\b',title):
        return 'unclassified','contract'
    arrival=bool(headline_search(c+r'\s+(?:(?:are|is|reportedly|now|also)\s+){0,3}(?:interested in(?: signing)?|keen to sign|want(?:s)? to sign|ready to sign|line\s*up(?:\s+\w+){0,3}\s+move|weighing up a move for|monitoring|tracking|targeting|eye(?:ing)?(?:\s+(?:a\s+)?move\s+(?:to sign|for))?|considering a move for|revive pursuit of|revives pursuit of|renew pursuit of|renewed interest in|rekindle interest in|set to sign|close to signing|in talks to sign|make a move for|made(?:\s+\w+){0,2}\s+(?:move|bid|offer)\s+for|plotting a move for|pursuing|chasing|linked with|among(?:\s+\w+){0,2}\s+suitors\s+for)\b',title))
    arrival = arrival or bool(headline_search(c+r"(?:['’]s)?\s+(?:(?:potential|proposed|january|summer|transfer)\s+){0,3}(?:move|bid|offer|deal|interest)\s+(?:to sign|for|in)\b",title))
    arrival = arrival or bool(headline_search(c+r'\s+wants?\s+(?:[\w-]+\s+){0,3}(?:star|striker|winger|defender|midfielder|goalkeeper|forward|player|ace)\b',title))
    arrival = arrival or bool(headline_search(r'\b(?:wants?|pushing)\s+'+c+r'\s+to\s+sign\b',title))
    arrival = arrival or bool(headline_search(r'\b(?:selling|offer(?:ed|ing)?|join(?:ing)?)\b.{0,40}\bto\s+'+c,title))
    arrival = arrival or bool(headline_search(r'\b(?:joining|to join)\s+'+c,title))
    arrival = arrival or bool(headline_search(r'\bto\s+'+c+r'\s+(?:transfer|move|loan|switch)\b',title))
    arrival = arrival or bool(headline_search(c+r'\s+(?:(?:have|has|now|reportedly)\s+){0,2}(?:open(?:s|ed)? talks to sign|submit(?:s|ted)? (?:a |an )?(?:bid|offer) for|make(?:s)? (?:an )?approach to sign|agree(?:s|d)? (?:a )?deal to sign)\b',title))
    arrival |= bool(headline_search(c + r"\s+(?:(?:have|has|are|is|reportedly|now)\s+){0,3}(?:explor(?:e|es|ing) (?:a )?(?:deal|move) for|closing in on (?:a )?(?:deal to sign|move for|signing)|table(?:s|d)? (?:an? )?(?:bid|offer) for|agree(?:s|d)? personal terms with|complete(?:s|d)? the signing of|announce(?:s|d)? the signing of)\b", title))
    arrival |= bool(headline_search(r"\b(?:signs for|signed for|agrees? personal terms with|joins|completes (?:a )?move to)\s+" + c, title))
    # A rival mentioned in a race does not establish an arrival direction.
    departure=bool(headline_search(r'\b(?:leave|leaving|depart|departing|away from)\s+'+c,title))
    departure = departure or bool(headline_search(r'\b(?:enquire|enquiry|inquire|bid|offer)\s+(?:about|for)\s+'+c+r'\b',title))
    departure = departure or bool(headline_search(r'\bwant(?:s)?\s+to\s+sign\s+wantaway\s+'+c+r'\b',title))
    departure = departure or bool(headline_search(c+r'\s+put\b.{0,45}\bup\s+for\s+sale\b',title))
    departure = departure or bool(headline_search(c+r'\s+(?:(?:are|is|now|reportedly)\s+){0,2}(?:ready to sell|agree(?:s|d)? to sell|willing to sell|open to selling|looking to sell|set to sell)\b',title))
    departure = departure or bool(headline_search(r'\b(?:considering|eyes|weighs up|wants|seeks) '+c+r' (?:exit|departure)\b',title))
    arrival = arrival or bool(headline_search(c+r' (?:opens? talks for|establish(?:es)? contact for|close in on)\b',title))
    if headline_search(r"\b(?:not interested|no interest|rules? out|not joining|denies|won't sign|will not sign)\b",title):
        return 'unclassified','unclassified'
    departure |= bool(headline_search(c + r"\s+(?:(?:have|has|are|is|reportedly)\s+){0,2}(?:agree(?:s|d)? (?:a )?deal to sell|list(?:s|ed)? .{1,40} for sale|accept(?:s|ed)? (?:an? )?(?:bid|offer) for|ready to loan out|prepared to sell)\b", title))
    departure |= bool(headline_search(r"\b(?:leaves|has left|exits|on loan from|signed from|set to quit)\s+" + c, title))
    if headline_search(r"\b(?:no plans to|not for sale|not leaving|won.t leave|will not leave|denied|dismisses|never signed|has not|have not|rejects? chance to)\b",title):
        return 'unclassified','unclassified'
    # Treat explicit transfer language as reported interest only. A price,
    # an unspecified target, a pundit's suggestion or a rejected move is insufficient.
    if headline_search(r"\b(?:no longer|ruled out|not keen|won't join|will not join|not willing|not prepared|not ready|den(?:y|ied)|snub(?:s|bed)?|turns? down|decide[sd]? against)\b",title):
        return 'unclassified','unclassified'
    arrival |= bool(headline_search(c+r"\s+(?:(?:are|is|now|reportedly|have|has)\s+){0,3}(?:ready to buy|keen on signing|in pole position to sign|hold(?:s|ing)? talks (?:over|about) signing|make(?:s)? (?:formal )?enquir(?:y|ies) (?:over|about) (?:a )?deal to sign|rival(?:s)? [\w -]{2,30} for (?:the )?transfer of)\b",title))
    arrival |= bool(headline_search(r"\b(?:linked with (?:a )?move to|set for (?:a )?move to|on loan to)\s+"+c,title))
    departure |= bool(headline_search(c+r"\s+(?:(?:are|is|now|reportedly)\s+){0,3}(?:ready to offload|willing to offload|looking to offload|prepared to offload|agree(?:s|d)? to loan out)\b",title))
    departure |= bool(headline_search(r"\b(?:set for|pushing for|closing in on) (?:a |an )?"+c+r" exit\b",title))
    departure |= bool(headline_search(r"\b(?:want(?:s)? to sign|make(?:s)? contact to sign|bid for) (?:[£€$][\d.]+m(?:illion)? |versatile )?"+c+r" (?:star|striker|player|winger|defender|midfielder|goalkeeper|forward|ace)\b(?! (?:target|replacement))",title))
    if not ROUTE_NEGATIVE.search(title) and not ROUTE_OPINION.search(title) and '?' not in title:
        arrival |= bool(headline_search(c+r"\s+(?:(?:are|is|reportedly|now)\s+){0,3}"+WINDOW_INTEREST+r"\b",title))
        if club=='aston villa' and headline_search(r"\bwants? to leave villa in (?:january|the summer)\b",title):
            departure=True
        departure |= bool(headline_search(r"\bwants? "+c+r" exit in (?:january|the summer)\b",title))
        arrival |= bool(headline_search(c+r"\s+(?:(?:have|has|are|is|now|reportedly)\s+){0,3}(?:weigh(?:s|ing)? up (?:a )?(?:january |summer )?move for|make(?:s)? (?:an )?approach for|make(?:s)? contact to sign|enquiry for|held talks with .{1,55} agent)\b",title))
        arrival |= bool(headline_search(r"\b(?:targeted by|linked with (?:a )?(?:january |summer )?switch to)\s+"+c,title))
        departure |= bool(headline_search(r"\b(?:transfer from|move from)\s+"+c+r"\s+to\b",title))
        departure |= bool(headline_search(c+r"\s+(?:exit talks|reach(?:es|ed)? (?:a )?decision on selling|(?:first-team )?(?:stars?|players?) to leave in (?:january|the summer))\b",title))
    if arrival and not departure: return 'arrival','reported_interest'
    if departure and not arrival: return 'departure','reported_exit'
    return 'unclassified','unclassified'

# The classifier has dozens of patterns per club, exceeding the shared
# regex cache. Keep compiled expressions across unrelated publishers.
headline_pattern=lru_cache(maxsize=8192)(re.compile)

def headline_search(pattern,text,flags=0):
    return headline_pattern(pattern,flags).search(text)

def incidental_club(row):
    """Exclude explicit historical comparisons, not ambiguous active links."""
    title=norm(row.get('title',''))
    club=row.get('club','')
    pattern=CLUBS.get(club)
    # Do not let a specialist feed alone turn a different club's explicit exit
    # story into a new transfer link for the page's club.
    if pattern and not re.search(pattern,title,re.I) and re.search(r"\b(?:wants? to leave|asks? to leave|set to leave)\b",title):
        if any(re.search(r"\b(?:wants? to leave|asks? to leave|set to leave)\s+(?:"+p+r")\b",title,re.I)
               for team,p in CLUBS.items() if team!=club and team!='Other clubs'):
            if not re.search(pattern,row.get('snippet') or '',re.I):return True
    if off_topic_transfer(row):return True
    if '/reactions/' in urlsplit(row.get('url','')).path and not is_transfer(title,row['url']):
        return True
    if re.search(r"\b(?:ignore (?:the )?transfer rumou?rs?|ignore (?:the )?transfer speculation|year in review|20\d\d review|season in review|transfer flop who signed|on this day|where are they now|ranking .*transfer deals|best (?:ever |january |summer )?transfer deals|under his .*christmas tree|will want for christmas|refusal to sign .* sparked .*feud)\b",title):
        return True
    if not pattern or classify(row)!=('unclassified','unclassified'):
        return False
    if row.get('article_direction') in ('arrival','departure'):
        return False
    # A club appearing only in a failed historical move is not a current suitor.
    incidental=r'\b(?:after|following)\s+(?:(?:a|his|her|their|the|failed)\s+){0,4}(?:'+pattern+r')(?:[\'’]s)?\s+(?:medical failure|failed medical|failed move|collapsed move|collapsed deal|rejection)\b'
    cleaned=re.sub(incidental,'',title,flags=re.I)
    return cleaned!=title and not re.search(pattern,cleaned,re.I)

# These patterns are constant for an edition. Avoid compiling hundreds of
# player x club combinations per report, especially during archive rebuilds.
CLUB_MATCHERS={club:re.compile(pattern,re.I) for club,pattern in CLUBS.items() if club!='Other clubs'}


@lru_cache(maxsize=8192)
def invalid_identity(name):
    key=norm(name)
    if re.search(r'\b(?:rated|alternative|replacement|wonderkid|target)\b',key):
        return 'headline_fragment'
    if key in {'frank lampard','andoni iraola','david moyes','pep guardiola','he already','michael owen','paul merson','teddy sheringham','roberto de zerbi','xabi alonso','bryan king','david ornstein','fabrizio romano','most likely','la masia','kano pillars'}:
        return 'non_player'
    if re.search(r"^(?:ex[- ]|former |under |from |with |after |the |before |as |over |on |in |to |things )|\b(?:his|their|signature|striker|manager|coach|defender|midfielder|winger|already|considering|exit|christmas|verdict|close|move|review)\b",key):
        return 'headline_fragment'
    if re.search(r'\b(?:talks|negotiations|approach|agreement|rumours?|gossip|signing|bid|breaking)\b',key):
        return 'headline_fragment'
    if any(pattern.fullmatch(key) for pattern in CLUB_MATCHERS.values()):
        return 'club_name'
    if key in {'stade rennais','red devils','old trafford','gary neville','paul scholes','mauricio pochettino','sir jim ratcliffe','jim ratcliffe','ian wright','david beckham','sir alex ferguson','alex ferguson','roy keane','rio ferdinand','alan shearer','micah richards','mark goldbridge','jorge mendes','mikel arteta','ruben amorim','erik ten hag','luis enrique','jose mourinho','potential starting','starting xi','starting eleven','january transfers','transfer news','breaking news','glazer family','joel glazer','avram glazer'}:
        return 'non_player'
    if re.search(r'^(?:perfect |addio|mercato|calciomercato|ultime|whispers|make contact|sir|potential)\b|\b(?:starting|ratcliffe|glazers?)\b',key):
        return 'headline_fragment'
    return None

# Curated identity seeds; membership is not assumed from a name.
SEED_PLAYERS = [
    ['Vinícius Júnior', 'Vinicius Jr', 'Vini Jr'], ['Ethan Nwaneri'],
    ['Marcus Rashford'], ['Alejandro Garnacho'],
    ['Morgan Gibbs-White', 'Gibbs-White'], ['Nico Schlotterbeck'],
    ['Sven Botman'], ['Manuel Neuer'], ['Luis Díaz'], ['Hamza Abdelkarim'],
    ['Anis Hadj Moussa'], ['Ilyes Hamache'], ['Akor Adams'], ['Martin Baturina'],
  [
    "Robert Lewandowski",
    "Lewandowski"
  ],
  [
    "Bruno Fernandes"
  ],
  [
    "Éder Militão",
    "Militao"
  ],
  [
    "Thom van Bergen",
    "Van Bergen"
  ],
  [
    "Darwin Núñez",
    "Darwin Nunez",
    "Nunez"
  ],
  [
    "Jarrad Branthwaite",
    "Branthwaite"
  ],
  [
    "Roberto Fernandez",
    "Roberto Fernández"
  ],
  [
    "Ivan Toney",
    "Toney"
  ],
  [
    "Folarin Balogun",
    "Balogun"
  ],
  [
    "Alejandro Balde",
    "Balde"
  ],
  [
    "Amad Diallo",
    "Amad"
  ],
  [
    "Harry Kane",
    "Kane"
  ],
  [
    "Igor Thiago"
  ],
  [
    "Ollie Watkins",
    "Watkins"
  ],
  [
    "Nathan Ngoy",
    "Ngoy"
  ],
  [
    "Joshua Zirkzee",
    "Zirkzee"
  ],
  [
    "Antonee Robinson"
  ],
  [
    "Patrick Dorgu",
    "Dorgu"
  ],
  [
    "Lisandro Martínez"
  ],
  [
    "Harry Amass",
    "Amass"
  ],
  [
    "Lassine Sinayoko",
    "Sinayoko"
  ],
  [
    "Alex Freeman",
    "Freeman"
  ],
  [
    "Facundo Herrera"
  ],
  [
    "Chido Obi",
    "Chido Obi-Martin"
  ],
  [
    "Jean-Philippe Mateta",
    "Mateta"
  ],
  [
    "Victor Osimhen",
    "Osimhen"
  ],
  [
    "Mohamed Simakan",
    "Simakan"
  ],
  [
    "David Raum"
  ],
  [
    "Malik Tillman"
  ],
  [
    "Jarell Quansah"
  ],
  [
    "Kobbie Mainoo",
    "Mainoo"
  ],
  [
    "Matheus Cunha"
  ],
  [
    "Lewis Hall"
  ],
  [
    "Destiny Udogie"
  ],
  [
    "Vangelis Pavlidis"
  ],
  [
    "Danny Welbeck"
  ],
  [
    "Michael Olise"
  ],
  [
    "Evanilson"
  ],
  [
    "Lamine Camara"
  ],
  [
    "Alex Scott"
  ],
  [
    "Cristhian Mosquera"
  ],
  [
    "Donyell Malen"
  ],
  [
    "Dominic Solanke"
  ],
  [
    "Harry Maguire"
  ],
  [
    "André Onana"
  ],
  [
    "Romelu Lukaku"
  ],
  [
    "Cristiano Ronaldo"
  ],
  [
    "John Stones"
  ],
  [
    "Kevin De Bruyne"
  ],
  [
    "Jacob Devaney"
  ],
  [
    "Miguel Marulanda"
  ],
  [
    "Richarlison"
  ],
  [
    "Jacobo Ramón"
  ],
  [
    "Diogo Dalot"
  ],
  [
    "Victor Froholdt"
  ],
  [
    "Fikayo Tomori"
  ],
  [
    "Calvin Bassey"
  ],
  [
    "JJ Gabriel"
  ],
  [
    "Bruno Guimarães"
  ]
]

SEED_MATCHERS=[(names[0],len(key.split())>=2,re.compile(r'(?<!\w)'+re.escape(key)+r'(?!\w)'))
               for names in SEED_PLAYERS for key in map(norm,names)]


def seed_player(row):
    """Prefer unique full names; URL and short aliases are supporting evidence."""
    title=norm(row.get('title',''))
    snippet=norm(row.get('snippet',''))
    path=norm(urlsplit(row.get('url','')).path.replace('-', ' '))
    if re.search(r'\b(?:sporting director|transfer guru|transfer round.up|latest transfer news today)\b',title+' '+snippet):
        return ''
    # An alternative after "instead of" is not the primary target.
    primary=re.split(r'\binstead of\b',title,maxsplit=1)[0]
    def hits(text, short=False):
        return {name for name,full,pattern in SEED_MATCHERS if (short or full) and pattern.search(text)}
    # In a replacement headline, the player being replaced is not the target.
    # Require an explicit buying verb and a single known name immediately after it.
    target=re.search(r"\b(?:sign|buy|signing) ([\w’'.-]+(?: [\w’'.-]+){0,3}?) (?:as (?:a |an )?(?:perfect )?.{1,40} replacement|to replace )",primary)
    if target:
        targets=hits(target.group(1),True)
        if len(targets)==1:return next(iter(targets))
        return ''
    matches=hits(primary)
    if matches: return next(iter(matches)) if len(matches)==1 else ''
    # Keep short names opt-in and require a transfer verb next to the name.
    # A comparison, coach quote or byline alone cannot supply an identity.
    direct=set()
    for surname,name in [('rashford','Marcus Rashford'),('garnacho','Alejandro Garnacho'),
                         ('bassey','Calvin Bassey')]:
        if (re.search(r'\b(?:selling|bid for|move for|talks over|interest in) '+surname+r'\b',primary)
                or re.search(r'\b'+surname+r' (?:wants to leave|agrees personal terms|targeted by)\b',primary)):
            direct.add(name)
    if direct:return next(iter(direct)) if len(direct)==1 else ''
    matches=hits(snippet)
    if matches:return next(iter(matches)) if len(matches)==1 else ''
    matches=hits(primary,True)
    if len(matches)==1: return next(iter(matches))
    if matches: return ''
    matches=hits(path)
    return next(iter(matches)) if len(matches)==1 else ''

def player_name(row):
    if row.get('player_evidence')==['squad_description'] and len(row.get('possible_players') or [])==1:
        candidate=row['possible_players'][0]
    else:
        candidate=primary_name(row)
    if candidate and invalid_identity(candidate)=='non_player':return ''
    if candidate and family_reference(candidate, (row.get("title") or "")+" "+(row.get("snippet") or "")):
        return ""
    return candidate

def primary_name(row):
    author_key=norm(row.get('author') or '')
    # A full verified name in the headline outranks a secondary player in the
    # publisher summary (for example an injured teammate or a comparison).
    identity=row.get('player_identity') or {}
    title=norm(row.get('title','')).split(' instead of ',1)[0]
    if identity.get('source') in ('official_fpl','wikipedia_squad') and identity.get('name'):
        for alias in [identity['name']]+(identity.get('aliases') or []):
            if (isinstance(alias,str) and len(alias.split())>=2 and norm(alias)!=author_key
                    and norm(identity['name'])!=author_key and not invalid_identity(identity['name'])
                    and re.search(r'(?<!\w)'+re.escape(norm(alias))+r'(?!\w)',title)):
                return identity['name']
    seeded=seed_player(row)
    # An article sidebar can supply the wrong player. Require a second
    # independent field before overriding an article-only identification.
    if seeded and row.get('player_evidence') and norm(seeded)!=author_key:
        path=roster_key(unquote(urlsplit(row.get('url','')).path))
        summary=roster_key(row.get('snippet') or '')
        if all(' '+roster_key(seeded)+' ' in ' '+text+' ' for text in (path,summary)):
            return seeded
    if seeded and not row.get('player_evidence') and (not author_key or norm(seeded)!=author_key): return seeded
    # Reject verbs, clubs and commentators before forming a story key.
    candidates={}
    for raw in row.get('possible_players') or []:
        if not isinstance(raw,str): continue
        name=re.sub(r"^(?:USMNT|United|City|Chelsea|Arsenal|Liverpool)['’]s\s+",'',raw.strip(),flags=re.I)
        name=re.sub(r"['’]s$",'',name)
        key=norm(' '.join(name.split()))
        if author_key and key==author_key: continue
        if not (2<=len(key.split())<=5 or (key in {'ederson','antony','rayan','endrick','rodrygo','savinho','alisson','raphinha','casemiro','estevao','evanilson'} and row.get('player_evidence')==['structured_article'])) or key==norm(row.get('club','')): continue
        if re.search(r'\b(?:urges?|says?|wants?|backs?|claims?|tells?|calls?|signs?|reveals?|targets?|transfers?|news|exclusive|united|manchester|arsenal|chelsea|liverpool|spurs|city|premier|league|legend|pundit|reports?|offers?|joins?|eyes?|latest|deal|old trafford|make|contact|must|seal|swap|whispers|index|red devils|la liga|instead|teammate|paul scholes|gary neville|mauricio pochettino|potential|starting|ratcliffe|glazers?)\b',key): continue
        if invalid_identity(name): continue
        candidates[key]=name
    if len(candidates)==1: return next(iter(candidates.values()))
    title=norm(row.get('title',''))
    hits=[name for k,name in candidates.items() if re.search(r'\b'+re.escape(k)+r'\b',title)]
    return hits[0] if len(hits)==1 else ''

# Names and club variants here identify a reported destination, not a confirmed move.
# Keep the matcher anchored to the named player and explicit transfer wording;
# a feed tag, a rival mention, or a historical club alone is not evidence.
ROUTE_CLUB_ALIASES = {
    'Espanyol': ('espanyol','rcd espanyol'),
    'AC Milan': ('ac milan','milan'),
    'Torino': ('torino','torino fc'),
    'Trabzonspor': ('trabzonspor','trabzonspor sk','trabzonspor s.k.'),
    'Como': ('como','como 1907'),
    'Rosenborg': ('rosenborg','rosenborg bk'),
    'Bournemouth': ('bournemouth','afc bournemouth'),
    'Sunderland': ('sunderland','sunderland afc'),
    'Leicester City': ('leicester city','leicester'),
    'Southampton': ('southampton',),
    'Wrexham': ('wrexham',),
    'Birmingham City': ('birmingham city',),
    'Hull City': ('hull city',),
    'Galatasaray': ('galatasaray',),
    'Blackburn Rovers': ('blackburn rovers','blackburn'),
    'Paris FC': ('paris fc',),
    'Cardiff City': ('cardiff city',),
    'Al-Hilal': ('al-hilal','al hilal','al hilal sfc'),
    'Coventry City': ('coventry city',),
    'Ipswich Town': ('ipswich town',),
    'Burnley': ('burnley',),
    'Rennes': ('rennes','stade rennais'),
    'Lens': ('lens','rc lens'),
    'Al-Ittihad': ('al ittihad','al-ittihad','al-ittihad club (jeddah)'),
    'RB Leipzig': ('rb leipzig','rasenballsport leipzig'),
    'Bayer Leverkusen': ('bayer leverkusen','bayer 04 leverkusen','leverkusen'),
    'Real Madrid': ('real madrid','real madrid cf'),
    'Monaco': ('monaco','as monaco','as monaco fc'),
    'River Plate': ('river plate','club atletico river plate'),
    'Brighton': ('brighton','brighton and hove albion','brighton & hove albion'),
    'Leeds United': ('leeds united','leeds'),
    'Bayern Munich': ('bayern munich','fc bayern munich','bayern munchen','fc bayern munchen'),
}
@lru_cache(maxsize=2048)
def route_club_key(value):
    key=norm(clean_club_name(value) or '')
    key=re.sub(r'\b(?:f\.?c\.?|a\.?f\.?c\.?)$', '', key).strip(' .')
    for canonical,aliases in ROUTE_CLUB_ALIASES.items():
        if key in aliases or key==norm(canonical):return norm(canonical)
    return club_headline_aliases(key)[0]

def route_player_aliases(row, name):
    """Only reuse aliases of the same upstream identity, not other named players."""
    aliases={norm(name)}
    identity=row.get('player_identity') or {}
    identity_names={norm(v) for v in [identity.get('name','')]+(identity.get('aliases') or []) if isinstance(v,str) and v}
    if aliases & identity_names:
        aliases |= {v for v in identity_names if len(v.split())>=2}
    for group in SEED_PLAYERS:
        values={norm(x) for x in group}
        if aliases & values:
            aliases |= {v for v in values if len(v.split())>=2}
    return sorted(aliases,key=lambda x:(-len(x),x))

def route_club_patterns():
    # Boundaries avoid recognising "Inter" inside an unrelated word. Keep the
    # longest named club first so Inter Milan is never also treated as AC Milan.
    patterns={}
    for club,pattern in CLUBS.items():
        if club=='Other clubs':continue
        patterns[club]=[pattern]
    for group in CLUB_ALIASES:
        canonical=next((c for c in patterns if norm(c) in group),None)
        if canonical:patterns[canonical].extend(re.escape(x) for x in group if x!='inter')
    for club,aliases in ROUTE_CLUB_ALIASES.items():
        patterns.setdefault(club,[]).extend(re.escape(x) for x in aliases)
    return [(club,r'(?<!\w)(?:'+'|'.join(sorted(set(parts[1:]),key=lambda x:-len(x))+parts[:1])+r')(?!\w)') for club,parts in sorted(patterns.items(),key=lambda x:-len(x[0]))]

# Build once; the matched text is mapped back to one canonical club, never every
# regex that happens to match a substring of it.
ROUTE_PATTERNS=route_club_patterns()
ROUTE_COMBINED='(?:'+'|'.join(pattern for _,pattern in ROUTE_PATTERNS)+')'
ROUTE_NEGATIVE=re.compile(r"\b(?:transfer (?:directly )?addressed|shut(?:s)? down|not (?:made|making|submitted|pursuing|planning|looking|going to|to sign|a target)|rebuffed|won't sell|will not sell|miss out on|dismiss(?:es|ed)? (?:speculation|reports|rumou?rs)|speculation dismissed|not interested|no interest|rules? out|not joining|deny|denies|denied|reject(?:s|ed)?|no offer|no bid|no agreement|no deal|failed medical|deal off|talks (?:collapse[ds]?|break down)|turned down|withdraw(?:n|s)?|pulled out|not leaving|won't join|will not join|not moving|ruled out|not targeted|not in talks|not for sale|no plans to|won't sign|will not sign|pulls? out of|no longer (?:interested|pursuing)|instead of|round[- ]?up|and more|previously linked|last summer|last year|former interest|had been linked|were strongly linked)\b",re.I)
ROUTE_OPINION=re.compile(r"\b(?:pundit|feels? .{1,80} could be good|should (?:sign|target|move)|must sign|would be perfect|tipped to sign|calls for|urges)\b",re.I)

ROUTE_MATCHER=re.compile(ROUTE_COMBINED,re.I)


@lru_cache(maxsize=1024)
def route_canonical(text):
    return next((club for club,pattern in ROUTE_PATTERNS if re.fullmatch(pattern,text,re.I)),None)

# Match only a verb attached to the subject. Club and player names have
# already been replaced with tokens, so a descriptor cannot absorb a rival.
def compile_interest_rules():
    club = r'__club\d+__'
    buyer = r'(?P<buyer>'+club+r'(?: (?:and |or )?'+club+r'){0,3})'
    modifiers = r' (?:(?:have|has|is|are|both|reportedly|allegedly|also|now|could|already) ){0,4}'
    money = r'\d+(?: \d+)?(?:m|million|k| million| billion)'
    role = (r'(?:(?:young|teenage|wonderkid|holding|attacking|defensive|international|'
            r'nigerian|spanish|super eagles|in demand|english|french|german|brazilian|portuguese) ){0,3}'
            r'(?:(?:striker|midfielder|defender|winger|goalkeeper|forward|attacker|star|'
            r'international|centre forward|(?:left|right|centre|full|wing) back) )?')
    obj = r'(?:'+club+r' (?:s )?)?'+role+'__player__'
    rules = [
        'BUYER (?:closing in on|keen to land|prepared to make a move to sign|keen on acquiring the services of|finalising (?:a )?deal for) OBJECT',
        'BUYER want(?:s)? PLAYER as (?:club|they|manager)',
        'BUYER win MONEY PLAYER transfer battle',
        'BUYER step(?:s|ped)? up PLAYER interest',
        r'BUYER (?:have )?opened \d{4} by asking about PLAYER',
        'BUYER (?:have )?identified OBJECT as (?:a )?(?:potential )?alternative to',
        'BUYER will need to pay at least MONEY to sign OBJECT',
        'PLAYER is reportedly being targeted in a loan to buy transfer deal by BUYER',
        'wants a reunion with PLAYER at BUYER',
        'BUYER (?:registered their interest in signing|set out to sign|poised to turn their attention to|could soon launch an onslaught for|discussing a move for|back in for the potential transfer of) OBJECT',
        'BUYER (?:eager to close the|concerned .{1,32} will hijack) PLAYER deal',
        'BUYER (?:interested in|tracking|monitoring|targeting) (?:strikers |defenders |midfielders |wingers )?PLAYER',
        'BUYER (?:transfer news )?PLAYER chase',
        'BUYER (?:looking to|planning to) (?:improve|strengthen) their (?:defence|attack|midfield) (?:this january |this summer )?and they have set out to sign OBJECT',
        'BUYER target PLAYER could be the key',
        'BUYER (?:are )?trying to get ahead of CLUB as they aim to reach an agreement with PLAYER to sign him from CLUB',
        'BUYER contacts PLAYER s (?:agents|representatives)',
        'BUYER eyeing PLAYER as',
        'PLAYER (?:is )?(?:now )?drawing (?:attention|interest) from (?:premier league strugglers )?BUYER',
        'PLAYER is on BUYER s radar',
        'PLAYER BUYER to offer MONEY',
        'BUYER (?:win|wins|won) PLAYER (?:transfer )?(?:battle|race)',
        'BUYER (?:make|making|made) (?:significant |good )?progress (?:in PLAYER talks|in talks with PLAYER|on a transfer deal for OBJECT)',
        'BUYER (?:open(?:s|ed)?|begun|begin|start(?:ed)?|hold|held)(?: initial| transfer)? talks (?:to (?:bring|sign|land)|with club to sign|with (?:the )?agent of|with CLUB (?:over|for)(?: a| an)?(?: loan| january| summer)?(?: move for| deal for| signing of)?) OBJECT',
        'BUYER (?:contact(?:s|ed)?|in contact with) CLUB (?:about signing|over|for) PLAYER',
        'BUYER (?:make|makes|made) PLAYER (?:transfer )?(?:enquiry|inquiry)',
        'BUYER (?:get|given|receive|received) (?:the )?green light to sign OBJECT',
        'BUYER (?:step(?:s|ped)? up|intensif(?:y|ies|ied)|revisit|rekindle) (?:their |its )?(?:pursuit of|interest in) OBJECT',
        'BUYER (?:reignite(?:s|d)? |renew(?:s|ed)? )?interest in OBJECT',
        'BUYER (?:working on (?:a )?(?:deal|move) to|(?:lead|leads|leading|enter|entered|join|joined) (?:the )?race to|(?:exploring|explore|eyeing) (?:a )?(?:january |summer |loan )?move to|in talks to|agree(?:s|d)? (?:a )?deal to|want to|pushing to|battling to|looking to|keen on|keen to) (?:re )?sign OBJECT',
        'BUYER (?:looking at|eyeing|keen on|tracking|monitoring|targeting|interested in (?:a potential (?:transfer )?move for|signing)|in the race for|in the chase for|vying for) OBJECT',
        'BUYER (?:eyeing|exploring|considering|weighing up|eye|consider|make|made|making) (?:a |an )?(?:january |summer |fresh )?(?:loan )?(?:move|approach|enquiry) for OBJECT',
        'BUYER (?:launch(?:es|ed)?|prepare|preparing|ready|table[ds]?|submit(?:s|ted)?|make|makes|made) (?:a |an )?(?:formal |new |record |second |opening |initial |transfer )?(?:MONEY )?(?:bid|offer) (?:to sign|for) OBJECT',
        'BUYER (?:bid|bids|bidding) MONEY for OBJECT',
        'BUYER told to pay MONEY to sign OBJECT',
        'BUYER (?:react after being offered|agree(?:s|d)? personal terms with) OBJECT',
        'BUYER (?:transfer )?enquiry for PLAYER',
        'BUYER (?:are |is )?battling with CLUB over a deal to sign OBJECT',
        'BUYER (?:transfer news )?(?:set to )?(?:open(?:s|ed)?|held) (?:transfer )?talks with CLUB over OBJECT',
        'BUYER (?:s )?(?:audacious |formal )?PLAYER (?:move|bid|approach|pursuit)',
        'PLAYER (?:favours|eyes|keen on|wants|to consider) (?:a )?BUYER (?:switch|transfer|move)',
        'PLAYER (?:is )?(?:a |the )?(?:top |priority |key |leading )?(?:transfer )?target for BUYER',
        'PLAYER (?:is |has been )?(?:linked with|keen on|eyes) (?:a )?(?:[a-z]+ )?reunion (?:at|with) BUYER',
        'PLAYER (?:is |has been )?(?:keen on joining|dreams of joining|favours a move to|in talks to join|in talks to sign for|reaches decision on joining|linked with a move to|agrees terms with|agrees a move to) BUYER',
        'PLAYER (?:is )?on BUYER s (?:four man |three man )?(?:january |summer |transfer )?shortlist',
        'PLAYER BUYER transfer rumour',
        'BUYER s (?:pursuit of|interest in) OBJECT',
        'BUYER (?:granted permission to speak to|set to hold talks with|made enquiries about signing|retain an interest in signing|prepared to accelerate their efforts to sign|among the front runners to snap up) OBJECT',
        'BUYER (?:view|see|identify) OBJECT as (?:a |an )?(?:ideal |top |key )?target',
        'BUYER (?:have |has )?an agreement in principle on personal terms in place with PLAYER',
        'BUYER (?:kicked off|started|begun) talks with CLUB to sign PLAYER',
        'BUYER willing to wait until the end of the season to sign OBJECT',
        'BUYER (?:agree|agreed|agreeing) (?:a )?deal to sign PLAYER',
        'BUYER (?:entered|join|joined) the race to sign OBJECT',
        'BUYER (?:transfer )?suitors for OBJECT',
        'BUYER (?:launch|submit|make) (?:a )?(?:fresh |formal )?(?:bid|offer) (?:to sign|for) OBJECT',
        'PLAYER s proposed move to BUYER',
        'PLAYER (?:agrees|has agreed) to join BUYER',
        'PLAYER (?:s )?(?:transfer |move )?from CLUB to BUYER',
    ]
    for rule in rules:
        if rule.startswith('BUYER '):
            rule=buyer+modifiers+rule[6:]
        yield re.compile(r'\b'+rule.replace('BUYER',buyer).replace('OBJECT',obj)
                         .replace('MONEY',money).replace('CLUB',club).replace('PLAYER','__player__')+r'\b')


INTEREST_RULES = tuple(compile_interest_rules())


def interest_clubs(line, mapping):
    # A collapsed rival deal can follow a positive clause. Never attach the
    # failed move or an unrelated player's bid to this subject.
    line = ' '.join(re.findall(r'\w+', line))
    for rule in INTEREST_RULES:
        match = rule.search(line)
        if match:
            for token in re.findall(r'__club\d+__', match['buyer']):
                if token in mapping:
                    yield mapping[token]


def negotiation_targets(row, name):
    """Match a named player in a direct publisher assertion against a known squad."""
    identity=row.get('player_identity') or {}
    if (identity.get('source') not in ('official_fpl','wikipedia_squad')
            or roster_key(identity.get('name') or '')!=roster_key(name)
            or not identity.get('current_club') or len(name.split())<2
            or row.get('snippet_type')!='publisher_description'):
        return {}
    title=norm(row.get('title',''))
    first=norm(html.unescape(re.split(r'(?<=[.!?])\s+',row.get('snippet') or '')[0]))
    text=title+' '+first
    if ('?' in text or ROUTE_NEGATIVE.search(text) or ROUTE_OPINION.search(text)
            or re.search(r"\b(?:if|would|might|should|could|previously|formerly|never|not|no|denial|denies|against|unlikely|instead|replacement|alternative|failed|withdrawn|last season|loan|return|contract|rejected|refused|dismissed|without)\b",text)):
        return {}
    seller=route_club_key(identity['current_club'])
    player=re.escape(roster_key(name))
    line=roster_key(first)
    # A byline may precede the buying club. Do not treat other prose as a byline.
    line=re.sub(r'^by [a-z]+ [a-z]+ ', '', line)
    buyer=r'(?P<buyer>[\w ]{2,36}?) '
    origin=r'(?P<origin>[\w ]{2,36}?) '
    # Require the player and current club in the same assertion.
    scouting=re.fullmatch(r'new targets are emerging all the time for ([\w ]{2,32}) and the latest is ([\w ]{2,32}) talent '+player,line)
    if scouting and route_club_key(scouting[2])==seller and ' scouting ' in title:
        target=route_canonical(scouting[1])
        if target and route_club_key(target)!=seller:return {target:'publisher_description'}
    interest=re.search(r" amid ([\w ]{2,32}) s rumoured interest in signing "+player+r" with a bid reportedly being made recently$",line)
    if interest and interest[1]+' plot '+roster_key(name)+' transfer' in roster_key(title):
        target=route_canonical(interest[1])
        if target and route_club_key(target)!=seller:return {target:'publisher_description'}
    patterns=[
        buyer+r'have made contact with '+origin+r'to discuss the feasibility of a deal for '+player,
        buyer+r'(?:allegedly |reportedly )?open discussions regarding a potential deal for '+origin+r'(?:defender|midfielder|winger|striker|forward) '+player,
        buyer+r'have reportedly reached a preliminary agreement with '+player+r' s representatives',
        buyer+r'are reportedly battling with (?P<second>[\w ]{2,30}) and (?P<third>[\w ]{2,30}) over a deal to sign '+origin+r'(?:defender|midfielder|winger|striker|forward) '+player,
    ]
    for pattern in patterns:
        match=re.fullmatch(pattern+r'(?: as per [\w ]+| fabrizio romano reports| reports [\w ]+)?',line)
        if not match:continue
        fields=match.groupdict()
        if 'origin' in fields and route_club_key(fields.pop('origin'))!=seller:continue
        clubs=[route_canonical(c) for c in fields.values()]
        if all(clubs) and all(route_club_key(c)!=seller for c in clubs):
            return dict.fromkeys(clubs,'publisher_description')
    return {}

def explicit_named_targets(row,name):
    """Recognise narrow subject/verb/player phrases in original English text."""
    title=norm(html.unescape(row.get('title','')))
    if ROUTE_NEGATIVE.search(title) or ROUTE_OPINION.search(title) or '?' in title:return {}
    aliases=route_player_aliases(row,name)
    identity=row.get('player_identity') or {}
    # Only use a short roster alias when this report independently names
    # the full player. Never resolve a bare surname across the league.
    if (identity.get('source') in ('official_fpl','wikipedia_squad')
            and norm(identity.get('name') or '')==norm(name)
            and row.get('snippet_type')=='publisher_description'
            and ' '+roster_key(name)+' ' in ' '+roster_key(row.get('snippet') or '')+' '):
        aliases += [norm(a) for a in identity.get('aliases') or []
                    if isinstance(a,str) and len(a)>=4 and len(a.split())==1]
    aliases=[fold_letters(a) for a in aliases]
    name_pattern=r'(?<!\w)(?:'+'|'.join(re.escape(a) for a in aliases if a)+r')(?!\w)'
    player=r'__player__'
    club=r'__club\d+__'
    group=club+r'(?:\s*(?:,|and|&|or|rivals?|competing with|battling with|battle with)\s*'+club+r'){0,5}'
    # Allow a short positional description immediately before the named player.
    role=r'(?:(?:[\w£€.-]+\s+){0,5}(?:striker|midfielder|defender|winger|goalkeeper|forward|centre-back|center-back|full-back|(?:right|left|wing)[- ]back|attacker|international)\s+)?'
    verbs=r'(?:join(?:s|ed)? (?:the )?race to sign|in pole position to sign|look(?:s)? to sign|eye(?:s)?|in the running to sign|in (?:a )?(?:transfer )?tussle to sign|keen (?:on signing|to sign|on)|interested in(?: signing)?|show(?:s|ing)? (?:a )?(?:genuine )?interest in signing|keeping tabs on|keep(?:s)? tabs on|ready to (?:sign|buy)|want(?:s)? to sign|in talks to sign|(?:open(?:s|ed)?|held|begin|began|start(?:s|ed)?) talks to sign|pushing to sign|set to sign|close in on|monitoring|tracking|targeting|eyeing|linked with|make(?:s)? (?:contact|an approach) to sign|made (?:contact|an approach) to sign|make(?:s)? (?:enquiries|inquiries) over (?:a )?(?:revival of )?|line(?:s)? up (?:a )?(?:january |summer )?(?:loan )?move for|weigh(?:s|ing)? up (?:a )?swoop for|initiate(?:s)? move to sign|making moves to sign|in (?:the )?pursuit of|pursuit of|battle for|battling for|compete for|race for|weighing up a move for|submit(?:s|ted)? (?:a )?bid for|enquire(?:s|d)? about|asked about|identified)'
    prefix=r'(?:(?:are|is|have|has|both|reportedly|now|also|could be|could|will)\s+){0,4}'
    patterns=[
        r'(?P<clubs>'+club+r')\s+'+prefix+r'(?:open(?:s|ed)?|hold|held|start(?:s|ed)?) talks with '+club+r' (?:over|about) (?:a |an )?(?:january |summer |loan )?(?:move|deal) for '+role+player,
        r'(?P<clubs>'+group+r')\s+'+prefix+r'shortlist(?:s|ed)?\s+'+role+player,
        r'(?P<clubs>'+group+r')\s+'+prefix+r'(?:place[d]?|put|add(?:s|ed)?)\s+'+role+player+r' (?:on|to) (?:their |the |its )?short ?list\b',
        player+r' (?:has been |is )?shortlisted by (?P<clubs>'+group+r')',
        r'(?P<clubs>'+club+r') (?:have |has )?been approached (?:by intermediaries )?to explore the possibility of signing '+player,
        r'(?P<clubs>'+club+r') (?:have |has )?enquired about '+club+r"(?:'s)? youngster "+player,
        r'(?P<clubs>'+group+r')\s+(?:optimistic of beating|confident of beating)\s+'+club+r'\s+in\s+'+player+r'\s+(?:transfer )?race\b',
        r'(?P<clubs>'+group+r')\s+join(?:s|ed)? (?:[\w-]+ ){1,4}clubs in '+player+r' (?:transfer )?race\b',
        player+r'\s+(?:(?:has been|is|was|reportedly)\s+){0,2}(?:offered to|prepared to join|closing in on a move to|agrees? (?:a )?move to|agrees? personal terms with|joins|signs for)\s+(?P<clubs>'+club+r')',
        r'(?P<clubs>'+group+r')\s+'+prefix+r'(?:hold talks with|in talks with|agree(?:s|d)? (?:a )?(?:fee|deal) with)\s+'+club+r'\s+(?:to sign|to loan|for)\s+'+player,
        r'(?P<clubs>'+group+r')\s+'+prefix+r'(?:eyeing (?:[£€$][\d.,]+m )?(?:january |summer )?(?:deal|move) for|(?:submit(?:s|ted)?|make|makes|made|table[ds]?) (?:an? )?(?:[£€$][\d.,]+m )?(?:offer|bid) for)\s+'+role+player,
        r'(?P<clubs>'+group+r')\s+'+prefix+WINDOW_INTEREST+r'\s+'+role+player,
        r'(?P<clubs>'+group+r')\s+'+prefix+r'(?:enquiry for|made an enquiry (?:about|into the signing of)|make(?:s)? (?:an )?approach for|weigh(?:s|ing)? up (?:a )?(?:january |summer )?move for|rekindle(?:s|d)? interest in|entered the race to sign)\s+'+player,
        r'(?P<clubs>'+group+r')\s+'+prefix+r'(?:make(?:s)? contact to sign|want(?:s)? to sign)\s+'+club+r"(?:'s)?\s+(?:star|ace|player)\s+"+player,
        player+r"\s+['\u2018]?(?:(?:is |being |is being |has been )?targeted by|linked with (?:a )?(?:january |summer )?switch to)\s+(?P<clubs>"+club+r")",
        player+r"\s+(?:is )?(?:a |an )?(?:shock |surprise |january )?(?P<clubs>"+club+r") transfer target\b",
        r'(?P<clubs>'+group+r')\s+'+prefix+verbs+r'\s+'+role+player,
        r'(?P<clubs>'+group+r')\s+(?:in|for)\s+'+player+r'\s+(?:race|transfer race|pursuit)\b',
        r'(?P<clubs>'+group+r')\s+(?:think they will beat|could beat)\s+'+club+r'\s+to\s+'+player+r'\s+signing\b',
        player+r'\s+(?:reportedly\s+)?(?:(?:is|has been|could|will|would|wants to|set to|is set to|suggested he would be open to|has suggested he would be open to)\s+){0,4}(?:join|joining|move to|sign for|linked (?:with|to)(?: a potential move to)?|heavily linked with a potential move to)\s+(?P<clubs>'+group+r')',
        r'(?P<clubs>'+group+r')\s+(?:transfer news\s*:\s*)?(?:have|has)\s+(?:been handed (?:fresh )?(?:encouragement|a boost)|received a boost)\s+in\s+(?:their|its)\s+pursuit of\s+'+player,
        r'(?P<clubs>'+group+r')\s+(?:reportedly\s+)?(?:look to have been handed (?:a )?(?:potentially significant )?boost|have been handed (?:a )?boost)\s+in\s+(?:their|its)\s+pursuit of\s+'+player,
        r'(?P<clubs>'+group+r')\s+(?:could have|have|has)\s+(?:an |a )?(?:january )?opportunity to sign\s+'+role+player,
        r'(?P<clubs>'+group+r')\s+(?:make|makes)\s+enquiries over (?:a )?(?:revival of )?'+player+r'\s+transfer\b',
        r'(?P<clubs>'+group+r')\s+(?:are |is )?(?:reportedly )?(?:keen on a reunion with|could reignite (?:their|its) pursuit of)\s+'+role+player,
        player+r'\s+(?:is\s+)?(?:reportedly\s+)?(?:emerging as\s+)?(?:a\s+)?(?:leading\s+)?transfer target for\s+(?P<clubs>'+group+r')',
        player+r'\s+to\s+(?P<clubs>'+club+r')\s+(?:back on|transfer|move|loan|switch)\b',
        player+r'\s+.{0,30}\b(?:move|transfer|loan)\s+from\s+'+club+r'\s+to\s+(?P<clubs>'+club+r')',
        r'(?P<clubs>'+group+r')\s+(?:have|has)\s+established contact with\s+'+club+r'\s+over\s+(?:a possible|a potential|a)\s+deal for\s+'+player,
        r'(?P<clubs>'+group+r')\s+(?:are|is)\s+(?:keeping tabs on|interested in signing)\s+'+role+player,
    ]
    targets={}
    lines=[(title,'headline_explicit')]
    if row.get('snippet_type')=='publisher_description':
        lines.extend((norm(html.unescape(line)),'publisher_description') for line in re.split(r'(?<=[.!?])\s+',row.get('snippet') or '') if line)
    for line,evidence in lines:
        if '__' in line or '?' in line or ROUTE_NEGATIVE.search(line) or ROUTE_OPINION.search(line): continue
        if re.search(r"\b(?:never|unlikely|not|without|previously|formerly)\b",line): continue
        line=re.sub(name_pattern,player,fold_letters(line),re.I)
        if player not in line:continue
        mapping={}
        def replace_club(match):
            canonical=route_canonical(match.group())
            if not canonical:return match.group()
            token='__club'+str(len(mapping))+'__'
            mapping[token]=canonical
            return token
        line=ROUTE_MATCHER.sub(replace_club,line)
        if not mapping:continue
        for canonical in interest_clubs(line,mapping):
            targets.setdefault(canonical,evidence)
        for pattern in patterns:
            for match in re.finditer(pattern,line,re.I):
                for team in re.finditer(club,match.group('clubs'),re.I):
                    canonical=mapping.get(team.group())
                    if canonical:targets.setdefault(canonical,evidence)
    return targets

def article_targets(row, name, paragraphs):
    """First-party prose may support a destination, never an origin or a completed deal."""
    if (len(name.split())<2 or row.get('language','').lower() not in ('english','en','en-gb','en-us')
            or not row.get('title') or row.get('evidence_type')=='opinion'):
        return []
    targets=set()
    key=norm(name)
    for paragraph in paragraphs:
        for sentence in re.split(r'(?<=[.!?])\s+',paragraph):
            line=norm(sentence)
            if not re.search(r'(?<!\w)'+re.escape(key)+r'(?!\w)',line):
                continue
            if (ROUTE_NEGATIVE.search(line) or ROUTE_OPINION.search(line) or '?' in line
                    or re.search(r"\b(?:not|never|no|without|denial|previously|formerly|last season|ago|could|would|might|if|unlikely|should)\b",line)):
                return []
            if len(line)>320 or '__' in line:
                continue
            targets.update(explicit_named_targets({'title':line},name))
    return sorted(targets) if 0<len(targets)<=3 else []


def named_move(row, name):
    """Extract endpoints within one clause, independent of the feed tag."""
    title=norm(html.unescape(row['title']))
    if '__' in title or '?' in title or ROUTE_NEGATIVE.search(title) or ROUTE_OPINION.search(title):
        return None
    aliases=route_player_aliases(row,name)
    person=r'(?<!\w)(?:'+'|'.join(map(re.escape,aliases))+r')(?!\w)'
    title=re.sub(person,'__player__',title)
    if '__player__' not in title:return None
    teams={}
    def token(match):
        label=route_canonical(match.group())
        if not label:return match.group()
        key='__club%d__'%len(teams)
        teams[key]=label
        return key
    title=ROUTE_MATCHER.sub(token,title)
    origin=r'(?P<src>__club\d+__)'
    target=r'(?P<dst>__club\d+__)'
    routes=set()
    for pattern in (
        r'__player__ (?:(?:will|could|may|set to|is set to|has agreed to) )?(?:join[s]?|signs? for|move[s]? to) '+target+r' (?:on loan )?from '+origin,
        r'__player__ (?:on loan |loan |transfer |move )?from '+origin+' to '+target,
        target+r' (?:(?:have|are|has|is) )?(?:hold talks with|in talks with|agree(?:s|d)? (?:a )?(?:fee|deal) with) '+origin+r' (?:for|to sign|to loan) __player__',
        target+r' (?:(?:have|are|has|is) )?(?:signs?|signing|make (?:a )?move to sign|agreed to sign|in talks to sign|loan(?:s|ed)?|close to signing) __player__ (?:on loan )?from '+origin,
        origin+r' (?:agree(?:s|d)? to )?(?:sell[s]?|loan[s]?|loan out) __player__ to '+target,
    ):
        for match in re.finditer(pattern,title):
            src,dst=teams[match['src']],teams[match['dst']]
            if route_club_key(src)!=route_club_key(dst):routes.add((src,dst))
    return next(iter(routes)) if len(routes)==1 else None


def transfer_relationship(row, item, cached=None):
    """Only explicit named-player transfer wording establishes endpoints."""
    name=item.get('player_name')
    result=dict(current_club=None,from_club=None,to_club=None,relationship_evidence=None,to_clubs=[],interested_clubs=[])
    if not name or item.get('report_type')=='contract' or row.get('evidence_type')=='opinion': return result
    if re.search(r'\b'+re.escape(norm(name))+r' (?:alternative|replacement)\b',norm(row.get('title',''))):
        return result
    title=norm(row.get('title',''))
    player=r'\b'+re.escape(norm(name))+r'\b'
    # A question alone cannot establish interest. Only accept a direct,
    # independent assertion about this exact roster player in the summary.
    if ('?' in title and item.get('report_type')!='pundit_suggestion'
            and row.get('snippet_type')=='publisher_description'
            and row.get('evidence_type')!='opinion' and not ROUTE_NEGATIVE.search(title)
            and not ROUTE_OPINION.search(title) and len(name.split())>=2):
        desc=norm(row.get('snippet') or '')
        if (not ROUTE_NEGATIVE.search(desc) and not ROUTE_OPINION.search(desc) and '?' not in desc
                and not re.search(r'\b(?:not|no|never|previously|against|unlikely|formerly)\b',desc)
                and (re.search(player+r"'s proposed move to .{1,40} is .{1,90}in loan talks",desc)
                     or re.search(r'\bare poised to turn their attention to .{1,55}'+player,desc))):
            targets=explicit_named_targets({'title':desc},name)
            agreed=[c for c in targets if any(route_canonical(m[0])==c for m in ROUTE_MATCHER.finditer(title))]
            if len(agreed)==1:
                result.update(to_club=agreed[0],to_clubs=agreed,interested_clubs=agreed,relationship_evidence='publisher_description')
        return result
    if item.get('report_type')=='pundit_suggestion':
        for origin,pattern in CLUBS.items():
            if origin!=row.get('club') and re.search(r'\bcurrent\s+(?:'+pattern+r')\s+(?:deal|contract)\b',title,re.I):
                result.update(current_club=origin,from_club=origin,relationship_evidence='headline_explicit')
        if re.search(r'\b(?:sign|move for)\s+'+player,title):
            result['to_clubs']=[row['club']]
        return result
    if re.search(r"\b(?:not interested|no interest|rules? out|not joining|denies|won't sign|will not sign)\b",title):return result
    if row.get('object_targets') and ' instead of ' in title:
        title=title.split(' instead of ',1)[0]
    if ROUTE_NEGATIVE.search(title) or ROUTE_OPINION.search(title) or '?' in title:return result
    named={club for club,matcher in CLUB_MATCHERS.items() if matcher.search(title)}
    clubs=[(club,pattern) for club,pattern in CLUBS.items() if club in named]
    for origin,pattern in clubs:
        if origin==row.get('club'): continue
        if item['direction']=='arrival' and re.search(player+r'\s+from\s+(?:'+pattern+r')\b',title,re.I):
            result.update(from_club=origin,to_club=row['club'],relationship_evidence='headline_explicit')
    if item['direction']=='departure':
        for destination,pattern in clubs:
            if destination==row.get('club') or destination=='Other clubs': continue
            if re.search(player+r'.{0,80}\b(?:leave|leaving|depart|departing)\s+(?:'+CLUBS.get(row['club'],re.escape(row['club']))+r')\s+for\s+(?:'+pattern+r')\b',title,re.I):
                result.update(from_club=row['club'],to_club=destination,relationship_evidence='headline_explicit')
    move=named_move(row,name)
    if move:
        origin,destination=move
        # The headline is more specific than secondary mentions in a snippet.
        result.update(from_club=origin,current_club=origin,to_club=destination,
                      to_clubs=[destination],interested_clubs=[destination],
                      current_club_evidence='headline_explicit',relationship_evidence='headline_explicit')
        return result
    # Both endpoints must be explicitly tied to the same named player.
    for origin in sorted(named):
        for destination in sorted(named-{origin}):
            src=r'\b(?:'+CLUBS[origin]+r')\b'
            dst=r'\b(?:'+CLUBS[destination]+r')\b'
            if re.search(player+r' (?:move |transfer )?from '+src+' to '+dst,title,re.I) or re.search(dst+r' (?:agree deal to sign|in talks to sign|sign|set to sign) '+player+' from '+src,title,re.I):
                result.update(from_club=origin,to_club=destination,relationship_evidence='headline_explicit')
    # A named move with a stated origin must work from both club pages.
    if not result['from_club']:
        for origin,pattern in clubs:
            if re.search(r'\b(?:weigh(?:s|ing)? up (?:a )?move for|in talks to sign|bid for)\s+'+player+r"\s+from\s+(?:"+pattern+r")\b",title,re.I):
                result.update(from_club=origin,relationship_evidence='headline_explicit')
                break
    if result['from_club']:
        result.update(current_club=result['from_club'],current_club_evidence='headline_explicit')
    # Match explicit interest clauses, including coordinated club lists.
    interested=set()
    if clubs and re.search(player,title,re.I):
        combined='(?:'+'|'.join('(?:'+pattern+')' for _,pattern in clubs)+')'
        group=combined+r'(?:\s*(?:,|and|&|or)\s*'+combined+r'){0,5}'
        for match in re.finditer(r'(?P<clubs>'+group+r')\s+(?:(?:are|is|both|reportedly)\s+){0,4}(?:interested in signing|keen to sign|monitoring|tracking|targeting|eyeing|linked with)\s+'+player,title,re.I):
            for club,pattern in clubs:
                if re.search(pattern,match.group('clubs'),re.I): interested.add(club)
    named_targets=explicit_named_targets(row,name) or negotiation_targets(row,name)
    identity=row.get('player_identity') or {}
    if row.get('snippet_type')=='publisher_description':
        desc=norm(row.get('snippet') or '')
        if (identity.get('source') in ('official_fpl','wikipedia_squad') and not ROUTE_NEGATIVE.search(desc)
                and not ROUTE_OPINION.search(desc) and '?' not in desc
                and not re.search(r'\b(?:not|no|never|unlikely|against)\b',desc)):
            pair=re.search(r'\bas (.+?) and (.+?) consider move$',title)
            if pair and re.search(r'\b(?:top scorer|striker|midfielder|defender) '+player+r'$',desc):
                teams=[route_canonical(c) for c in pair.groups()]
                if all(teams) and any(route_club_key(route_canonical(m[0]))==route_club_key(identity.get('current_club')) for m in ROUTE_MATCHER.finditer(title)):
                    named_targets.update({c:'publisher_description' for c in teams})
            enquiry=re.search(r'^(.+?): (.+?) enquire about (?:spectacular )?(.+?) transfer\b',title)
            if (enquiry and len(enquiry[3].split())>=3 and norm(name).endswith(' '+enquiry[3])
                    and route_canonical(enquiry[1]) and route_canonical(enquiry[2])
                    and route_club_key(route_canonical(enquiry[1]))==route_club_key(identity.get('current_club'))
                    and 'identified the '+enquiry[1]+' star as a top target' in desc):
                named_targets[route_canonical(enquiry[2])]='publisher_description'
    if row.get('object_targets') and row.get('possible_players')==[name]:
        named_targets.update({t:'publisher_description' for t in row['object_targets']})
    if named_targets and row.get('snippet_type')=='publisher_description':
        identity=row.get('player_identity') or {}
        registered=identity.get('current_club')
        if registered and identity.get('source') in ('official_fpl','wikipedia_squad'):
            for alias in route_player_aliases(row,name):
                source=re.search(r'\b(?:to sign|signing) '+re.escape(alias)+r' from (.+)',norm(row.get('snippet') or ''))
                seller=ROUTE_MATCHER.match(source[1]) if source else None
                if seller and route_club_key(route_canonical(seller[0]))!=route_club_key(registered):
                    return result
    if named_targets and not result['from_club']:
        # A player joining a named club from another one also establishes
        # the origin when an intervening phrase separates him from the verb.
        for alias in route_player_aliases(row,name):
            match=re.search(r'\b'+re.escape(alias)+r' (?:reaches decision on |in talks about )?joining (.+?) from (.+)$',title)
            if match:
                source=ROUTE_MATCHER.match(match[2])
                if source and route_canonical(match[1]) in named_targets:
                    origin=route_canonical(source[0])
                    result.update(from_club=origin,current_club=origin,current_club_evidence='headline_explicit')
                    break
    # Some headlines describe only a former club. Require the same buying
    # phrase in the headline and slug, plus the squad player's full name.
    identity=row.get('player_identity') or {}
    if (not named_targets and item.get('direction')=='arrival'
            and identity.get('source') in ('official_fpl','wikipedia_squad')
            and roster_key(identity.get('name') or '')==roster_key(name)
            and len(name.split())>=2 and re.search(r'\b(?:ex-|former )',title)):
        path=roster_key(unquote(urlsplit(row.get('url','')).path))
        for team in named:
            for alias in club_headline_aliases(team):
                phrase=r'\b'+re.escape(alias)+r' (?:now )?in talks to sign '
                if re.search(phrase,title) and re.search(phrase+re.escape(roster_key(name))+r'\b',path):
                    named_targets[team]='headline_and_slug'
    # Fall back to the private article cache only for this exact headline and player.
    # An article never adds a second club to a more specific headline or summary.
    cached=cached or {}
    if (not named_targets and not interested and not result['to_club']
            and row.get('evidence_type')!='opinion'
            and cached.get('target_headline')==title and norm(cached.get('player') or '')==norm(name)
            and not ROUTE_NEGATIVE.search(norm(row.get('snippet') or ''))
            and not ROUTE_OPINION.search(norm(row.get('snippet') or ''))):
        choices=cached.get('article_targets')
        if isinstance(choices,list) and 0<len(choices)<=3 and all(isinstance(t,str) and t in CLUBS and t!='Other clubs' for t in choices):
            named_targets={team:'publisher_article' for team in choices}
    interested.update(named_targets)
    if result['to_club']: interested.add(result['to_club'])
    interested={club for club in interested if route_club_key(club)!=route_club_key(result['from_club'])}
    if named_targets and not result['relationship_evidence']:
        result['relationship_evidence']='headline_explicit' if 'headline_explicit' in named_targets.values() else next(iter(named_targets.values()))
    if len(interested)==1 and not result['to_club']:result['to_club']=next(iter(interested))
    result['interested_clubs']=sorted(interested)
    result['to_clubs']=sorted(interested)
    if len(interested)>1:
        result['to_club']=None
        if not result['relationship_evidence']:result['relationship_evidence']='headline_explicit'
    return result


POSITION_WORDS={
    'GK':r'goalkeeper',
    'DF':r'defender|(?:centre|center|full|left|right|wing)[- ]back',
    'MF':r'midfielder',
    'FW':r'striker|winger|forward|attacker',
}
POSITION_PATTERN='(?:'+'|'.join(POSITION_WORDS.values())+')'

def reported_position(row,name):
    # Use only explicit labels adjacent to this player's full name.
    if not name or len(name.split())<2:return None
    lines=[row.get('title') or '']
    if row.get('snippet_type')=='publisher_description':lines.append(row.get('snippet') or '')
    person=re.escape(norm(name))
    codes={code for line in lines for code,roles in POSITION_WORDS.items()
           if re.search(r'\b(?:'+roles+r')\s+'+person+r'\b',norm(line))}
    return next(iter(codes)) if len(codes)==1 else None


def description_membership(row, name):
    """A named positional description is a reported membership, not verified roster data."""
    if not name: return None
    description=norm(row.get('snippet') or '')
    player=r'\b'+re.escape(norm(name))+r'\b'
    roles=POSITION_PATTERN
    if not re.search(player,description,re.I):return None
    if row.get('snippet_type','publisher_description')!='publisher_description':return None
    matches=set()
    for match in ROUTE_MATCHER.finditer(description):
        prefix=description[:match.start()]
        if re.search(r'\b(?:ex|former|on loan from)[ -]$',prefix):continue
        suffix=description[match.end():]
        if re.match(r"(?: have| has)? demanded [£€$][0-9.]+(?:m| million) for (?:winger |forward |midfielder |defender )?"+player,suffix):
            matches.add(route_canonical(match[0]))
        if re.match(r"'s "+player+r" is on .{2,40}'s radar",suffix):
            matches.add(route_canonical(match[0]))
        if (re.match(r"(?:['’]s)? (?:teenage |young |attacking |defensive )?"+roles+r" "+player,suffix)
                or (prefix.endswith("terms with ") and re.match(r"['’]s "+player,suffix))):
            matches.add(route_canonical(match[0]))
    return next(iter(matches)) if len(matches)==1 else None

def learned_membership(entry, as_of):
    """Reuse recent, consistent claims only; never infer membership from linked clubs."""
    date=parse_date(as_of)
    if not date or entry.get('identity_status') in ('ambiguous','quarantined'):return None
    changed=parse_date(entry.get('membership_reset'))
    if changed and changed>date:return None
    claims=[]
    for host,claim in entry.get('membership_claims',{}).items():
        observed=parse_date(claim.get('date'))
        if observed and date-timedelta(days=30)<=observed<=date and claim.get('club') and claim.get('url'):
            if (changed and observed<=changed) or not host or (urlsplit(claim['url']).hostname or '').removeprefix('www.')!=host:continue
            claims.append((host,claim))
    if len(claims)<2 or len({c['club'] for _,c in claims})!=1: return None
    if len({c.get('excerpt_key') or c['url'] for _,c in claims})<2:return None
    if any(m.get('current_club') and route_club_key(m['current_club'])!=route_club_key(claims[0][1]['club']) for m in entry.get('authoritative_identities',{}).values()):return None
    if any(route_club_key(c)!=route_club_key(claims[0][1]['club']) for c in entry.get('wiki_memberships',{})):return None
    return {'club':claims[0][1]['club'],'sources':sorted({c['url'] for _,c in claims}), 'status':'corroborated_publisher_claim'}

LETTER_MAP=str.maketrans({'ı':'i','ð':'d','æ':'ae','ø':'o','ł':'l','þ':'th'})


def fold_letters(value):
    return value.translate(LETTER_MAP)


def roster_key(value):
    return ' '.join(re.findall(r"[^\W_]+", fold_letters(norm(value))))

def roster_lookup(registry, now):
    """Build a bounded full-name index. A surname by itself never establishes identity."""
    index={}
    for key,entry in registry.items():
        if entry.get('identity_status') in ('ambiguous','quarantined'): continue
        claims=entry.get('authoritative_identities',{})
        memberships=entry.get('wiki_memberships',{})
        if len(claims)>1: continue
        fresh=lambda stamp: stamp and timedelta(0)<=now-stamp<=timedelta(days=7)
        clubs=[c for c,m in memberships.items() if m.get('source') and fresh(parse_date(m.get('observed_at')))]
        identity=next(iter(claims.values()),{})
        official=identity.get('source')=='official_fpl' and entry.get('identity_status')=='verified' and fresh(parse_date(identity.get('observed_at')))
        if len(clubs)!=1 and not official: continue
        name=entry.get('display_name') or key
        if norm(name)!=key or len(name.split())<2 or invalid_identity(name): continue
        aliases=[name]
        if entry.get('identity_status')=='verified': aliases+=identity.get('aliases',[])
        for alias in aliases:
            if not isinstance(alias,str): continue
            alias=roster_key(alias)
            if 2<=len(alias.split())<=6:index.setdefault(alias,set()).add(name)
    # Resolve duplicate official and wiki spellings only where the two
    # identities explicitly list each other and their clubs agree.
    for key,names in index.items():
        if len(names)!=2:continue
        for canonical,other in (tuple(names),tuple(reversed(tuple(names)))):
            first=registry.get(norm(canonical),{})
            second=registry.get(norm(other),{})
            a=next(iter(first.get('authoritative_identities',{}).values()),{})
            b=next(iter(second.get('authoritative_identities',{}).values()),{})
            if (a.get('source')=='official_fpl' and b.get('source')=='wikidata'
                    and canonical in b.get('aliases',[]) and other in a.get('aliases',[])
                    and len(second.get('wiki_memberships',{}))==1 and a.get('current_club')
                    and route_club_key(a['current_club'])==route_club_key(next(iter(second['wiki_memberships'])))):
                index[key]={canonical}
    return index

def roster_names(text,index):
    words=roster_key(text).split()[:90]
    matches=set()
    for i in range(len(words)):
        for end in range(i+2,min(len(words),i+6)+1):
            matches.update(index.get(' '.join(words[i:end]),()))
    return matches


def roster_match(row,index):
    if not index or row.get('player_identity') or row.get('player_evidence'): return ''
    matches=roster_names(row['title'],index)
    if len(matches)!=1:return ''
    name=matches.pop()
    return name if roster_key(name)!=roster_key(row.get('author') or '') else ''


def named_objects(row,index):
    """Return only explicit objects of transfer verbs, in publisher order."""
    title=norm(row.get('title','')).split(' instead of ',1)[0]
    if (not index or row.get('language','').lower() not in ('english','en','en-us','en-gb')
            or row.get('evidence_type')=='opinion' or ROUTE_NEGATIVE.search(title)
            or ROUTE_OPINION.search(title) or '?' in title):
        return []
    snippet=row.get('snippet','') if row.get('snippet_type')=='publisher_description' else ''
    if ROUTE_NEGATIVE.search(norm(snippet)) or ROUTE_OPINION.search(norm(snippet)):return []
    for line in (title,norm(re.split(r'(?<=[.!?])\s+',snippet)[0])):
        if not line or re.search(r'\b(?:never|not|no|last year|former|previously|against|without|unlikely|should|urged)\b|\?',line):continue
        # Do not let a second pursuit overwrite the object of the first offer.
        lead=re.split(r'\b(?:as they also|while also|instead of|rather than)\b',line)[0]
        words=roster_key(lead)
        if not re.search(r'\b(?:identified|eyeing|target|targeting|contacts|sign|signing|interest|interested|monitoring|tracking|for)\b',words):continue
        names=roster_names(lead,index)
        found=[]
        for name in names:
            key=roster_key(name)
            if ' '+key+' ' not in ' '+words+' ':
                parts=words.split()
                aliases=[' '.join(parts[i:j]) for i in range(len(parts)) for j in range(i+2,min(len(parts),i+6)+1)
                         if index.get(' '.join(parts[i:j]))=={name}]
                if len(aliases)!=1:continue
                key=aliases[0]
            if (index.get(key)!={name} or key==roster_key(row.get('author',''))
                    or family_reference(name,title+' '+snippet)):continue
            person=r'\b'+re.escape(key)+r'\b'
            if re.search(person+r' (?:replacement|alternative|s successor|s replacement)\b',words):continue
            # A second object is only allowed in a coordinated list governed by one verb.
            pair=re.search(r'\b(?:interested in|targeting|monitoring|tracking|looking to sign) (?:strikers |defenders |wingers |midfielders )?(.+?) and (.+?)(?: as they | this | in january|$)',words)
            if pair and len(names)==2 and all(index.get(a) and len(index[a])==1 for a in pair.groups()) and key in pair.groups():
                targets=explicit_named_targets({'title':words[:pair.start(1)]+key},name)
            else:
                if not re.search(r'\b(?:identified|eyeing|target|targeting|contacts|sign|signing|interest in|interested in|monitoring|tracking|agreement with|for) (?:\w+ ){0,6}'+person,words):continue
                targets=explicit_named_targets({'title':lead,'player_identity':{'name':name,'aliases':[key]}},name)
            if targets:
                found.append((words.find(key),name,sorted(targets)))
        if found:
            if len(found)>1 and (len(found)!=2 or not pair or found[0][2]!=found[1][2]):return []
            return [(name,targets) for _,name,targets in sorted(found)]
    return []


def object_subject(row,objects):
    if not objects:return row
    name,targets=objects[0]
    # Drop every inherited identity field if the old subject was a comparator.
    old=player_name(row)
    if old==name and len(objects)==1 and ' instead of ' not in norm(row.get('title','')):return row
    if old and roster_key(old)!=roster_key(name):
        line=norm(row.get('title','')+' '+row.get('snippet',''))
        if not re.search(r'\b(?:a better fit than|as they aim to|alternative|instead of|as they also|while also|agents? as|representatives|better than|called a|replacement|compared to)\b',roster_key(line)):
            return row
    clean={k:v for k,v in row.items() if k not in ('player_identity','identity_evidence','article_direction','article_report_type')}
    return dict(clean,possible_players=[name],player_evidence=['squad_description'],object_targets=targets)


def second_object(objects,registry,now):
    if len(objects)!=2:return []
    name,targets=objects[1]
    entry=registry.get(norm(name),{})
    if entry.get('identity_status') in ('ambiguous','quarantined'):return []
    clubs=[club for club,m in entry.get('wiki_memberships',{}).items() if m.get('source')
           and (stamp:=parse_date(m.get('observed_at'))) and timedelta(0)<=now-stamp<=timedelta(days=7)]
    if len(clubs)!=1:return []
    origin=clean_club_name(clubs[0])
    ids=entry.get('authoritative_identities',{})
    if len(ids)>1 or any(m.get('current_club') and route_club_key(m['current_club'])!=route_club_key(origin) for m in ids.values()):return []
    if any(route_club_key(t)==route_club_key(origin) for t in targets):return []
    return [dict(name=name,player_id=next(iter(ids),''),from_club=origin,to_clubs=targets)]


def lead_subject(row,index):
    """Separate an explicit target from a teammate or a conditional second deal."""
    if row.get('player_identity') or row.get('player_evidence'):return ''
    title=norm(row.get('title') or '')
    summary=norm(row.get('snippet') or '')
    if '?' in title or ROUTE_NEGATIVE.search(title) or ROUTE_OPINION.search(title):return ''
    # Only use a complete, unambiguous full name immediately tied to the action.
    lead=re.split(r'\b(?:alongside|especially with|if a |as |while |whilst |instead of )',title,maxsplit=1)[0]
    intro=re.split(r'\b(?:especially with|if a |alongside|instead of )|[.!?]',summary,maxsplit=1)[0]
    for part in (lead,intro):
        matches=roster_names(part,index)
        if len(matches)!=1:continue
        name=matches.pop()
        key=roster_key(name)
        if key==roster_key(row.get('author') or '') or family_reference(name,title+' '+summary):continue
        if key not in roster_key(part) or unrelated_clause(row,name):continue
        if part==intro and (roster_names(title,index) or ROUTE_NEGATIVE.search(intro) or ROUTE_OPINION.search(intro)):continue
        words=roster_key(part)
        person=r'\b'+re.escape(key)+r'\b'
        if re.search(r'\b(?:not|never|against|deny|denies|replacement for|compared to|brother of)\b',words):continue
        if (re.search(person+r' (?:keen on joining|wants to join|agrees terms with|set to join)\b',words)
            or re.search(r'\b(?:eye|eyes|target|targeting|offered|in talks to sign|contact with \w+ over) '+person+r'(?: loan| deal| transfer|$)',words)
            or re.search(r'\b(?:sign|signing|bid for|pursuit of) (?:\w+ ){0,3}(?:striker|midfielder|defender|winger|goalkeeper|forward|(?:left|right|centre|full|wing) back) '+person+r'(?: in january| this summer| as .+)?$',words)):
            return name
    return ''


def summary_subject(row,index):
    # A single fresh roster match must be the object of a transfer phrase
    # or be independently named in the article slug. Ignore bylines and comparisons.
    if (not index or row.get('snippet_type')!='publisher_description'
            or (row.get('language') or '').lower() not in ('en','english','en-gb','en-us')):return row
    summary=row.get('snippet') or ''
    names=roster_names(summary,index)
    if len(names)>1 and not roster_names(row.get('title',''),index):
        # A lead offer and a secondary pursuit are two different stories.
        # Resolve the object of the first offer and remove the other player's
        # cached identity before applying the ordinary roster checks.
        lead=re.split(r'\bas they also\b|\bwhile also\b',summary,maxsplit=1,flags=re.I)
        if len(lead)==2 and len(primary:=roster_names(lead[0],index))==1:
            name=primary.pop()
            if (not row.get('player_identity') and not family_reference(name,summary)
                    and roster_key(name)!=roster_key(row.get('author') or '')
                    and re.search(r'\b(?:bid|offer) to sign (?:\w+ ){1,5}'+re.escape(roster_key(name))+r'$',roster_key(lead[0]))
                    and explicit_named_targets(dict(row,snippet=lead[0]),name)):
                return dict(row,possible_players=[name],player_evidence=['squad_description'])
    if len(names)>1 or len(roster_names(row.get('title',''),index))>1:
        target=lead_subject(row,index)
        if not target:return row
        return dict(row,possible_players=[target],player_evidence=['squad_description'])
    if len(names)!=1:return row
    name=names.pop()
    key=roster_key(name)
    title=row.get('title','')
    if (key==roster_key(row.get('author') or '') or family_reference(name,summary)
            or roster_names(title,index) or unrelated_clause(row,name)):return row
    old=row.get('player_identity') or {}
    previous=[old.get('name')]+(old.get('aliases') or [])+(row.get('possible_players') or [])
    path=roster_key(unquote(urlsplit(row.get('url','')).path))
    text=' '+roster_key(summary)+' '
    context=' '+roster_key(title)+' '+path+' '+text
    for alias in previous:
        if not isinstance(alias,str) or not alias:continue
        other=roster_key(alias)
        if key==other and old.get('name'):return row
        if key!=other and ' '+other+' ' in context and invalid_identity(alias)!='non_player':return row
    prefix=text.partition(' '+key+' ')[0]
    if re.search(r'\b(?:instead of|compared to|replacement for|rather than|according to|like|alongside)\b',prefix[-70:]):return row
    if ROUTE_NEGATIVE.search(prefix) or ROUTE_OPINION.search(prefix):return row
    direct=re.search(r'\b(?:sign|signing|pursuit of|race for|enquiries for|enquired about|bid for|interest in|contact with \w+ over) (?:[\w]+ ){0,3}(?:star|teenager|youngster|superstar|forward|attacker|midfielder|defender|winger|goalkeeper|striker|linked|(?:left|right|centre|full|wing) back)$',prefix)
    direct=direct or re.search(r'\b(?:made |make )?(?:first |initial )?contact with \w+ over$',prefix)
    if not direct and ' '+key+' ' not in ' '+path+' ':return row
    clean={k:v for k,v in row.items() if k not in ('player_identity','identity_evidence','player_evidence',
           'article_direction','article_report_type','story_key','related_reports','related_publishers',
           'earliest_detected_source','earliest_detected_url','earliest_detected_at')}
    return dict(clean,possible_players=[name],player_evidence=['squad_description'])

def unrelated_clause(row, candidate):
    """Separate two distinct club stories joined by 'as' in one headline."""
    if not candidate:return False
    title=norm(row.get('title',''))
    person=re.escape(norm(candidate))
    if family_reference(candidate,title+' '+(row.get('snippet') or '')):return True
    kin=r'(?:brother|sister|son|daughter|cousin)'
    if re.search(rf"\b{kin} of {person}\b|\b{person}'s (?:younger |older )?{kin}\b",title):
        return True
    parts=re.split(r'\s+(?:as|while|whilst|meanwhile)\s+',title)
    if len(parts)!=2:return False
    left,right=parts
    pattern=CLUBS.get(row.get('club'))
    if not pattern or re.search(pattern,left,re.I) or not re.search(pattern,right,re.I):return False
    if norm(candidate) not in left or norm(candidate) in right:return False
    return bool(re.search(r"\b(?:interest in|move for|bid for|to sign|signing)\b",left)
                and re.search(r"\b(?:move for|bid for|to sign|targeting|eyeing)\b",right)
                and not re.search(r"\b(?:him|same|also|rival|race|too)\b",right))


def season_index(profiles, now):
    """Only unambiguous full names from a fresh official FPL snapshot."""
    index={}
    for profile in profiles:
        if profile.get('source')!='official_fpl':continue
        pid=profile.get('player_id','')
        observed=parse_date(profile.get('observed_at'))
        if not (isinstance(pid,str) and re.fullmatch(r'fpl:2026-27:[1-9][0-9]{0,5}',pid)
                and observed and timedelta(0)<=now-observed<timedelta(days=1)):continue
        for alias in [profile.get('name')]+(profile.get('aliases') or []):
            if isinstance(alias,str) and len(roster_key(alias).split())>=2:
                index.setdefault(roster_key(alias),{})[pid]=profile
    return {key:next(iter(rows.values())) for key,rows in index.items() if len(rows)==1}


def attach_season(card, entry, profiles):
    """Season performance never establishes a transfer relationship or player identity."""
    if card.get('player_metadata_source')!='official_fpl' or entry.get('identity_status') in ('ambiguous','quarantined'):
        return
    profile=profiles.get(roster_key(card.get('player_name') or ''))
    if not profile:return
    pid=profile['player_id']
    ids=entry.get('authoritative_identities',{})
    if ids and set(ids)!={pid}:return
    if card.get('player_id') and card['player_id']!=pid:return
    if not card.get('player_id') and (entry.get('identity_status')!='verified' or pid not in ids):return
    if not profile.get('current_club') or route_club_key(profile['current_club'])!=route_club_key(card.get('player_current_club')):return
    if profile.get('position') in ('Forward','Midfielder','Defender','Goalkeeper'):
        card['player_position']=profile['position']
    stats=profile.get('statistics') or {}
    if not isinstance(stats,dict) or not re.fullmatch('[A-Z]{3}',stats.get('team') or ''):return
    for field,low,high in [('minutes',0,4000),('goals',0,100),('assists',0,100),('code',1,99999999)]:
        if type(stats.get(field)) is not int or not low<=stats[field]<=high:return
    card['player_id']=pid
    card['season_stats']={k:stats[k] for k in ('team','code','minutes','goals','assists')}
    card['season_stats'].update(id=pid,at=int(parse_date(profile['observed_at']).timestamp()))


# Only an actual route can add an article to another hub. Comparing the
# canonical club keys also handles short FPL names such as Man Utd and Spurs.
FEED_BY_CLUB={route_club_key(team):slug(team) for team in CLUBS if team not in ('England','Ireland','Other clubs')}


def route_hubs(item, now):
    name=item.get('player_name')
    if (not name or len(name.split())<2 or item.get('report_type') in ('contract','pundit_suggestion')
            or item.get('evidence_type')=='opinion' or not item.get('to_clubs')
            or item.get('relationship_evidence') not in ('headline_explicit','publisher_description','headline_and_slug','publisher_article')):
        return {}
    title=norm(html.unescape(item['title']))
    if '?' in title or ROUTE_NEGATIVE.search(title) or ROUTE_OPINION.search(title):return {}
    source=route_club_key(item.get('from_club'))
    if not source or source not in FEED_BY_CLUB:return {}
    if any(v and route_club_key(v)!=source for v in (item.get('player_current_club'),item.get('current_club'))):
        return {}
    body_link=item.get('relationship_evidence')=='publisher_article'
    if body_link or item.get('current_club_evidence')!='headline_explicit':
        identity=item.get('player_identity') or {}
        stamp=parse_date(identity.get('observed_at'))
        verified=(identity.get('source') in ('official_fpl','wikipedia_squad') and stamp
                  and timedelta(0)<=now-stamp<=timedelta(days=7)
                  and identity.get('player_id') and identity['player_id']==item.get('player_id')
                  and route_club_key(identity.get('current_club'))==source)
        if body_link and not verified:return {}
        if not verified and item.get('player_metadata_source') not in ('official_fpl','wikipedia_squad'):
            return {}
    targets={route_club_key(t) for t in item['to_clubs']}
    if source in targets or len(targets)>4 or not targets<=FEED_BY_CLUB.keys():return {}
    return {FEED_BY_CLUB[source]:'departure',**{FEED_BY_CLUB[t]:'arrival' for t in sorted(targets)}}


def link_club_reports(groups, now):
    """Distribute one report once per endpoint without reprocessing copies."""
    proposals={}
    updates=[]
    conflicts=set()
    occupied={}
    for club,items in groups.items():
        seen=occupied[club]=set()
        for row in items:
            key=article_key(row['url']) or row['url']
            seen.add(key)
            seen.update(article_key(c['url']) or c['url'] for c in row.get('matching_copies',[]))
            if not article_key(row['url']):continue
            hubs=route_hubs(row,now)
            if club not in hubs:continue
            direction=hubs[club]
            if row['direction'] not in (direction,'unclassified'):
                conflicts.add(key)
                continue
            if row['direction']=='unclassified':updates.append((key,row,direction))
            signature=(row.get('player_id') or norm(row['player_name']),hubs)
            if key in proposals and proposals[key][0]!=signature:
                conflicts.add(key)
            else:
                proposals.setdefault(key,(signature,row))
    for key,row,direction in updates:
        if key not in conflicts:
            row.update(direction=direction,direction_evidence=row['relationship_evidence'],
                       report_type='reported_exit' if direction=='departure' else 'reported_interest')
    # Bound incremental payloads and prioritise the latest original coverage.
    added={}
    for key,((_,hubs),row) in sorted(proposals.items(),key=lambda p:parse_date(p[1][1]['date']),reverse=True):
        if key in conflicts:continue
        for dest,direction in hubs.items():
            if dest not in groups or key in occupied[dest] or added.get(dest,0)>=24:continue
            copy=dict(row,direction=direction,direction_evidence='linked_route',
                      report_type='reported_exit' if direction=='departure' else 'reported_interest',
                      story_key=dest+'|'+norm(row['player_name']))
            groups[dest].append(copy)
            occupied[dest].add(key)
            added[dest]=added.get(dest,0)+1
    for club in added:
        groups[club].sort(key=lambda row:parse_date(row['date']),reverse=True)


def player_links(row, registry):
    """Conservative provisional associations, not verified football identities."""
    import hashlib
    if row.get('player_evidence') != ['structured_article']:
        return []
    result={}
    for raw in row.get('possible_players') or []:
        if not isinstance(raw,str): continue
        name=re.sub(r"^(?:United|USMNT)[’']s\s+", "", raw.strip(), flags=re.I)
        name=re.sub(r"[’']s$", "", name)
        key=norm(name)
        if key in {'old trafford','paul scholes','julien laurens','mauricio pochettino'} or len(key.split())<2:
            continue
        entry=registry.get(key,{})
        if (key==norm(row.get('author') or '') or invalid_identity(name)
                or unrelated_clause(row,name) or entry.get('identity_status') in ('ambiguous','quarantined')
                or len(entry.get('authoritative_identities',{}))>1):
            continue
        if key:
            pid=hashlib.sha256(key.encode()).hexdigest()[:24]
            result[pid]={'id':pid,'name':name,'identity_status':'unverified'}
    return list(result.values())

def build(data, registry=None, article_links=None):
    registry=registry or {}
    # Some FPL first or second names include additional given names and surnames.
    # Only use a unique, fresh two-part alias from the official roster.
    roster_aliases={}
    linked_squads={}
    for short,entry in registry.items():
        if entry.get('identity_status') in ('quarantined','ambiguous'): continue
        # A squad may show only "Bremer" but link to the full name Gleison Bremer.
        # Never infer a club by surname alone or treat a red link as evidence.
        if len(short.split())==1 and len(short)>=4:
            for club,claim in entry.get('wiki_memberships',{}).items():
                url=claim.get('player_source_url','')
                if not isinstance(url,str) or not re.fullmatch(r'https://en[.]wikipedia[.]org/wiki/[^?#/:]+',url): continue
                full=unquote(url.split('/wiki/',1)[1]).replace('_',' ').split(' (')[0]
                key=norm(full)
                if len(key.split())>=2 and short in key.split() and claim.get('source'):
                    linked_squads.setdefault(key,{})[club]=claim
        if entry.get('identity_status')!='verified': continue
        for pid,identity in entry.get('authoritative_identities',{}).items():
            if identity.get('source')!='official_fpl' or identity.get('player_id')!=pid: continue
            for alias in identity.get('aliases',[]):
                if isinstance(alias,str) and len(norm(alias).split())>=2:
                    roster_aliases.setdefault(norm(alias),{})[pid]=identity
    player_profiles={}
    for profile in (data.get('player_metadata') or {}).get('players',[]):
        name=profile.get('name')
        if profile.get('source')=='official_fpl' and name and profile.get('current_club') and profile.get('position'):
            player_profiles[norm(name)]=profile
    originals={}
    international={}
    news={}
    groups={}
    now=datetime.now(timezone.utc)
    index=roster_lookup(registry,now)
    for full,clubs in linked_squads.items():
        if len(clubs)==1:
            membership=next(iter(clubs.values()))
            stamp=parse_date(membership.get('observed_at'))
            if stamp and timedelta(0)<=now-stamp<=timedelta(days=7):
                name=unquote(membership['player_source_url'].split('/wiki/',1)[1]).replace('_',' ').split(' (')[0]
                index.setdefault(roster_key(name),set()).add(name)
    profiles=season_index((data.get('player_metadata') or {}).get('players',[]),now)
    for r in data['items']:
        try:
            date=datetime.fromisoformat(r['date'].replace('Z','+00:00'))
            if date.tzinfo is None or not now-timedelta(days=7) <= date <= now+timedelta(minutes=10): continue
        except (ValueError,KeyError,TypeError): continue
        r=normalize_publisher(r)
        if r.get('kind') not in ('transfer','news'): continue
        if r['kind']=='transfer' and incidental_club(r): continue
        club=slug(r.get('club',''))
        u=urlsplit(r.get('url',''))
        if not club or club=='other-clubs' or u.scheme not in ('http','https') or not u.hostname or not r.get('title') or not r.get('source'): continue
        if u.hostname.lower().removeprefix('www.')=='attackingfootball.com': continue
        language = r.get('language')
        if not isinstance(language, str) or not language.strip():
            continue
        if r['kind']=='news':
            # Keep editorial context separate. Do not copy transfer headlines,
            # translated items or stories mentioning only another club into news.
            if (date < now-timedelta(days=2) or u.scheme!='https'
                or language.strip().lower() not in ('english','en','en-gb','en-us')
                or is_transfer(r['title'],r['url'])): continue
            named={slug(team) for team,matcher in CLUB_MATCHERS.items() if matcher.search(r['title'])}
            if named and club not in named: continue
            entry={field:r[field] for field in ('source','url','date','title','kind')}
            entry.update(language='English',club=club)
            if any(len(entry[k].encode())>n for k,n in [('title',2048),('url',4096),('source',250)]): continue
            news.setdefault(club,[]).append((date,entry))
            groups.setdefault(club,[])
            continue
        if language.strip().lower() not in ('english','en','en-gb','en-us'):
            # Supplemental coverage stays separate from the original-English
            # contract. Never infer player identities, routes or fees from MT.
            original=' '.join(html.unescape(r['title']).split())
            if original and len(original)<=400 and r['url'].startswith('https://') and len(r['url'])<=1024:
                originals.setdefault(club,[]).append(dict(title=original,url=r['url'],source=r['source'][:100],language=language[:32],date=r['date']))
            translated = r.get('title_en')
            if not isinstance(translated, str):
                continue
            translated = ' '.join(html.unescape(translated).split())
            original = ' '.join(html.unescape(r['title']).split())
            if not translated or not original or translated.casefold() == original.casefold():
                continue
            extra = dict(title=original, title_en=translated, source=r['source'],
                         url=r['url'], date=r['date'], language=language, kind='transfer')
            bounds = {'title':2048, 'title_en':2048, 'source':250, 'url':4096, 'language':32}
            if any(len(extra[k].encode()) > size for k,size in bounds.items()):
                continue
            international.setdefault(club, []).append((date,extra))
            groups.setdefault(club, [])
            continue
        groups.setdefault(club,[]).append((date,r))
    if not data.get('items'): raise ValueError('No input reports; preserving existing feeds')
    for club in ["southampton","arsenal","liverpool","manchester-united","manchester-city","chelsea","real-madrid","barcelona","england","ireland","tottenham-hotspur","newcastle-united","aston-villa","everton","leeds-united","leicester-city","wrexham","birmingham-city","celtic","rangers","bayern-munich","psg","juventus","ac-milan","inter-milan","bournemouth","brentford","brighton","burnley","crystal-palace","fulham","nottingham-forest","sunderland","west-ham-united","wolves","hull-city","coventry-city","ipswich-town"]: groups.setdefault(club,[])
    result={}
    compiled={}
    for club,rows in groups.items():
        seen=set(); copies={}; out=[]
        for date,r in sorted(rows,key=lambda x:x[0],reverse=True):
            key=article_key(r['url']) or r['url']
            if key in seen: continue
            seen.add(key)
            # Do not collapse short generic headlines or materially different updates.
            title=' '.join(html.unescape(r['title']).casefold().split())
            excerpt=' '.join(html.unescape(r.get('snippet') or '').casefold().split())
            if len(title)>=45 and len(excerpt)>=90 and r.get('snippet_type')=='publisher_description':
                fingerprint=(title,excerpt)
                original=copies.get(fingerprint)
                if original and original[0]-date<=timedelta(hours=36):
                    original[1].setdefault('matching_copies',[]).append({'source':r['source'],'url':r['url'],'date':r['date']})
                    continue

            out.append({k:r[k] for k in ('id','title','url','source','author','language','kind','date','related_reports','related_publishers','earliest_detected_source','earliest_detected_url','earliest_detected_at','possible_players','publisher_domain','first_seen','snippet','snippet_type') if k in r})
            for text_field in ('title','snippet','author'):
                if isinstance(out[-1].get(text_field),str):
                    out[-1][text_field]=' '.join(html.unescape(out[-1][text_field]).split())
            if len(title)>=45 and len(excerpt)>=90 and r.get('snippet_type')=='publisher_description':
                copies[fingerprint]=(date,out[-1])
            objects=named_objects(r,index)
            r=object_subject(r,objects) if objects else summary_subject(r,index)
            if r.get('player_evidence')==['squad_description']:
                out[-1]['possible_players']=r['possible_players']
                for field in ('related_reports','related_publishers','earliest_detected_source','earliest_detected_url','earliest_detected_at'):
                    out[-1].pop(field,None)
            candidate=player_name(r)
            match=roster_match(r,index)
            if match and (not candidate or roster_key(candidate)==roster_key(match)):
                candidate=match
                r=dict(r,player_evidence=['squad_headline'])
            if unrelated_clause(r,candidate):
                candidate=''
                r={k:v for k,v in r.items() if k not in ('player_identity','player_evidence','identity_evidence','article_direction','article_report_type')}
                out[-1].pop('possible_players',None)
            identity=r.get('player_identity') or {}
            if candidate and identity.get('name') and roster_key(candidate) not in {
                    roster_key(alias) for alias in [identity['name']]+(identity.get('aliases') or []) if isinstance(alias,str)}:
                # A curated title match cannot inherit someone else's ID or club.
                r={k:v for k,v in r.items() if k not in ('player_identity','identity_evidence','player_evidence','article_direction','article_report_type')}
                r['possible_players']=[candidate]
                out[-1]['possible_players']=[candidate]
            candidates=[candidate]
            # Re-evaluate archived reports against the current authoritative registry.
            # Exact, unambiguous names only; never promote quarantined candidates.
            if candidates[0] and not r.get('player_identity') and not invalid_identity(candidates[0]):
                entry=registry.get(norm(candidates[0]),{})
                identities=entry.get('authoritative_identities',{})
                if entry.get('identity_status')=='verified' and len(identities)==1:
                    identity=next(iter(identities.values()))
                    observed=parse_date(identity.get('observed_at'))
                    if identity.get('source')=='official_fpl' and identity.get('player_id') and observed and timedelta(0)<=now-observed<=timedelta(days=7):
                        r=dict(r,player_identity=identity,identity_evidence='official_roster_name_match')
                elif not identities and entry.get('identity_status') not in ('quarantined','ambiguous'):
                    claims=[]
                    for member_club,claim in entry.get('wiki_memberships',{}).items():
                        observed=parse_date(claim.get('observed_at'))
                        if observed and timedelta(0)<=now-observed<=timedelta(days=7) and claim.get('source'):
                            claims.append((member_club,claim))
                    if len(claims)==1:
                        member_club,claim=claims[0]
                        identity=dict(name=candidates[0],current_club=member_club,source='wikipedia_squad',source_url=claim['source'],observed_at=claim['observed_at'])
                        if claim.get('position') in ('GK','DF','MF','FW'):
                            identity['position']=claim['position']
                        if claim.get('player_source_url'):
                            identity['player_source_url']=claim['player_source_url']
                        r=dict(r,player_identity=identity,identity_evidence='wikipedia_squad_match')
            if candidates[0] and seed_player(r)==candidates[0] and not r.get('player_evidence'):
                out[-1]['possible_players']=[candidates[0]]
                out[-1]['identity_evidence']='curated_seed_match'
            if candidates[0]:
                out[-1].update(player=candidates[0],player_name=candidates[0],player_candidate=candidates[0],story_key=club+'|'+norm(candidates[0]),player_confidence='heuristic')
                profile=player_profiles.get(norm(candidates[0]))
                if profile:
                    out[-1].update(player_current_club=profile['current_club'],player_position=profile['position'],player_crest_url=profile.get('crest_url',''),player_metadata_source='official_fpl')
            out[-1]['players']=player_links(r,registry)
            out[-1]['direction'],out[-1]['report_type']=classify(r)
            if (out[-1]['direction'],out[-1]['report_type'])==('unclassified','unclassified') and r.get('player_evidence')==['structured_article'] and (r.get('article_direction'),r.get('article_report_type')) in {('arrival','reported_interest'),('departure','reported_exit'),('unclassified','contract'),('unclassified','pundit_suggestion')}:
                out[-1]['direction']=r['article_direction']
                out[-1]['report_type']=r['article_report_type']
                out[-1]['direction_evidence']='article_heading'
            out[-1].update(transfer_relationship(r,out[-1],(article_links or {}).get(r['url'])))
            if r.get('player_identity') and (r.get('player_evidence')==['official_roster_article'] or r.get('identity_evidence')=='official_roster_name_match'):
                identity=r['player_identity']
                out[-1].update(player_id=identity['player_id'],player_identity=identity)
                if not out[-1]['current_club']:
                    out[-1]['current_club']=identity.get('current_club')
                    out[-1]['current_club_evidence']='official_roster'
                if not out[-1]['from_club'] and out[-1]['current_club']!=r.get('club') and (out[-1]['direction']=='arrival' or out[-1]['report_type']=='pundit_suggestion'):
                    out[-1]['from_club']=out[-1]['current_club']
                    out[-1]['from_club_evidence']='current_club_inferred'
            if r.get('identity_evidence')=='wikipedia_squad_match' and r.get('player_identity'):
                identity=r['player_identity']
                if identity.get('player_id'):
                    out[-1].update(player_id=identity['player_id'],player_identity=identity)
                if identity.get('current_club') and not out[-1].get('player_current_club'):
                    out[-1].update(player_current_club=identity['current_club'],player_metadata_source='wikipedia_squad')
                if identity.get('position') and not out[-1].get('player_position'):
                    out[-1]['player_position']=identity['position']
            if r.get('identity_evidence')=='wikipedia_squad_match' and r.get('player_identity') and not out[-1].get('current_club'):
                identity=r['player_identity']
                out[-1].update(current_club=identity.get('current_club'),current_club_evidence='wikipedia_squad',current_club_sources=[identity.get('source_url')])
                if identity.get('current_club')!=r.get('club') and out[-1]['direction']=='arrival':
                    out[-1]['from_club']=identity.get('current_club')
                    out[-1]['from_club_evidence']='wikipedia_squad'
            membership=description_membership(r,out[-1].get('player_name'))
            if membership and not out[-1].get('current_club'):
                out[-1]['current_club']=membership
                out[-1]['current_club_evidence']='publisher_description'
                if membership!=r.get('club') and (out[-1]['direction']=='arrival' or out[-1]['report_type']=='pundit_suggestion'):
                    out[-1]['from_club']=membership
                    out[-1]['from_club_evidence']='current_club_inferred'
            name=out[-1].get('player_name')
            learned=learned_membership(registry.get(norm(name),{}),r.get('date')) if name and not out[-1].get('current_club') else None
            if learned and not re.search(r'\b(?:loan|recall|joined|signed)\b',norm(r['title']+' '+(r.get('snippet') or ''))):
                out[-1]['current_club']=learned['club']
                out[-1]['current_club_evidence']=learned['status']
                out[-1]['current_club_sources']=learned['sources']
                if learned['club']!=r.get('club') and (out[-1]['direction']=='arrival' or out[-1]['report_type']=='pundit_suggestion'):
                    out[-1]['from_club']=learned['club']
                    out[-1]['from_club_evidence']='current_club_inferred'
            if out[-1].get('player_name') and out[-1].get('current_club') and not out[-1].get('player_current_club'):
                out[-1]['player_current_club']=out[-1]['current_club']
                out[-1]['player_metadata_source']=out[-1].get('current_club_evidence','unknown')
            # Keep card membership separate from report-derived transfer relationships.
            entry=registry.get(norm(name),{}) if name else {}
            identities=entry.get('authoritative_identities',{})
            card=out[-1]
            if entry.get('identity_status')=='verified' and len(identities)==1:
                pid,identity=next(iter(identities.items()))
                if identity.get('source')=='wikidata' and re.fullmatch(r'wikidata:Q[1-9][0-9]*',pid) and identity.get('player_id')==pid and not card.get('player_id'):
                    card.update(player_id=pid,player_identity_status='verified',player_identity_source=identity.get('source_url'))
            official=[]
            for pid,claim in identities.items():
                observed=parse_date(claim.get('observed_at'))
                if claim.get('source')=='official_fpl' and claim.get('player_id')==pid and observed and timedelta(0)<=now-observed<=timedelta(days=7) and norm(name or '') in {norm(n) for n in [claim.get('name','')]+claim.get('aliases',[]) if isinstance(n,str)}:
                    official.append((pid,claim))
            if card.get('player_metadata_source')!='official_fpl' or entry.get('identity_status')!='verified' or len(identities)!=1 or len(official)!=1 or official[0][1].get('current_club')!=card.get('player_current_club'):
                for field in ('player_current_club','player_crest_url','player_position','player_metadata_source'):
                    card.pop(field,None)
                if len(identities)==1 and len(official)==1 and entry.get('identity_status')=='verified' and official[0][1].get('current_club'):
                    card.update(player_current_club=official[0][1]['current_club'],player_metadata_source='official_fpl')
                else:
                    fresh=[]
                    for member,claim in entry.get('wiki_memberships',{}).items():
                        observed=parse_date(claim.get('observed_at'))
                        if observed and timedelta(0)<=now-observed<=timedelta(days=7) and claim.get('source'):
                            fresh.append((member,claim))
                    if len(fresh)==1 and entry.get('identity_status') not in ('quarantined','ambiguous'):
                        member,claim=fresh[0]
                        card.update(player_current_club=clean_club_name(member),player_metadata_source='wikipedia_squad')
                        if claim.get('position') in ('GK','DF','MF','FW'):
                            card['player_position']=claim['position']
            aliases=roster_aliases.get(norm(name or ''),{})
            if (not card.get('player_current_club') and not identities and not entry.get('wiki_memberships')
                    and entry.get('identity_status') not in ('ambiguous','quarantined') and len(aliases)==1):
                pid,claim=next(iter(aliases.items()))
                observed=parse_date(claim.get('observed_at'))
                if (observed and timedelta(0)<=now-observed<=timedelta(days=7)
                        and claim.get('current_club') and card.get('player_id',pid)==pid):
                    card.update(player_current_club=claim['current_club'],player_metadata_source='official_fpl')
                    if claim.get('position'): card['player_position']=claim['position']
            links=linked_squads.get(norm(name or ''),{})
            if (not card.get('player_current_club') and not card.get('player_id') and not aliases
                    and not identities and not entry.get('wiki_memberships') and len(links)==1
                    and entry.get('identity_status') not in ('ambiguous','quarantined')):
                member,claim=next(iter(links.items()))
                observed=parse_date(claim.get('observed_at'))
                if observed and timedelta(0)<=now-observed<=timedelta(days=7):
                    card.update(player_current_club=member,player_metadata_source='wikipedia_squad')
                    if claim.get('position') in ('GK','DF','MF','FW'): card['player_position']=claim['position']
            if card.get('player_current_club'):
                card['player_current_club']=clean_club_name(card['player_current_club'])
                attach_season(card,entry,profiles)
                portrait=verified_portrait(card,entry,now)
                if portrait:card['portrait_id']=portrait
            # A complete route requires a named explicit target and a distinct,
            # attributable current club. Do not use the feed tag as evidence.
            if card.get('report_type') not in ('contract','pundit_suggestion') and card.get('to_clubs'):
                current=card.get('current_club')
                source=card.get('current_club_evidence')
                if not current and card.get('player_metadata_source') in ('official_fpl','wikipedia_squad'):
                    current=card.get('player_current_club')
                    source=card.get('player_metadata_source')
                if current and source in ('official_roster','official_fpl','wikipedia_squad','publisher_description','corroborated_publisher_claim','headline_explicit'):
                    targets=[target for target in card['to_clubs'] if route_club_key(target)!=route_club_key(current)]
                    card['to_clubs']=card['interested_clubs']=targets
                    card['to_club']=targets[0] if len(targets)==1 else None
                    if targets and not card.get('from_club'):
                        card.update(from_club=current,from_club_evidence='current_club_inferred')
                    if targets and card.get('direction')=='unclassified':
                        context=route_club_key(r.get('club'))
                        if context in {route_club_key(target) for target in targets}:
                            card.update(direction='arrival',report_type='reported_interest',direction_evidence=card.get('relationship_evidence'))
                        elif context==route_club_key(current):
                            card.update(direction='departure',report_type='reported_exit',direction_evidence=card.get('relationship_evidence'))
            if r.get('object_targets') and card.get('from_club') and card.get('to_clubs'):
                if ' instead of ' in norm(r['title']):card['resolved_comparison']=True
                extra=second_object(objects,registry,now)
                if extra:card['additional_moves']=extra
            # Preserve a fresh, unambiguous squad position before using a reported role.
            claim=card.get('player_identity') or {}
            if len(official)==1 and len(identities)==1 and entry.get('identity_status')=='verified':
                claim=official[0][1]
            observed=parse_date(claim.get('observed_at'))
            if (not card.get('player_position') and observed and timedelta(0)<=now-observed<=timedelta(days=7)
                    and entry.get('identity_status') not in ('ambiguous','quarantined')
                    and claim.get('source') in ('official_fpl','wikipedia_squad')
                    and claim.get('player_id') and card.get('player_id',claim['player_id'])==claim['player_id']
                    and claim.get('position') in ('GK','DF','MF','FW')
                    and norm(name or '') in {norm(n) for n in [claim.get('name')]+(claim.get('aliases') or []) if isinstance(n,str)}
                    and route_club_key(claim.get('current_club'))==route_club_key(card.get('current_club') or card.get('player_current_club'))):
                card['player_position']=claim['position']
            if not card.get('player_position'):
                position=reported_position(r,card.get('player_name'))
                if position:card.update(player_position=position,position_evidence='reported_role')
            if card.get('current_club'):
                card['current_club']=clean_club_name(card['current_club'])
            if card.get('from_club'):
                card['from_club']=clean_club_name(card['from_club'])
            if r.get('player_evidence'):
                out[-1]['player_evidence']=r['player_evidence']
                if out[-1].get('player'): out[-1]['player_confidence']='article_inferred'
            if out[-1]['report_type']=='pundit_suggestion': out[-1]['evidence_type']='opinion'
            elif r.get('evidence_type') in ('original','corroborated','speculation'): out[-1]['evidence_type']=r['evidence_type']
            elif re.search(r'\b(?:could|might|may|rumou?red)\b',norm(r['title'])): out[-1]['evidence_type']='speculation'
            else: out[-1]['evidence_type']='unverified'
        compiled[club]=out
    link_club_reports(compiled,now)
    for club,out in compiled.items():
        # Leave room for coverage metadata and WordPress's two MiB limit.
        budget=1850000
        kept=[]
        for item in out:
            size=len(json.dumps(item,ensure_ascii=False).encode())+256
            if len(kept)>=1200 or size>budget:break
            kept.append(item)
            budget-=size
        out=kept
        seen={article_key(row['url']) or row['url'] for row in out}
        seen.update(article_key(c['url']) or c['url'] for row in out for c in row.get('matching_copies',[]))
        # Prefer established identities over spelling-dependent story keys.
        known_ids={}
        for item in out:
            if item.get('player_id') and item.get('player_candidate'):
                known_ids.setdefault(norm(item['player_candidate']),set()).add(item['player_id'])
        for item in out:
            name=item.get('player_candidate')
            if not name: continue
            ids=known_ids.get(norm(name),set())
            pid=item.get('player_id')
            if pid:
                item['story_key']=club+'|id:'+str(pid)
            elif len(ids)==1:
                item['story_key']=club+'|id:'+str(next(iter(ids)))
        timelines={}
        for item in out:
            if item.get('story_key'): timelines.setdefault(item['story_key'],[]).append(item)
        for items in timelines.values():
            canonical=items[0]["player_candidate"]
            for item in items:
                item.update(player_candidate=canonical, player=canonical, player_name=canonical)
            # Keep copies visible as evidence, without counting them as corroboration.
            evidence = [r for item in items for r in (item, *item.get('matching_copies', []))]
            first = min(evidence, key=lambda r: (parse_date(r['date']), r['url']))
            publishers = {urlsplit(x['url']).hostname.lower().removeprefix('www.') for x in items}
            for item in items:
                item.update(related_reports=len(items), related_publishers=len(publishers),
                            earliest_detected_source=first['source'], earliest_detected_url=first['url'],
                            earliest_detected_at=parse_date(first['date']).isoformat())
        result[club]={'schema':1,'club':club,'generated_at':datetime.now(timezone.utc).isoformat(),'items':out,'retention_days':7,'report_count':len(out)}
        # Keep well below the WordPress two MiB download ceiling. English
        # records and feed counts retain their original meaning for old clients.
        supplements = []
        if club in originals:
            links={r['url']:r for r in originals[club]}
            selected=sorted(links.values(),key=lambda r:r['date'],reverse=True)[:12]
            if len(json.dumps(result[club],ensure_ascii=False).encode())<1850000:
                result[club]['original_sources']=selected
        budget = 1900000 - len(json.dumps(result[club], ensure_ascii=False).encode())
        for _, item in sorted(international.get(club, []), key=lambda pair:pair[0], reverse=True):
            key = article_key(item['url']) or item['url']
            if key in seen:
                continue
            size = len(json.dumps(item, ensure_ascii=False).encode()) + 2
            if len(supplements) >= 100 or size > budget:
                break
            supplements.append(item)
            seen.add(key)
            budget -= size
        if supplements:
            result[club]['international'] = supplements
        headlines=[]
        titles=set()
        for _,entry in sorted(news.get(club,[]),key=lambda pair:pair[0],reverse=True):
            key=article_key(entry['url']) or entry['url']
            title=' '.join(entry['title'].casefold().split())
            if key in seen or title in titles:continue
            size=len(json.dumps(entry,ensure_ascii=False).encode())+2
            if len(headlines)>=12 or size>budget:break
            headlines.append(entry)
            titles.add(title)
            seen.add(key)
            budget-=size
        if headlines:result[club]['news']=headlines
    # Link only identical articles across club feeds, not merely matching names.
    shared={}
    for club,feed in result.items():
        for item in feed['items']:
            key=article_key(item['url']) or item['url']
            shared.setdefault(key,set()).add(club)
    for club,feed in result.items():
        for item in feed['items']:
            key=article_key(item['url']) or item['url']
            item['related_clubs']=sorted(shared[key]-{club})
    # Older hubs still request the long slug. Keep its nested news identifiers
    # consistent without mutating the canonical Palace snapshot.
    alias='category-premier-league-crystal-palace'
    result[alias]={**result['crystal-palace'], 'club':alias}
    if 'news' in result[alias]:
        result[alias]['news']=[dict(entry,club=alias) for entry in result[alias]['news']]
    for feed in result.values():
        items=feed['items']
        feed['coverage']={'reports':len(items),'named_reports':sum(bool(x.get('player_name')) for x in items),'article_evidence_reports':sum(bool(x.get('player_evidence')) for x in items),'unique_candidate_names':len({norm(x['player_name']) for x in items if x.get('player_name')})}
    return result

def update_registry(rows, path=Path('player-registry.json')):
    """Persistent candidate index, not a verified identity database."""
    registry=json.loads(path.read_text()) if path.exists() else {}
    roster=roster_lookup(registry,datetime.now(timezone.utc))
    for row in rows:
        objects=named_objects(row,roster)
        row=object_subject(row,objects) if objects else summary_subject(row,roster)
        names=row.get('possible_players') or []
        if row.get('kind')!='transfer': continue
        name=player_name(row)
        if not name or off_topic_transfer(row): continue
        key=norm(name)
        entry=registry.setdefault(key,{'aliases':[],'clubs_linked':[],'identity_status':'unverified'})
        entry['candidate_key']=key
        entry['display_name']=name
        entry.setdefault('current_club',None)
        entry['evidence_status']='article_inferred' if row.get('player_evidence')==['structured_article'] or entry.get('evidence_status')=='article_inferred' else 'headline_candidate'
        entry['aliases']=sorted(set(entry['aliases']+[name]))[:20]
        entry['clubs_linked']=sorted(set(entry['clubs_linked']+[row.get('club','')])-{''})[:100]
        # Learn from distinct publisher domains, not duplicate syndicated URLs.
        evidence=entry.setdefault('article_sources',{})
        if row.get('player_evidence')==['structured_article']:
            host=(urlsplit(row.get('url','')).hostname or '').removeprefix('www.')
            if host and (host in evidence or len(evidence)<50):
                evidence[host]=row.get('url','')
        entry['learning_status']='corroborated' if len(evidence)>=2 else 'provisional'
        identity=row.get('player_identity')
        if identity and (row.get('player_evidence')==['official_roster_article'] or row.get('identity_evidence')=='official_roster_name_match') and identity.get('source')=='official_fpl' and identity.get('player_id') and norm(name) in {norm(n) for n in [identity.get('name','')]+identity.get('aliases',[]) if isinstance(n,str)}:
            identities=entry.setdefault('authoritative_identities',{})
            identities[identity['player_id']]=identity
            if len(identities)==1:
                entry['current_club']=identity.get('current_club')
                entry['membership_source']='official_fpl'
                entry['membership_observed_at']=identity.get('observed_at')
                entry['aliases']=sorted(set(entry['aliases']+identity.get('aliases',[])))[:20]
        if re.search(r'\b(?:on loan|loan return|recall(?:ed)?|has joined|signs for|has signed|completes (?:a |his )?move)\b',norm(row['title']+' '+(row.get('snippet') or ''))):
            entry['membership_reset']=max(entry.get('membership_reset',''),row.get('date',''))
            membership=None
        else:
            membership=description_membership(row,name) if row.get('snippet_type')=='publisher_description' else None
        if membership:
            claims=entry.setdefault('membership_claims',{})
            host=(urlsplit(row.get('url','')).hostname or '').removeprefix('www.')
            if host:
                previous=claims.get(host,{})
                if row.get('date','')>=previous.get('date',''):
                    claims[host]=dict(club=membership,date=row.get('date',''),url=row.get('url',''),evidence='publisher_description',excerpt_key=roster_key(row.get('snippet',''))[:110])
        entry['last_report']=max(entry.get('last_report',''),row.get('date',''))
    if path == Path('player-registry.json'):
        # Import the entire cached official roster, not just players in news reports.
        cache_path=Path('article-cache.json')
        if cache_path.exists():
            roster=json.loads(cache_path.read_text()).get('__official_roster__',{})
            checked=roster.get('checked',0)
            import time
            if 0 <= time.time()-checked <= 86400:
                for identity in roster.get('players',[]):
                    name=identity.get('name','')
                    if not name or not identity.get('player_id') or identity.get('source')!='official_fpl': continue
                    key=norm(name)
                    entry=registry.setdefault(key,{'aliases':[],'clubs_linked':[],'identity_status':'unverified','display_name':name,'candidate_key':key})
                    identities=entry.setdefault('authoritative_identities',{})
                    identities[identity['player_id']]=identity
                    entry['aliases']=sorted(set(entry.get('aliases',[])+[name]+identity.get('aliases',[])))[:20]
                    if len(identities)==1:
                        entry.update(current_club=identity.get('current_club'),membership_source='official_fpl',membership_observed_at=identity.get('observed_at'),identity_status='verified')
                    else:
                        entry.update(current_club=None,identity_status='ambiguous')
        for names in SEED_PLAYERS:
            name=names[0]
            key=norm(name)
            entry=registry.setdefault(key,{'aliases':[],'clubs_linked':[],'identity_status':'unverified','display_name':name,'candidate_key':key,'current_club':None})
            entry['aliases']=sorted(set(entry.get('aliases',[])+names))[:20]
            entry['curated_seed']=True
    if path == Path('player-registry.json') and Path('wiki-roster.json').exists():
        for squad in json.loads(Path('wiki-roster.json').read_text()).values():
            observed=parse_date(squad.get('observed_at'))
            if not observed or datetime.now(timezone.utc)-observed>timedelta(days=7): continue
            for name in squad.get('players',[]):
                key=norm(name)
                entry=registry.setdefault(key,{'aliases':[name],'clubs_linked':[],'identity_status':'unverified','display_name':name,'candidate_key':key})
                claims=entry.setdefault('wiki_memberships',{})
                claims[squad['club']]=dict(source=squad['source'],observed_at=squad['observed_at'])
                evidence=squad.get('player_sources',{}).get(name,{})
                if isinstance(evidence,dict):
                    url=evidence.get('source_url','')
                    if isinstance(url,str) and url.startswith('https://en.wikipedia.org/wiki/') and '#' not in url:
                        claims[squad['club']]['player_source_url']=url
                        if evidence.get('position') in ('GK','DF','MF','FW'):
                            claims[squad['club']]['position']=evidence['position']
                if not entry.get('authoritative_identities'):
                    entry['current_club']=squad['club'] if len(claims)==1 else None
                    entry['membership_source']='wikipedia_squad'
    if path == Path('player-registry.json') and Path('wikidata-identities.json').exists():
        from urllib.parse import unquote
        resolved=json.loads(Path('wikidata-identities.json').read_text())
        for key,entry in registry.items():
            entry.pop('portrait_claim',None)
            if entry.get('identity_status') in ('quarantined','ambiguous') or invalid_identity(entry.get('display_name','')): continue
            matches={}
            for club,claim in entry.get('wiki_memberships',{}).items():
                observed=parse_date(claim.get('observed_at'))
                if not observed or not timedelta(0)<=datetime.now(timezone.utc)-observed<=timedelta(days=7): continue
                url=claim.get('player_source_url','')
                if not url.startswith('https://en.wikipedia.org/wiki/'): continue
                title=unquote(url.split('/wiki/',1)[1]).replace('_',' ')
                identity=resolved.get(title,{})
                qid=identity.get('qid','')
                if not re.fullmatch(r'Q[1-9][0-9]*',qid): continue
                if key not in {norm(n) for n in [identity.get('name','')]+identity.get('aliases',[]) if isinstance(n,str)}: continue
                matches.setdefault(qid,[]).append((club,claim,identity))
            if len(matches)!=1: continue
            qid,claims=next(iter(matches.items()))
            club,claim,identity=claims[0]
            pid='wikidata:'+qid
            if entry.get('authoritative_identities'):
                if len(entry['authoritative_identities'])==1 and len(claims)==1 and len(entry['wiki_memberships'])==1:
                    entry['portrait_claim']={'id':pid,'club':club,'date':claim['observed_at']}
                continue
            entry['authoritative_identities']={pid:dict(identity,player_id=pid,source='wikidata',observed_at=claim['observed_at'])}
            entry['identity_status']='verified'
            entry['current_club']=club if len({x[0] for x in claims})==1 else None
            entry['membership_source']='wikipedia_squad'
    for entry in registry.values():
        # Reject article-derived identities whose names do not match the registry key.
        identities=entry.get('authoritative_identities',{})
        if identities:
            key=entry.get('candidate_key') or norm(entry.get('display_name',''))
            valid={pid: identity for pid,identity in identities.items()
                   if (identity.get('source')=='official_fpl' or (identity.get('source')=='wikidata' and re.fullmatch(r'wikidata:Q[1-9][0-9]*',pid) and identity.get('qid')==pid.split(':',1)[1])) and pid==identity.get('player_id')
                   and key in {norm(n) for n in [identity.get('name','')]+identity.get('aliases',[]) if isinstance(n,str)}}
            if valid != identities:
                entry['authoritative_identities']=valid
                entry.update(identity_status='ambiguous' if len(valid)>1 else 'unverified',current_club=None)
                if entry.get('membership_source')=='official_fpl':
                    entry.pop('membership_source',None)
                    entry.pop('membership_observed_at',None)
        # Expire old squad claims without overriding authoritative identities.
        claims=entry.get('wiki_memberships')
        if isinstance(claims,dict):
            now=datetime.now(timezone.utc)
            fresh={}
            for club,claim in claims.items():
                observed=parse_date(claim.get('observed_at'))
                if observed and timedelta(0)<=now-observed<=timedelta(days=7):
                    fresh[club]=claim
            entry['wiki_memberships']=fresh
            if not entry.get('authoritative_identities') and entry.get('membership_source')=='wikipedia_squad':
                entry['current_club']=next(iter(fresh)) if len(fresh)==1 else None
        reason=invalid_identity(entry.get('display_name',''))
        if reason:
            entry.update(identity_status='quarantined',quarantine_reason=reason,learning_status='quarantined')
    # Limit public feeds separately. Quiet players must retain their aliases and evidence.
    registry=dict(sorted(registry.items(),key=lambda x:(bool(x[1].get('authoritative_identities') or x[1].get('curated_seed')),x[1].get('last_report','')),reverse=True))
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(registry,ensure_ascii=False,indent=2))
    tmp.replace(path)

def archive_subject(row, registry):
    """Repair conflicting article metadata in the public index without rewriting history."""
    old=row.get('player_identity') or {}
    if not old.get('name') or not row.get('snippet'):return row
    if (row.get('language') or '').lower() not in ('en','english','en-gb','en-us'):return row
    if row.get('snippet_type')!='publisher_description':return row
    name=seed_player(row)
    if not name or norm(name)==norm(row.get('author') or ''):return row
    aliases=[old['name']]+(old.get('aliases') or [])
    if any(roster_key(name)==roster_key(a) for a in aliases if isinstance(a,str)):return row
    # Require the same full name in both publisher fields. Never replace
    # an explicit headline subject on the strength of a secondary reference.
    if roster_key(old['name']) in roster_key(row.get('title','')):return row
    key=' '+roster_key(name)+' '
    path=unquote(urlsplit(row['url']).path)
    if not all(key in ' '+roster_key(v)+' ' for v in (path,row['snippet'])):return row
    corrected={k:v for k,v in row.items() if k not in (
        'player_identity','identity_evidence','player_evidence','article_direction','article_report_type','story_key')}
    corrected['possible_players']=[name]
    entry=registry.get(norm(name),{})
    identities=entry.get('authoritative_identities',{})
    if entry.get('identity_status')=='verified' and len(identities)==1:
        pid,claim=next(iter(identities.items()))
        if (claim.get('source')=='official_fpl' and claim.get('player_id')==pid
                and norm(claim.get('name') or '')==norm(name)):
            corrected.update(player_identity=claim,identity_evidence='official_roster_name_match')
            return corrected
    return row


def archive_events(row, name):
    """Match only the named subject in a headline or its publisher description."""
    from move_history import parse_event, UNCERTAIN
    if (row.get('report_type') in ('contract','pundit_suggestion')
            or row.get('evidence_type')=='opinion' or len(row.get('possible_players') or [])>1):
        return []
    title=norm(row.get('title') or '')
    if ROUTE_OPINION.search(title) or UNCERTAIN.search(title.rstrip('?')) or re.search(r'\b(?:contract:|previously|recalls? signing|how .+ signed)\s*',title):
        return []
    lines=[(title,'headline')]
    if row.get('snippet_type')=='publisher_description' and not ROUTE_NEGATIVE.search(title):
        lines.extend((norm(line),'description') for line in re.split(r'(?<=[.!?])\s+',row.get('snippet') or '')[:3])
    aliases=[a for a in route_player_aliases(row,name) if a and len(a.split())>1]
    if not aliases:
        return []
    player=r'(?<!\w)(?:'+'|'.join(map(re.escape,aliases))+r')(?!\w)'
    for line,source in lines:
        if ('@' in line or '#' in line or not re.search(player,line) or UNCERTAIN.search(line)
                or ROUTE_OPINION.search(line) or len(line)>500):
            continue
        teams={}
        def token(match):
            club=route_canonical(match.group())
            if not club:return match.group()
            key='@'+str(len(teams))
            teams[key]=club
            return key
        masked=ROUTE_MATCHER.sub(token,re.sub(player,'#player#',line))
        if not teams:continue
        if re.search(r"#player#(?:'s)? (?:replacement|alternative|upgrade|successor|team.mate|teammate|brother|sister|father|son|agent|lookalike)\b",masked):
            continue
        event=parse_event(masked,teams)
        if '?' in title and source=='description':
            # A question cannot establish a deal. Only retain an explicit link.
            if event and event['stage'] in ('Interest','Reported link'):
                return [dict(event,evidence=source)]
            continue
        if event:
            # Descriptions often open with background on a player's previous move.
            if source=='description' and event['stage']=='Signing reported':
                continue
            return [dict(event,evidence=source)]
        if ROUTE_NEGATIVE.search(line) or re.search(r'\b(?:reject|rejected|failed|withdrawn|collapsed|broken down|stalled|bid|offer|agree|agreed|talks|negotiations|signed|signs|joins)\b',line):
            continue
        clause=dict(row,title=line,snippet='')
        pair=named_move(clause,name)
        if pair:
            return [dict(origin=pair[0],club=pair[1],stage='Reported link',evidence=source)]
        targets=explicit_named_targets(clause,name)
        if targets:
            return [dict(club=club,stage='Interest',evidence=source) for club in sorted(targets)]
    return []


def publish_history_indexes(rows, dest=Path('archive-index'), registry=None):
    """Preserve provisional archive keys and publish verified identity aliases."""
    registry=registry or {}
    import hashlib
    from history import atomic_write
    from translate import archive_translation
    cache_path=Path('translation-cache.json')
    translations=json.loads(cache_path.read_text()) if cache_path.exists() else {}
    groups={}
    linked={}
    group_names={}
    fpl={}
    roster=roster_lookup(registry,datetime.now(timezone.utc))
    fpl_seen=set()
    name_seen=set()
    seen=set()
    for row in sorted(rows,key=lambda r:r.get('date',''),reverse=True):
        if row.get('kind')!='transfer': continue
        row=normalize_publisher(row)
        key=article_key(row.get('url',''))
        club=slug(row.get('club',''))
        if not key or not club or (club,key) in seen: continue
        row=dict(row)
        for text_field in ('title','title_en','snippet','author'):
            if isinstance(row.get(text_field),str):
                row[text_field]=' '.join(html.unescape(row[text_field]).split())
        if off_topic_transfer(row):continue
        seen.add((club,key))
        archive_translation(row,translations)
        row=summary_subject(archive_subject(row,registry),roster)
        row['direction'],row['report_type']=classify(row)
        row['players']=player_links(row,registry)
        groups.setdefault(('clubs',club),[]).append(row)
        if len(row.get('possible_players') or [])>1 and not row.get('player_identity'):
            for player in row['players']:
                pid=player['id']
                linked.setdefault(pid,set()).add(club)
                if (pid,key) not in name_seen:
                    name_seen.add((pid,key))
                    groups.setdefault(('players',pid),[]).append(row)
                    group_names.setdefault(pid,player['name'])
        names=row.get('possible_players') or []
        ev=tuple(row.get('player_evidence') or ())
        iev=row.get('identity_evidence')
        trusted_ev=ev in {('squad_description',),('structured_article',),('official_roster_article',),('learned_registry_article',)} or iev in ('official_roster_name_match','wikipedia_squad_match')
        identity_name=(row.get('player_identity') or {}).get('name') if iev in ('official_roster_name_match','wikipedia_squad_match') else None
        candidate=identity_name.strip() if isinstance(identity_name,str) and identity_name.strip() else (names[0].strip() if len(names)==1 and isinstance(names[0],str) else '')
        identity=row.get('player_identity') or {}
        code=identity.get('player_code')
        if (identity.get('source')=='official_fpl' and type(code) is int and code>0
                and re.fullmatch(r'fpl:20[0-9]{2}-[0-9]{2}:[1-9][0-9]*',identity.get('player_id') or '')
                and identity.get('name') and norm(identity['name'])!=norm(row.get('author') or '')
                and not invalid_identity(identity['name']) and not unrelated_clause(row,identity['name'])
                ):
            archive_key=hashlib.sha256(f'fpl-code:{code}'.encode()).hexdigest()[:24]
            linked.setdefault(archive_key,set()).add(club)
            if (code,key) not in fpl_seen:
                fpl_seen.add((code,key))
                fpl[archive_key]=code
                groups.setdefault(('players',archive_key),[]).append(row)
                group_names.setdefault(archive_key,identity['name'])
        if trusted_ev and candidate and not unrelated_clause(row,candidate):
            name=norm(candidate)
            author_key=norm(row.get('author') or '')
            if name and (not author_key or name!=author_key) and not invalid_identity(candidate) and len((registry or {}).get(name,{}).get('authoritative_identities',{}))<=1 and (registry or {}).get(name,{}).get('identity_status') not in ('ambiguous','quarantined'):
                pid=hashlib.sha256(name.encode()).hexdigest()[:24]
                linked.setdefault(pid,set()).add(club)
                if (pid,key) in name_seen:continue
                name_seen.add((pid,key))
                groups.setdefault(('players',pid),[]).append(row)
                group_names.setdefault(pid,candidate)
    indexes={'clubs':{},'players':{}}
    for (kind,key),items in groups.items():
        folder=dest/kind/key
        folder.mkdir(parents=True,exist_ok=True)
        pages=[]
        extra={}
        if kind=='players':
            from move_history import write_moves
            moves=write_moves(folder,items,group_names[key],archive_events,slug)
            if moves:
                extra['moves']=moves
        for i in range(0,len(items),100):
            filename=f'{i//100+1}.json'
            atomic_write(folder/filename,json.dumps({'schema':1,'items':items[i:i+100],**extra},ensure_ascii=False).encode())
            pages.append(filename)
        info={'reports':len(items),'pages':pages,'latest':items[0].get('date'),'earliest':items[-1].get('date')}
        if kind=='players':
            info.update(name=group_names[key],identity_status='unverified')
            info['linked_clubs']=sorted(linked.get(key,set())-{'','other-clubs'})
            originals=[item for item in items if (item.get('language') or '').lower() in ('english','en','en-gb','en-us')]
            info['english_reports']=len(originals)
            info['english_domains']=len({urlsplit(item['url']).hostname.lower().removeprefix('www.') for item in originals if urlsplit(item['url']).hostname})
            info['publishers']=len({item.get('publisher_domain') or item.get('source') for item in items if item.get('publisher_domain') or item.get('source')})
        atomic_write(folder/'index.json',json.dumps(info,ensure_ascii=False).encode())
        indexes[kind][key]=info
    aliases={}
    for key,info in indexes['players'].items():
        if key in fpl:
            code=fpl[key]
            indexes.setdefault('fpl_codes',{})[str(code)]=key
            latest=groups['players',key][0]['player_identity']
            info['fpl_code']=code
            # Reuse the feed's verified club + identity bridge, never a name-only photo.
            entry=registry.get(norm(info['name']),{})
            if latest.get('current_club') and latest.get('player_code')==code:
                card=dict(player_metadata_source='official_fpl',player_id=latest.get('player_id'),
                          player_current_club=latest['current_club'])
                portrait=verified_portrait(card,entry,datetime.now(timezone.utc))
                if portrait:info['portrait_id']=portrait
            info['squad']={'club':latest.get('current_club'),'position':latest.get('position'),
                           'observed':latest.get('observed_at'),'source':'FPL'}
            continue
        entry=registry.get(norm(info['name']),{})
        identities=entry.get('authoritative_identities',{})
        if entry.get('identity_status')!='verified' or len(identities)!=1: continue
        pid,identity=next(iter(identities.items()))
        if identity.get('source')!='wikidata' or not re.fullmatch(r'wikidata:Q[1-9][0-9]*',pid) or identity.get('player_id')!=pid: continue
        claims=entry.get('wiki_memberships',{})
        if len(claims)==1:
            club,claim=next(iter(claims.items()))
            observed=parse_date(claim.get('observed_at'))
            if observed and timedelta(0)<=datetime.now(timezone.utc)-observed<=timedelta(days=7):
                info['squad']={'club':club,'position':claim.get('position'),'observed':claim['observed_at']}
        aliases.setdefault(pid,[]).append(key)
    indexes['verified_player_aliases']={pid:sorted(keys) for pid,keys in aliases.items()}
    dest.mkdir(parents=True,exist_ok=True)
    atomic_write(dest/'index.json',json.dumps(indexes,ensure_ascii=False).encode())

def link_profiles(feeds,archive,now):
    """Keep the original feed ID. Resolve a separate link only with matching evidence."""
    links={}
    for pid,keys in archive['verified_player_aliases'].items():
        if len(keys)!=1:
            continue
        info=archive['players'][keys[0]]
        claim=info.get('squad') or {}
        at=parse_date(claim.get('observed'))
        if claim.get('club') and at and timedelta(0)<=now-at<=timedelta(days=7):
            links.setdefault((norm(info['name']),norm(claim['club'])),set()).add(pid)
    for feed in feeds.values():
        for row in feed['items']:
            identity=row.get('player_identity') or {}
            if not row.get('player_id') or identity.get('player_id')!=row['player_id']:
                continue
            if norm(identity.get('name') or '')!=norm(row.get('player_name') or ''):
                continue
            code=identity.get('player_code')
            if identity.get('source')=='official_fpl' and type(code) is int and str(code) in archive.get('fpl_codes',{}):
                row['archive_profile']='fpl-code:'+str(code)
            elif identity.get('source')=='wikipedia_squad' and row['player_id'].startswith('wiki:'):
                targets=links.get((norm(identity['name']),norm(identity.get('current_club') or '')),set())
                if len(targets)==1:
                    row['archive_profile']=next(iter(targets))

def main():
    data=json.loads(Path('data.json').read_text())
    live_snapshot = data.copy()
    historical,_=read_archive(Path('history'))
    data['items']=data['items']+historical
    update_registry(data['items'])
    registry=json.loads(Path('player-registry.json').read_text())
    collected=parse_date(data.get('updated'))
    now=datetime.now(timezone.utc)
    if not collected or collected>now+timedelta(minutes=5) or collected<now-timedelta(days=1):
        raise ValueError('RSS snapshot missing, stale or in the future')
    # Keep body-derived evidence ephemeral and out of the permanent archive.
    links={}
    cache_path=Path('article-cache.json')
    if cache_path.exists():
        links={url:record for url,record in json.loads(cache_path.read_text()).items()
               if isinstance(record,dict) and record.get('article_targets')
               and 0 <= now.timestamp()-record.get('checked',0) <= 7*86400}
    # Both builds read the same frozen inputs and write to independent directories.
    from concurrent.futures import ProcessPoolExecutor
    from time import monotonic
    started=monotonic()
    with ProcessPoolExecutor(max_workers=1) as pool:
        archive_job=pool.submit(publish_history_indexes,data['items'],registry=registry)
        feeds=build(data,registry,article_links=links)
        print('Live club build seconds',round(monotonic()-started,1))
        archive_job.result()
    print('Combined build seconds',round(monotonic()-started,1))
    if not feeds: raise ValueError('No valid club feeds')
    dest=Path('clubs'); dest.mkdir(exist_ok=True)
    from transfer_ledger import publish
    publish(dest/'verified')
    from transfer_observations import capture
    now=datetime.now(timezone.utc)
    observations=capture(feeds,route_hubs,now)
    from transfer_research import attach
    archive=json.loads(Path("archive-index/index.json").read_text())
    aliases=archive["verified_player_aliases"]
    link_profiles(feeds,archive,now)
    reviews=json.loads(Path("transfer-reviews.json").read_text())
    attach(feeds,registry,observations,reviews,now,
           lambda c: FEED_BY_CLUB.get(route_club_key(c),slug(c)),
           {pid for pid,keys in aliases.items() if len(keys)==1})
    for club,feed in feeds.items():
        # Translation and enrichment runs must not renew old article collections.
        feed['built_at']=feed['generated_at']
        feed['generated_at']=collected.isoformat()
        feed['source_health']=data.get('source_health',{})
        p=dest/(club+'.json'); tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(feed,ensure_ascii=False)); tmp.replace(p)
    for p in dest.glob('*.json'):
        if p.stem not in feeds: p.unlink()
    # Write edition.json after removing obsolete club feeds. Exclude archive rows.
    from freshness import report
    report(live_snapshot, collected)
if __name__=='__main__': main()
