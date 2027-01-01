import io
import unittest
from unittest.mock import patch
from datetime import timedelta
import collect
from freshness import coverage
from player_photos import refresh_active


class Coverage(unittest.TestCase):
    def test_quiet_vs_overdue(self):
        now=collect.NOW
        old=(now-timedelta(hours=13)).isoformat()
        data=dict(items=[dict(club='Leeds United',kind='news',date=now.isoformat())],
                  sources=[dict(title='Wire',url='https://example.org',last_checked=old,status='reachable',latest_entry=old)])
        rows=list(coverage(data,now))
        self.assertIn(('Club','Leeds United','Quiet transfers',0,None),rows)
        self.assertEqual(rows[-1][2],'Overdue')

    @patch('wiki_roster.resolve_photo')
    @patch('wiki_roster.api')
    def test_only_active_ids_with_images(self,api,photo):
        api.return_value={'entities':{'Q1':{'claims':{'P18':[{'mainsnak':{'datavalue':{'value':'Portrait.jpg'}}}]}}}}
        photo.return_value={'filename':'Portrait.jpg'}
        cache={'a':dict(qid='Q1'),'b':dict(qid='Q2')}
        refresh_active(cache,{'Q1'})
        refresh_active(cache,{'Q1'})
        photo.assert_called_once_with('Portrait.jpg')
        self.assertNotIn('photo',cache['b'])

    @patch('collect.urllib.request.urlopen')
    def test_bare_query_separator(self,get):
        get.return_value=io.BytesIO(f'<rss><channel><item><title>Leeds transfer news</title><link>https://example.org/path?a=1&b=2</link><pubDate>{collect.NOW}</pubDate></item></channel></rss>'.encode())
        rows,_=collect.fetch(('News','English','https://example.org/feed'))
        self.assertIn('a=1&b=2',rows[0]['url'])
