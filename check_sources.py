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
