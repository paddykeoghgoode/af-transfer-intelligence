"""Read-only RSS checks. Never publish or overwrite an edition."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
import json

from collect import (CLUB_DESKS, NOW, article_key, date, excluded, fetch, retain_reports)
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
    with ThreadPoolExecutor(max_workers=6) as pool:
        for record in pool.map(check,CLUB_DESKS):
            print('Feed check', *record)
    audit(json.loads(Path('data.json').read_text()))

# Read-only candidate checks. Do not opt publishers into collection here.
CANDIDATES={
    'Arsenal':'shewore.com le-grove.co.uk arsenaltruefans.com goonerholic.com www.nowarsenal.com',
    'Aston Villa':'www.myoldmansaid.com astonvilla.vitalfootball.co.uk villaunderground.com www.astonvillalife.com',
    'Bournemouth':'www.afcbpodcast.com www.backofthenet.club',
    'Brentford':'www.theamericanbee.com nickbruzonslastword.wordpress.com brentford.vitalfootball.co.uk',
    'Brighton':'everythingbhafc.com thebrightonbase.counterpress.media brighton.vitalfootball.co.uk',
    'Chelsea':'chelsea-news.co www.chelseafcblog.com www.chelseanews.com/blog www.chelseasupporterstrust.com',
    'Coventry City':'www.skybluefans.tv www.theskyblues.online www.ccfcnation.co.uk sidewayssammy.com coventry.vitalfootball.co.uk',
    'Crystal Palace':'theeaglesbeak.com hltco.org www.fiveyearplanfanzine.co.uk palace.vitalfootball.co.uk',
    'Everton':'www.thetoffeeblues.com everton.vitalfootball.co.uk www.everton.news www.toffeeweb.com',
    'Fulham':'www.ilovefulham.net readfulham.com everythingfulhamfc.com fulham.vitalfootball.co.uk www.fulhamfocus.com',
    'Hull City':'www.tigerstalk.co.uk www.hullcity.blog tigerontheterrace.wordpress.com hull.vitalfootball.co.uk',
    'Ipswich Town':'www.itfcnation.co.uk www.bobbysvision.co.uk ipswich.vitalfootball.co.uk',
    'Leeds United':'www.thesquareball.net www.leedsunitedblog.com roblufc.org leeds.vitalfootball.co.uk',
    'Liverpool':'www.empireofthekop.com www.theanfieldwrap.com www.anfieldcentral.co.uk www.thekopite.org',
    'Manchester City':'www.cityreport.news mancitysquare.com bitterandblue.sbnation.com mancity.vitalfootball.co.uk',
    'Manchester United':'strettynews.com theuniteddevils.co.uk www.unitedinfocus.com weallfollowunited.com',
    'Newcastle United':'www.nufcblog.com www.nufcfeed.com www.nufcblog.co.uk www.nufcblog.co.uk/category/transfers www.newcastleunited.news',
    'Nottingham Forest':'www.forestfocus.co.uk forest.vitalfootball.co.uk www.forestfans.net',
    'Sunderland':'rokerreport.com www.safcblog.com www.a-love-supreme.com wisemensay.co.uk',
    'Tottenham':'www.spurs-wiki.com spurs.vitalfootball.co.uk hotspurhq.com tottenhamblog.com www.spursnews.co.uk',
}
if __name__=='__main__':
    from collect import feed_key
    known={feed_key(s['url']) for s in json.loads(Path('data.json').read_text())['sources']}
    probes=[(host,'https://'+host+'/feed/',team) for team,hosts in CANDIDATES.items() for host in hosts.split()
            if feed_key('https://'+host+'/feed/') not in known]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for record in pool.map(check,probes):
            print('Independent desk',*record)
