from article_queue import *
from history import read_archive
import hashlib
data=json.loads(Path('data.json').read_text())
now=datetime.now(timezone.utc)
sample=set(Path('sample.txt').read_text().splitlines())
rows=[r for r in data['items']+read_archive(Path('history'))[0] if hashlib.sha256(r['url'].encode()).hexdigest()[:20] in sample]
index=roster_lookup(json.loads(Path('player-registry.json').read_text()),now)
print('Reports queued',len({r['url'] for r in rows}),flush=True)
results=process(rows,{},index,now,limit=3500,per_host=300,seconds=880)
Path('evidence.json').write_text(json.dumps(results))
for url,r in results.items():
    print('OUTCOME',hashlib.sha256(url.encode()).hexdigest()[:20],r['status'],r.get('paragraphs',0),r.get('players',0),r.get('paragraph',0),json.dumps([r.get('player'),r.get('buyer')]))
