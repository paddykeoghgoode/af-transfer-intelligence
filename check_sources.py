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

    import wiki_roster as wiki
    cache=json.load(open('wikidata-identities.json'))
    targets=[e for e in cache.values() if e.get('active_checked') and e.get('image_filename')]
    for e in targets[:6]:
        try:
            response=wiki.api('https://commons.wikimedia.org/w/api.php',{'action':'query','titles':'File:'+e['image_filename'],'prop':'imageinfo','iiprop':'url|extmetadata|mime','iiurlwidth':250})
            for page in response.get('query',{}).get('pages',{}).values():
                info=page.get('imageinfo',[{}])[0]
                meta=info.get('extmetadata',{})
                print('Audit detail',e['qid'],repr(info.get('mime')),repr(meta.get('LicenseShortName',{}).get('value')),repr(meta.get('Restrictions',{}).get('value')),repr(meta.get('LicenseUrl',{}).get('value')),info.get('thumburl','')[:64],info.get('descriptionurl','')[:75],bool(wiki.licensed_image(e['image_filename'],[page])),flush=True)
        except Exception as exc:print('Portrait metadata issue',type(exc).__name__,str(exc)[:65])
