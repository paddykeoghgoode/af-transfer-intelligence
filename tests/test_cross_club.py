from datetime import datetime, timezone, timedelta
from unittest import TestCase

import collect
from club_snapshots import build, route_club_key, explicit_named_targets
from history import article_key


class ClubLinks(TestCase):
    def row(self,title,club='Manchester United',**extra):
        now=datetime.now(timezone.utc)
        return dict(dict(title=title,url='https://news.example/transfer',club=club,source='Example',
                         language='English',kind='transfer',date=now.isoformat(),
                         possible_players=['Roberto Fernandez']),**extra)

    def test_explicit_bidirectional_moves(self):
        for title in ('Roberto Fernandez joins Man Utd on loan from Chelsea',
                      'Man Utd agree a deal with Chelsea to loan Roberto Fernandez',
                      'Chelsea agree to sell Roberto Fernandez to Manchester United',
                      'Man United sign Roberto Fernandez from Chelsea'):
            with self.subTest(title=title):
                feeds=build({'items':[self.row(title)]})
                a=feeds['manchester-united']['items'][0]
                b=feeds['chelsea']['items'][0]
                self.assertEqual((a['direction'],b['direction']),('arrival','departure'))
                self.assertEqual(b['to_clubs'],['Manchester United'])
                self.assertEqual(b['related_clubs'],['manchester-united'])
                self.assertEqual(a['related_clubs'],['chelsea'])
                self.assertTrue(b['story_key'].startswith('chelsea|'))
                self.assertEqual(b['direction_evidence'],'linked_route')
                self.assertEqual((a['date'],a['url']),(b['date'],b['url']))

    def test_buyer_and_seller_without_duplicate_tracking_urls(self):
        a=self.row('Roberto Fernandez joins Man Utd on loan from Chelsea',club='Chelsea')
        b=dict(a,club='Manchester United',url=a['url']+'?utm_source=wire')
        for rows in ([a],[a,b],[b,a]):
            feeds=build({'items':rows})
            for k in ('manchester-united','chelsea'):
                self.assertEqual(feeds[k]['report_count'],1)
                self.assertEqual(feeds[k]['items'][0]['related_reports'],1)
            if len(rows)>1:self.assertEqual(feeds['manchester-united']['items'][0]['url'],b['url'])

    def test_linked_list_bound_and_order(self):
        now=datetime.now(timezone.utc)
        rows=[self.row('Roberto Fernandez joins Man Utd on loan from Chelsea',url='https://sport.example/'+str(n),
                       date=(now-timedelta(hours=n)).isoformat()) for n in reversed(range(27))]
        rows.append(dict(rows[-1],club='Chelsea',kind='news',title='Chelsea preview'))
        f=build({'items':rows})
        self.assertEqual(f['chelsea']['report_count'],24)
        self.assertNotIn('news',f['chelsea'])
        self.assertEqual([article_key(x['url']) for x in f['chelsea']['items']],
                         ['sport.example/'+str(i) for i in range(24)])
        self.assertEqual(f['manchester-united']['report_count'],27)

    def test_no_invented_endpoints(self):
        for title in ('Roberto Fernandez joins Man Utd on loan from Chelsea?',
                      'Club denies Roberto Fernandez joins Man Utd on loan from Chelsea',
                      'Man Utd agree new contract with Roberto Fernandez',
                      'Pundit urges Man Utd to sign Roberto Fernandez from Chelsea',
                      'Man Utd make a bid for Roberto Fernandez',
                      'Roberto Fernandez joins Manchester United from Man Utd'):
            f=build({'items':[self.row(title)]})
            self.assertFalse(f['chelsea']['items'],title)
            self.assertEqual(len(f['manchester-united']['items']),1)

    def test_multiple_suitors_and_club_aliases(self):
        row=self.row('Atletico Madrid and Real Betis have joined the race to sign Roberto Fernandez')
        self.assertEqual(set(explicit_named_targets(row,'Roberto Fernandez')),{'Atletico Madrid','Real Betis'})
        for a,b in [('Man Utd','Manchester United FC'),('Hull','Hull City AFC'),
                    ('Coventry','Coventry City'),('Wolves','Wolverhampton Wanderers')]:
            self.assertEqual(route_club_key(a),route_club_key(b))
        row=self.row('Inter Miami in talks to sign Roberto Fernandez')
        self.assertEqual(set(explicit_named_targets(row,'Roberto Fernandez')),{'Inter Miami'})

    def test_source_context_and_deduplication(self):
        desk='https://www.mirror.co.uk/all-about/manchester-united-fc?service=rss'
        self.assertEqual(collect.story_clubs('Club targeting forward',desk,True),['Manchester United'])
        self.assertEqual(collect.story_clubs('Arsenal bid for Chelsea forward',desk,True),['Arsenal','Chelsea'])
        self.assertNotIn('Rangers',collect.story_clubs('Queens Park Rangers sign forward','https://example.org/',True))
        self.assertIn('Rangers',collect.story_clubs('Rangers sign forward','https://example.org/',True))
        first=('Publisher','English','https://www.example.org/feed/')
        alias=('Other','English','https://example.org/feed')
        comments=('Comments','English','https://example.org/comments/feed/')
        team=('Club','English','https://example.org/feed?club=2')
        self.assertEqual(collect.unique_feeds([first,alias,comments,team]),[first,team])
        self.assertEqual(collect.FEEDS,collect.unique_feeds(collect.FEEDS))
