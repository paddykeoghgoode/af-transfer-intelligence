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

    @patch('wiki_roster.active_photos')
    @patch('wiki_roster.api')
    def test_only_active_ids_with_images(self,api,photo):
        api.return_value={'entities':{'Q1':{'claims':{'P18':[{'mainsnak':{'datavalue':{'value':'Portrait.jpg'}}}]}}}}
        photo.return_value={'Portrait.jpg':{'filename':'Portrait.jpg'}}
        cache={'a':dict(qid='Q1'),'b':dict(qid='Q2')}
        refresh_active(cache,{'Q1'})
        refresh_active(cache,{'Q1'})
        photo.assert_called_once()
        self.assertEqual(list(photo.call_args.args[0]),['Portrait.jpg'])
        self.assertNotIn('photo',cache['b'])

    @patch('collect.urllib.request.urlopen')
    def test_bare_query_separator(self,get):
        get.return_value=io.BytesIO(f'<rss><channel><item><title>Leeds transfer news</title><link>https://example.org/path?a=1&b=2</link><pubDate>{collect.NOW}</pubDate></item></channel></rss>'.encode())
        rows,_=collect.fetch(('News','English','https://example.org/feed'))
        self.assertIn('a=1&b=2',rows[0]['url'])

    @patch('wiki_roster.api')
    def test_commons_order_and_restrictions(self,api):
        from wiki_roster import active_photos
        def page(title,restriction):
            meta={'LicenseShortName':'CC BY 4.0','Restrictions':restriction,'Artist':'Jane',
                  'LicenseUrl':'https://creativecommons.org/licenses/by/4.0/'}
            return {'title':'File:'+title,'imageinfo':[dict(mime='image/jpeg',
                thumburl='https://thumb.wikimedia.org/wikipedia/commons/thumb/'+title,
                descriptionurl='https://commons.wikimedia.org/wiki/File:'+title,
                extmetadata={key:{'value':v} for key,v in meta.items()})]}
        api.return_value={'query':{'pages':{'2':page('B.jpg','personality'),'1':page('A.jpg','')}}}
        result=active_photos(['A.jpg','B.jpg','Unmatched.jpg'])
        self.assertNotIn('Unmatched.jpg',result)
        self.assertIsNone(result['B.jpg'])
        self.assertEqual(result['A.jpg']['filename'],'A.jpg')

    def test_exact_thumbnail_host(self):
        from player_photos import trusted_thumbnail
        self.assertTrue(trusted_thumbnail('https://thumb.wikimedia.org/wikipedia/commons/thumb/a.jpg'))
        self.assertTrue(trusted_thumbnail('https://upload.wikimedia.org/a.jpg'))
        for url in ('https://thumb.wikimedia.org.example.com/wikipedia/commons/thumb/a.jpg',
                    'https://thumb.wikimedia.org/other','http://thumb.wikimedia.org/wikipedia/commons/thumb/a.jpg'):
            self.assertFalse(trusted_thumbnail(url))
