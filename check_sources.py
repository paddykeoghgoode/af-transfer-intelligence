"""Optional live RSS smoke test. Never write to the collection or publish articles."""
from concurrent.futures import ThreadPoolExecutor
from collect import CLUB_DESKS, fetch
from urllib.parse import urlsplit


def check(desk):
    label,url,club=desk
    rows,status=fetch((label,'English',url))
    reports={r['url'] for r in rows if r['kind']=='transfer'}
    domains={urlsplit(r['url']).hostname for r in rows}
    return url,status['status'],len({r['url'] for r in rows}),len(reports),len(domains)


if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=3) as pool:
        for record in pool.map(check,CLUB_DESKS):
            print('Feed check', *record)


def recovery_check(url):
    from collect import article_key
    rows, state = fetch(('Recovery check', 'English', url))
    unique = {article_key(r['url']) for r in rows if r['kind']=='transfer'}
    clubs = sorted({r['club'] for r in rows if r['kind']=='transfer'})
    return (url, state['status'], state['freshness'], state.get('http_status',state.get('error_type','-')),
            len(unique), ','.join(clubs))


if __name__ == '__main__':
    from source_recovery import ALTERNATIVES
    with ThreadPoolExecutor(max_workers=3) as pool:
        for record in pool.map(recovery_check, [*ALTERNATIVES.values(),
                'https://www.coventrytelegraph.net/all-about/coventry-city-fc?service=rss',
                'https://feeds.bbci.co.uk/sport/football/teams/coventry-city/rss.xml',
                'https://www.theguardian.com/football/coventry/rss']):
            print('Source audit', *record)
