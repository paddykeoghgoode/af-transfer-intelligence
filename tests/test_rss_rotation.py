import io
import json
import os
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import collect as c


def sample(count):
    feeds=[('Desk '+str(i),'English',f'https://example.org/{i}') for i in range(count)]
    stamp=c.NOW.isoformat()
    sources=[dict(title=n,language=l,url=u,status='reachable',latest_entry=stamp,
                  freshness='recent',last_checked=stamp,last_success=stamp,transfer_reports=i)
             for i,(n,l,u) in enumerate(feeds)]
    return feeds, dict(items=[{}],updated=stamp,collection=dict(last_full=stamp),sources=sources)


class Rotation(unittest.TestCase):
    def test_priority_and_no_starvation_after_delayed_runs(self):
        feeds, old=sample(847)
        seen=set()
        for minutes in (3,12,22,47,63):
            now=c.NOW+timedelta(minutes=minutes)
            order,skipped=c.rss_batch(feeds,old,now,True)
            self.assertEqual(len(set(order)),240)
            self.assertEqual(len(skipped),607)
            self.assertTrue(set(range(799,847)).issubset(order))
            seen.update(order)
            for i in order:
                old['sources'][i]['last_checked']=now.isoformat()
            old['updated']=now.isoformat()
        self.assertEqual(len(seen),847)

    def test_recovery_and_new_feeds(self):
        feeds,old=sample(300)
        old['sources'].pop()
        self.assertIn(299,c.rss_batch(feeds,old,c.NOW,True)[0])
        for state,when,enabled in (({},c.NOW,True),(old,c.NOW,False),
                                  (old,c.NOW+timedelta(hours=1),True),
                                  (dict(old,updated=(c.NOW+timedelta(hours=6)).isoformat()),
                                   c.NOW+timedelta(hours=6),True)):
            self.assertEqual(len(c.rss_batch(feeds,state,when,enabled)[0]),300)

    def test_skipped_clocks_and_failure_streaks(self):
        _, old=sample(3)
        a,b,d=old['sources']
        b.update(status='failed',consecutive_failures=3,attempts=2)
        d['latest_entry']=(c.NOW-timedelta(days=3)).isoformat()
        now=c.NOW+timedelta(minutes=10)
        rows,counts=c.combine_health({0:([],a.copy())},{1:b,2:d},old['sources'],now)
        self.assertEqual(rows[1],b)
        self.assertEqual(rows[2]['last_success'],d['last_success'])
        self.assertEqual(rows[2]['freshness'],'stale')
        self.assertEqual([counts[k] for k in ('recent','stale','failed','retries','skipped')],[1,1,1,0,2])

    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(directory.name)

    @patch.dict(os.environ,AF_RSS_CACHE='1')
    @patch('collect.urllib.request.urlopen')
    def test_conditional_reuse_and_expiry(self, get):
        feed=sample(1)[0][0]
        def response():
            f=io.BytesIO(f'  <?xml version="1.0"?><rss><channel><item><title>Arsenal transfer news</title><link>https://example.org/move</link><pubDate>{c.NOW}</pubDate></item></channel></rss>'.encode())
            f.headers={'ETag':'"one"'}
            return f
        get.side_effect=[response(), HTTPError(feed[2],304,'Not modified',{},None),response()]
        first=c.fetch(feed)[0]
        self.assertTrue(first)
        rows,status=c.fetch(feed)
        self.assertEqual(rows,first)
        self.assertTrue(status['not_modified'])
        self.assertEqual(get.call_args.args[0].get_header('If-none-match'),'"one"')
        with patch.object(c,'NOW',c.NOW+timedelta(hours=7)):
            self.assertTrue(c.fetch(feed)[0])
            self.assertFalse(get.call_args.args[0].has_header('If-none-match'))

    @patch.dict(os.environ,AF_RSS_SEGMENTED='1')
    def test_previous_reports_survive_rotation_and_outage_does_not_publish(self):
        feeds,old=sample(250)
        old['items']=[dict(id='saved',title='Chelsea transfer news',club='Chelsea',kind='news',
                           url='https://example.org/a',date=c.NOW.isoformat())]
        path=Path('data.json')
        path.write_text(json.dumps(old))
        before=path.read_bytes()
        def failed(feed):
            return [],dict(url=feed[2],status='failed',freshness='unknown')
        with patch.object(c,'FEEDS',feeds),patch.object(c,'fetch',failed):
            with self.assertRaises(SystemExit):
                c.main()
        self.assertEqual(path.read_bytes(),before)
        def ok(feed):
            return [dict(old['items'][0],id='fresh',title='Chelsea agree new deal for midfielder',url='https://example.org/b')],dict(
                title=feed[0],language=feed[1],url=feed[2],status='reachable',freshness='recent')
        with patch.object(c,'FEEDS',feeds),patch.object(c,'fetch',ok):
            c.main()
        snap=json.loads(path.read_text())
        self.assertEqual(snap['collection']['checked'],240)
        self.assertEqual({row['id'] for row in snap['items']},{'saved','fresh'})
        self.assertEqual([s['url'] for s in snap['sources']],[f[2] for f in feeds])
