"""Produce isolated pilot data and club JSON using the existing Python classifier."""
import json
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import collect
import club_snapshots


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


if __name__ == '__main__':
    export(json.load(sys.stdin), ROOT / 'out')
