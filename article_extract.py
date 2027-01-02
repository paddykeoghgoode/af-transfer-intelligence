"""Conservative article metadata extraction; no network access in parser."""
from html.parser import HTMLParser
import re
import json
import unicodedata

def normalise(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold()) if not unicodedata.combining(c))

class ArticleParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[]
        self.names=[]
        self.headings=[]
        self.metadata=[]
        self.descriptions=[]
        self.authors=[]
        self.paragraphs=[]
        self.articles=[]
        self.ld=None
        self.people={}

    def structured_metadata(self):
        # Only one identifiable publisher article, never an ItemList of related stories.
        if len(self.articles)!=1:
            return
        article=self.articles[0]
        for field in ('headline','description'):
            value=article.get(field)
            if not isinstance(value,str) or not value.strip() or re.search(r'[<>]|https?://',value):
                continue
            value=' '.join(value.split())[:600]
            self.metadata.append(value)
            if field=='description':
                self.descriptions.append(value)
        authors=article.get('author',[])
        for author in (authors if isinstance(authors,list) else [authors]):
            if isinstance(author,dict) and isinstance(author.get('@id'),str):
                author=self.people.get(author['@id'],author)
            if isinstance(author,dict) and author.get('@type')=='Person' and isinstance(author.get('name'),str):
                self.authors.append(author['name'])

    def parse_ld(self):
        try:
            doc=json.loads(''.join(self.ld))
        except (ValueError, RecursionError):
            return
        for root in (doc if isinstance(doc,list) else [doc]):
            if not isinstance(root,dict):
                continue
            graph=root.get('@graph')
            for node in [root]+(graph if isinstance(graph,list) else []):
                if not isinstance(node,dict):
                    continue
                types=node.get('@type')
                if types=='Person' and isinstance(node.get('@id'),str) and node['@id']:
                    self.people[node['@id']]=node
                if any(t in ('NewsArticle','Article','ReportageNewsArticle','SportsArticle')
                       for t in (types if isinstance(types,list) else [types])):
                    self.articles.append(node)

    def handle_starttag(self, tag, attrs):
        a={key: value or '' for key,value in attrs}  # Bare HTML attributes have a None value.
        hidden=any(frame[5] for frame in self.stack)
        if not hidden and tag=='script' and a.get('type','').lower().split(';')[0].strip()=='application/ld+json':
            self.ld=[]
        if tag=='meta' and not hidden:
            if a.get('name')=='author' or a.get('property')=='article:author': self.authors.append(a.get('content',''))
            if a.get('property')=='og:description' or a.get('name')=='description': self.descriptions.append(a.get('content',''))
            if a.get('property') in ('og:title','og:description') or a.get('name')=='description':
                self.metadata.append(a.get('content',''))
        if tag in ('meta','link','img','br','hr','input','source','wbr','area','base','embed','param','track','col'):
            return
        person='schema.org/Person' in a.get('itemtype','') or any(x[1] for x in self.stack)
        cls=(a.get('class','')+' '+a.get('id','')).lower().replace('_','-')
        is_author=(a.get('itemprop')=='author' or a.get('rel')=='author' or bool(re.search(r'\b(?:author|byline)\b',cls)) or any(len(x)>4 and x[4] for x in self.stack))
        capture='author_name' if is_author and a.get('itemprop')=='name' else 'person' if person and not is_author and a.get('itemprop')=='name' else 'profile' if tag=='a' and not is_author and re.search(r'/profile/[^/]+',a.get('href','')) else 'heading' if tag in ('h1','h2','title') else 'paragraph' if tag=='p' and any(x[0]=='article' or x[6] for x in self.stack) else ''
        if ((tag=='article' and any(x[0]=='article' for x in self.stack)) or tag in ('aside','footer','nav','script','style','template','noscript') or 'hidden' in a
                or a.get('aria-hidden')=='true' or hidden
                or re.search(r'\b(?:related|recommended|read-more|newsletter|comments?|sidebar|advertisement|author-bio|author-box|bio|recirculation|more-stories|also-read|promoted|social-share|suggested|outbrain|taboola|sponsored|trending)\b',cls)):
            self.stack.append([tag,False,'',[],False,True,False])
            return
        if capture=='paragraph' and is_author:
            capture=''
        self.stack.append([tag,person,capture,[],is_author,False,a.get('itemprop')=='articleBody' or bool(re.search(r'\b(?:article-body|article-content|entry-content|post-content|story-body)\b',cls))])
    def handle_data(self,data):
        if self.ld is not None:
            self.ld.append(data)
        if self.stack and self.stack[-1][5]:
            return
        for frame in self.stack:
            if frame[2]: frame[3].append(data)
    def handle_endtag(self,tag):
        if tag=='script' and self.ld is not None:
            self.parse_ld()
            self.ld=None
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                frames=self.stack[i:]
                del self.stack[i:]
                for _,_,kind,parts,*_ in frames:
                    value=' '.join(''.join(parts).split())
                    if kind=='paragraph' and len(value.split())>=4: self.paragraphs.append(value[:1500])
                    if kind=='heading' and value: self.headings.append(value[:500])
                    if kind=='author_name' and value: self.authors.append(value[:160])
                    if kind in ('person','profile') and re.fullmatch(r"[^\W\d_]+(?:[-'’ ][^\W\d_]+){0,4}",value):
                        self.names.append((value,kind))
                break

def family_reference(key, text):
    person=re.escape(normalise(key))
    kin=r'(?:brother|sister|son|daughter|cousin|father|mother|herman[oa]|hij[oa]|prim[oa]|padre|frere|soeur|fils|fille|pere|fratello|sorella|figli[oa]|irmao|irma|filh[oa]|pai|bruder|schwester|sohn|vater)'
    return bool(re.search(rf"\b{kin} (?:of |de |di |do |da |von |d['’]){person}\b|\b{person}(?:['’]s|s) (?:younger |older |little )?{kin}\b",normalise(text)))

def extract(html, roster=(), learned=(), extra_authors=(), resolve_targets=None, resolve_intro=None):
    parser=ArticleParser()
    parser.feed(html[:1000000])
    parser.structured_metadata()
    candidates={}
    for name,kind in parser.names:
        if ' ' not in name and normalise(name) not in {'ederson','antony','rayan','endrick','rodrygo','savinho','alisson','raphinha','casemiro','estevao','evanilson'}: continue
        entry=candidates.setdefault(normalise(name),{'name':name,'evidence':[]})
        if kind not in entry['evidence']: entry['evidence'].append(kind)
    context=' '.join(parser.headings[:2]+parser.metadata)
    authors={normalise(a) for a in list(parser.authors)+list(extra_authors) if isinstance(a,str) and a.strip()}
    candidates={k:v for k,v in candidates.items() if k not in authors}
    snippet=next((' '.join(d.split()) for d in parser.descriptions if len(d.split())>=8),'')
    snippet=' '.join(snippet.split()[:25])
    # Read a bounded article window for identification only. Keep snippets short.
    paragraphs=parser.paragraphs[:16]
    family=normalise(' '.join([context]+paragraphs))
    def relative(key):
        return family_reference(key,family)
    candidates={k:v for k,v in candidates.items() if not relative(k)}
    matched=[v for k,v in candidates.items() if re.search(r'\b'+re.escape(k)+r'\b',normalise(context))]
    if not matched:
        intro=normalise(' '.join(paragraphs))
        matched=[v for k,v in candidates.items() if re.search(r'\b'+re.escape(k)+r'\b',intro)]
    # Explicit positional descriptions in the introduction identify the footballer,
    # not the pundit or coach quoted in the headline.
    intro=' . '.join(paragraphs+parser.descriptions[:2])
    role_names=re.findall(r"\b(?i:defender|midfielder|striker|winger|goalkeeper|forward|centre[- ]back|full[- ]back|(?:left|right|wing)[- ]back|delantero|defensa|centrocampista|portero|attaquant|milieu de terrain|défenseur|gardien|attaccante|difensore|centrocampista|portiere|atacante|zagueiro|goleiro|stürmer|verteidiger|torwart)\s+([A-ZÀ-ÖØ-Þ][^\W\d_]+(?:[-’'][^\W\d_]+)*(?:\s+[A-ZÀ-ÖØ-Þ][^\W\d_]+(?:[-’'][^\W\d_]+)*){1,3})",intro)
    role_names=list({normalise(n):n for n in role_names if normalise(n) not in authors and not relative(normalise(n))}.values())
    role_player=role_names[0] if len(role_names)==1 else None
    if role_player and not matched:
        matched=[{'name':role_player}]
    identity=None
    hits={}
    if not matched:
        intro=normalise(' '.join(parser.headings[:2]+parser.metadata+paragraphs))
        hits={}
        for record in roster:
            for alias in record.get('aliases',[]):
                key=normalise(alias)
                if len(key.split())<2 or key in authors: continue
                if re.search(r'\b'+re.escape(key)+r'\b',intro) and not relative(key):
                    hits[record['player_id']]=record
        if len(hits)==1:
            identity=next(iter(hits.values()))
            matched=[{'name':identity['name']}]
    learned_player=None
    if not matched and len(hits)<=1:
        intro=normalise(' '.join(parser.headings[:2]+parser.metadata+paragraphs))
        hits={}
        for record in learned:
            name=record.get('display_name','')
            key=normalise(name)
            if len(key.split())<2 or key in authors: continue
            for alias in set([name]+record.get('aliases',[])):
                alias_key=normalise(alias)
                if len(alias_key.split())<2 or alias_key in authors: continue
                if re.search(r'\b'+re.escape(alias_key)+r'\b',intro) and not relative(alias_key):
                    hits[record.get('candidate_key') or key]=name
        if len(hits)==1:
            learned_player=next(iter(hits.values()))
            matched=[{'name':learned_player}]
    if len(role_names)>1 or len(hits)>1:
        matched=[]
        role_player=learned_player=identity=None
    # Only propagate a single explicit personal byline, never contact data or profile URLs.
    names={' '.join(a.split()) for a in parser.authors if re.fullmatch(r"[A-ZÀ-Þ][^\W\d_’']*(?:[’'.-][^\W\d_]+)*(?: [A-ZÀ-Þ][^\W\d_]*(?:[’'.-][^\W\d_]+)*){1,3}",a.strip())}
    byline=next(iter(names)) if len(names)==1 else ''
    if re.search(r'\b(team|desk|staff|editor|news|sport|football|transfers|media|admin|by)\b',byline,re.I):
        byline=''
    # Derive club names in memory. Never return article paragraphs.
    player=matched[0]['name'] if len(matched)==1 else None
    targets=resolve_targets(player,paragraphs[:6]) if player and resolve_targets else []
    if resolve_intro and not targets and paragraphs:
        # A unique target in the opening paragraphs can disambiguate a URL.
        # The URL alone never creates a player or a destination.
        lead=resolve_intro(paragraphs[:3])
        if lead:
            subject,clubs=lead
            key=normalise(subject)
            if (key not in authors and not relative(key)
                    and (not player or normalise(player)==key or (not identity and not matched[0].get('evidence')))):
                if not player or normalise(player)!=key:
                    identity=role_player=None
                    learned_player=subject
                player=subject
                matched=[{'name':subject}]
                targets=clubs
    return {'article_targets':targets,'byline':byline,'matched_players':[v['name'] for v in matched],'learned_player':learned_player,'role_player':role_player,'identity':identity,'candidates':list(candidates.values()),'player':player,'headings':parser.headings[:8],'snippet':snippet}
