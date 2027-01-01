"""Read-only RSS checks. Never publish or overwrite an edition."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
import json

from collect import (CLUB_DESKS, NOW, article_key, date, excluded, fetch, retain_reports, off_topic_transfer, is_transfer)
from source_recovery import ALTERNATIVES, RETIRED

COVENTRY = (
    'https://www.coventrytelegraph.net/all-about/coventry-city-fc?service=rss',
    'https://feeds.bbci.co.uk/sport/football/teams/coventry-city/rss.xml',
    'https://www.theguardian.com/football/coventry/rss',
)


def check(desk):
    label,url,club=desk
    rows,status=fetch((label,'English',url))
    reports={r['url'] for r in rows if r['kind']=='transfer'}
    domains={urlsplit(r['url']).hostname for r in rows}
    return url,status['status'],status['freshness'],len({r['url'] for r in rows}),len(reports),len(domains)


def coverage_gain(desk, existing):
    # Count only genuine transfer signals outside the tag or section URL.
    label,url,club=desk
    rows,state=fetch((label,'English',url))
    reports={article_key(row['url']) for row in rows
             if row['kind']=='transfer' and is_transfer(row['title'])
             and (not club or row['club']==club) and not off_topic_transfer(row)}
    reports.discard('')
    reports.discard(None)
    return url,state['status'],state['freshness'],'relevant',len(reports),'additional',len(reports-existing)


def trace(snapshot, batches):
    """Replay actual reader selection, including the 3,500-row cap, in memory."""
    from club_snapshots import build
    from datetime import timedelta
    from transfer_ledger import ledger
    rows = []
    for row in snapshot['items'] + batches:
        at = date(row['date'])
        if (at and NOW-timedelta(days=3) <= at <= NOW+timedelta(minutes=10)
                and not excluded(row['title'],row['url'])
                and not excluded(row.get('title_en',''),row['url'])):
            rows.append(row)
    retained = retain_reports(rows)
    clubs = build(dict(items=retained, player_metadata=snapshot.get('player_metadata', {})))
    live = {article_key(r['url']) for r in batches if r['kind']=='transfer' and r['club']=='Coventry City'}
    club = clubs['coventry-city']['items']
    hits = [r for r in club if article_key(r['url']) in live]
    print('Coventry trace: distinct collected',len(live),'matched in Club Hub',len(hits))
    if hits:
        print('Coventry publisher and UTC:',urlsplit(hits[0]['url']).hostname,date(hits[0]['date']).isoformat())
    reviewed = json.loads(Path('reviewed_moves.json').read_text())['moves']
    ledger(reviewed)
    print('Reviewed permanent moves:',len(reviewed),'January 2027:',
          sum(r['window']=='2027-winter' for r in reviewed))
    return hits


def audit(snapshot):
    sources = {s['url']:s for s in snapshot['sources']}
    failures = Counter(str(s.get('http_status',s.get('error_type'))) for s in sources.values()
                       if s['status']=='failed')
    print('Saved RSS edition',snapshot['updated'],len(sources),'failures',dict(failures))
    targets = [*ALTERNATIVES.values(),*COVENTRY]
    feeds = [(sources.get(url,{}).get('title',urlsplit(url).hostname),
              sources.get(url,{}).get('language','English'),url) for url in targets]
    batches = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for rows,state in pool.map(fetch,feeds):
            unique = {article_key(r['url']) for r in rows if r['kind']=='transfer'}
            print('Source audit',state['url'],state['status'],state['freshness'],
                  state.get('http_status') or state.get('failure_detail') or state.get('error_type','-'),len(unique))
            batches.extend(rows)
    print('Retired routes in saved edition:',sum(url in sources for url in RETIRED))
    trace(snapshot,batches)


if __name__=='__main__':
    snapshot=json.loads(Path('data.json').read_text())
    existing={article_key(r['url']) for r in snapshot['items'] if r['kind']=='transfer'}
    # Compare additions against the saved edition before publication, without
    # probing the same URL again as part of the ordinary desk checks.
    known={source['url'] for source in snapshot.get('sources',[])}
    additions=[desk for desk in CLUB_DESKS if desk[1] not in known]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for record in pool.map(lambda desk:coverage_gain(desk,existing),additions):
            print('Candidate check', *record, flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for record in pool.map(check,[desk for desk in CLUB_DESKS if desk[1] in known]):
            print('Feed check', *record)
    audit(snapshot)

    from discover import host,read
    import collect as c
    from collections import Counter
    identities=json.load(open('wikidata-identities.json'))
    print('Images',Counter((bool(x.get('image_filename')),bool(x.get('photo')),bool(x.get('photo_checked'))) for x in identities.values()),flush=True)
    for r in snapshot['sources']:
        if r['status']=='failed':
            print('FailedURL',r['url'],[x['url'] for x in snapshot['sources'] if x['status']=='reachable' and host(x['url'])==host(r['url'])][:2],flush=True)
    def retry(url):
        try:
            raw=read(url,host(url))
            import xml.etree.ElementTree as ET
            root=ET.fromstring(raw.lstrip())
            print('ProbeRSS',url,root.tag,len(list(root.iter('item'))),flush=True)
        except Exception as e:print('RejectRSS',url,str(e)[:35],flush=True)
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(retry,['https://www.twtd.co.uk/rss.xml','https://www.twtd.co.uk/rss/news.xml','https://www.foot01.com/rss.xml','https://www.foot01.com/flux-rss','https://www.meczyki.pl/rss/aktualnosci','https://www.tycsports.com/rss/ultimas-noticias.xml','https://www.ligainsider.de/rss/news/','https://www.calciomercato.com/rss/news','https://www.calciomercato.com/rss/it','https://www.dailypost.co.uk/sport/football/?service=rss','https://www.espn.co.uk/espn/rss/football/news','https://www.espn.com/espn/rss/soccer/news?region=uk','https://portugoal.net/feed','https://www.fussball.news/rss.xml','https://www.efotbal.cz/rss/news.xml','https://www.fichajes.net/rss.xml','https://www.twtd.co.uk/rss/news','https://www.tycsports.com/rss.xml?section=futbol']))
    import club_snapshots as cs, cProfile,pstats
    profiler=cProfile.Profile()
    registry=json.load(open('player-registry.json'))
    snapshot['items']=snapshot['items'][:1000]
    profiler.enable()
    cs.build(snapshot,registry)
    cs.publish_history_indexes(snapshot['items'],registry=registry)
    profiler.disable()
    pstats.Stats(profiler).strip_dirs().sort_stats('cumulative').print_stats(28)
