from datetime import timedelta
import unittest

import collect
from club_snapshots import build
from enrich import attribute_group
from source_recovery import ALTERNATIVES, RETIRED, active_feeds


class Recovery(unittest.TestCase):
    def test_retired_aliases_do_not_return(self):
        old = 'https://cityxtra.co.uk/feed/'
        new = ALTERNATIVES[old]
        feeds = [('old','English',old.rstrip('/')),('duplicate','English',new)]
        urls = [f[2] for f in collect.unique_feeds(active_feeds(feeds,collect.feed_key))]
        self.assertEqual(urls.count(new),1)
        self.assertFalse(set(RETIRED).intersection(urls))
        self.assertEqual(collect.story_clubs('January signing',new,True), ['Manchester City'])
        self.assertNotIn('Manchester City',collect.story_clubs('Fulham sign forward',new,True))
        self.assertNotIn('Manchester City',collect.story_clubs('January signing',new+'?other',True))

    def test_general_news_tag(self):
        self.assertTrue(collect.excluded('Rare sharks rediscovered','https://nation.cymru/feature/sharks'))
        self.assertFalse(collect.excluded('Cardiff City sign midfielder','https://nation.cymru/sport/deal'))
        self.assertFalse(collect.excluded('','https://nation.cymru/sport/deal'))

    def test_retention_and_news_priority(self):
        rows = [dict(club=club,kind='transfer',url=f'https://example.org/{i}',title=f'Player {i}',
                     date=(collect.NOW-timedelta(hours=i)).isoformat())
                for i,club in enumerate(['Arsenal','Arsenal','Arsenal','Coventry City'])]
        self.assertEqual([r['club'] for r in collect.retain_reports(rows,3)],
                         ['Arsenal','Arsenal','Coventry City'])
        rows[-1]['kind']='news'
        self.assertEqual([r['club'] for r in collect.retain_reports(rows,3)],['Arsenal']*3)

    def test_utc_and_canonical_attribution(self):
        rows=[dict(source='later',date='2026-12-27T23:00:00Z',url='https://a.test/p'),
              dict(source='first',date='2026-12-28T00:30:00+02:00',url='https://b.test/p'),
              dict(source='copy',date='2026-12-28T00:40:00+02:00',url='https://www.b.test/p/?utm_source=rss')]
        attribute_group('Arsenal','player',rows)
        self.assertEqual(rows[0]['earliest_detected_source'],'first')
        self.assertEqual(rows[0]['earliest_detected_url'],'https://b.test/p')
        self.assertEqual(rows[0]['related_reports'],2)
        self.assertEqual(rows[0]['related_publishers'],2)

    def test_syndication_provenance(self):
        now=collect.NOW
        registry={'jose dias':{'display_name':'José Dias','wiki_memberships':
                  {'Arsenal':{'source':'wiki','observed_at':now.isoformat()}}}}
        base=dict(club='Chelsea',kind='transfer',language='English',
                  title='Chelsea in talks to sign Jose Dias from Arsenal this January',
                  snippet_type='publisher_description',snippet='A matching publisher excerpt for this test. '*4)
        rows=[dict(base,source=s,url='https://'+s+'/test',date=(now-timedelta(hours=i)).isoformat())
              for i,s in enumerate(['new.test','first.test'])]
        cards=build(dict(items=rows),registry)['chelsea']['items']
        self.assertEqual(len(cards),1)
        self.assertEqual(cards[0]['related_publishers'],1)
        self.assertEqual(cards[0]['earliest_detected_url'],rows[1]['url'])

    def test_no_inherited_success_clock(self):
        old='https://cityxtra.co.uk/feed/'
        new=ALTERNATIVES[old]
        prior=dict(url=old,last_success=collect.NOW.isoformat(),consecutive_failures=3)
        broken=dict(url=new,status='failed',freshness='unknown')
        collect.source_health([broken],[prior],collect.NOW)
        self.assertIsNone(broken['last_success'])
        fresh=dict(url=new,status='reachable',freshness='recent')
        self.assertEqual(collect.source_health([fresh],[broken],collect.NOW)['recovered'],1)

    def test_bad_documents_preserve_guards(self):
        from unittest.mock import patch
        from io import BytesIO
        for payload, reason in [(b'x'*2000001,'size_limit'), (b'<!DOCTYPE html><html/>','doctype'),
                                (b'<html/>','not_feed')]:
            with patch('collect.urllib.request.urlopen',return_value=BytesIO(payload)):
                rows,state=collect.fetch(('Test','English','https://example.test/feed'))
                self.assertEqual((rows,state['status'],state['failure_detail']),([], 'failed',reason))

    def test_revalidated_alternatives_are_unique(self):
        keys=[collect.feed_key(feed[2]) for feed in collect.FEEDS]
        for old in ('https://www.fichajes.net/rss/inglaterra','https://www.efotbal.cz/rss','https://www.twtd.co.uk/rss'):
            self.assertIn(old,RETIRED)
            self.assertNotIn(collect.feed_key(old),keys)
            self.assertEqual(keys.count(collect.feed_key(ALTERNATIVES[old])),1)
        self.assertTrue(all(collect.feed_key(old)[0] == collect.feed_key(ALTERNATIVES[old])[0]
                            for old in RETIRED))
