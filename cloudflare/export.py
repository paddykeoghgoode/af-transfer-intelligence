"""Produce isolated pilot data and club JSON using the existing Python classifier."""
import json
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import collect
import club_snapshots
from enrich import enrich_data


def export(data, dest):
    now = datetime.now(timezone.utc)
    updated = collect.date(data.get('updated') or '')
    if data.get('pilot') is not True or not updated or not now-timedelta(hours=1) <= updated <= now+timedelta(minutes=5):
        raise ValueError('Missing or stale pilot snapshot')
    rows = [r for r in data['items'] if not collect.excluded(r['title'], r['url'])
            and not (r['kind'] == 'transfer' and collect.off_topic_transfer(r))]
    if not rows:
        raise ValueError('No usable pilot rows')
    data['items'] = rows
    enrich_data(data, {})
    data['source_health'] = collect.source_health(data['sources'], [], now)
    registry = ROOT.parent / 'player-registry.json'
    feeds = club_snapshots.build(data, json.loads(registry.read_text()) if registry.exists() else {})
    clubs = dest / 'clubs'
    clubs.mkdir(parents=True, exist_ok=True)
    for slug, feed in feeds.items():
        feed.update(built_at=feed['generated_at'], generated_at=data['updated'],
                    source_health=data['source_health'], pilot=True)
        (clubs / (slug + '.json')).write_text(json.dumps(feed, ensure_ascii=False))
    (dest / 'data.json').write_text(json.dumps(data, ensure_ascii=False))


def read_pages(fetch):
    """Bound retries and refuse partial snapshots."""
    first = fetch(None)
    page = first
    seen = set()
    for _ in range(80):
        cursor = page.get('next_cursor')
        if cursor is None:
            first.pop('next_cursor', None)
            return first
        if not isinstance(cursor, str) or not cursor or cursor in seen:
            raise ValueError('Invalid pilot cursor')
        seen.add(cursor)
        page = fetch(cursor)
        if page.get('pilot') is not True or not page.get('items'):
            raise ValueError('Invalid pilot page')
        first['items'].extend(page['items'])
    raise ValueError('Pilot page limit exceeded')


def private_page(cursor):
    import os
    from urllib.parse import urlencode
    from urllib.request import build_opener, HTTPRedirectHandler, Request

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    url = 'https://af-transfer-intelligence.attackingfootball.workers.dev/pilot/data.json'
    if cursor:
        url += '?' + urlencode({'cursor': cursor})
    request = Request(url, headers={'Authorization': 'Bearer ' + os.environ['AFCH_CLOUDFLARE_EXPORT_TOKEN']})
    with build_opener(NoRedirect).open(request, timeout=15) as response:
        return json.load(response)


if __name__ == '__main__':
    data = read_pages(private_page) if sys.argv[1:] == ['--fetch'] else json.load(sys.stdin)
    export(data, ROOT / 'out')
