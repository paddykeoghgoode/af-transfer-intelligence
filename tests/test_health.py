import unittest
from unittest.mock import patch
import collect
from article_url import article_key


class SourceHealth(unittest.TestCase):
    def test_partial_outage_and_recovery(self):
        old = dict(url='https://www.example.org/feed/',consecutive_failures=2,
                   last_success=(collect.NOW-collect.dt.timedelta(hours=3)).isoformat())
        current = dict(url='https://example.org/feed',status='failed',attempts=2,freshness='unknown')
        counts=collect.source_health([current],[old],collect.NOW)
        self.assertEqual(counts['repeated_failures'],1)
        self.assertEqual(counts['retries'],1)
        self.assertEqual(current['last_success'],old['last_success'])
        new=dict(current,status='reachable',freshness='recent')
        self.assertEqual(collect.source_health([new],[current],collect.NOW)['recovered'],1)
        self.assertEqual(new['consecutive_failures'],0)
        self.assertEqual(new['last_success'],collect.NOW.isoformat())

    def test_url_variants_and_classification(self):
        row=dict(club='Arsenal',title='Club statement',url='https://example.org/story?id=41',
                 date=collect.NOW.isoformat(),kind='news')
        older=dict(row,kind='transfer',url=row['url']+'&mc_cid=abc#top',
                   date=(collect.NOW-collect.dt.timedelta(minutes=5)).isoformat())
        result=collect.retain_reports([row,older,dict(row,club='Chelsea')])
        self.assertEqual(len(result),2)
        self.assertEqual(next(x for x in result if x['club']=='Arsenal')['kind'],'transfer')
        self.assertNotEqual(article_key(row['url']),article_key('https://example.org/story?id=42'))

    def test_bounded_retry(self):
        feed=('Example','English','https://example.org/feed')
        with patch('collect.time.sleep'), patch('collect.urllib.request.urlopen',side_effect=TimeoutError) as get:
            self.assertEqual(collect.fetch(feed)[1]['attempts'],2)
            self.assertEqual(get.call_count,2)
        error=collect.urllib.error.HTTPError(feed[-1],429,'Busy',{},None)
        with patch('collect.urllib.request.urlopen',side_effect=error) as get:
            self.assertEqual(collect.fetch(feed)[1]['attempts'],1)
            get.assert_called_once()
