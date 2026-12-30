from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from datetime import timedelta
import collect
from club_snapshots import build, classify


class CentreTests(TestCase):
    def item(self, **params):
        return dict(dict(title='Manchester United sigue a un delantero',
                         title_en='Manchester United tracking a striker',
                         date=collect.NOW.isoformat(), source='Local paper',
                         language='Spanish', club='Manchester United',
                         kind='transfer', url='https://example.org/a'), **params)

    def feed(self, *rows):
        return build({'items': list(rows)})['manchester-united']

    def test_supplements_keep_original_without_fabricating_player_or_move(self):
        row = self.item(possible_players=['Fake Name'], direction='arrival')
        result = self.feed(row, row)
        self.assertEqual(result['items'], [])
        self.assertEqual(result['report_count'], 0)
        self.assertEqual(len(result['international']), 1)
        translated = result['international'][0]
        self.assertEqual(translated['title_en'], row['title_en'])
        self.assertEqual(translated['title'], row['title'])
        self.assertNotIn('direction', translated)
        self.assertNotIn('possible_players', translated)

    def test_no_overlaps_invalid_or_stale_translations(self):
        for value in (None, '', '  ', 7, self.item()['title'], 'x'*2049):
            self.assertNotIn('international', self.feed(self.item(title_en=value)))
        stale = (collect.NOW-timedelta(days=8)).isoformat()
        self.assertNotIn('international', self.feed(self.item(date=stale)))
        english = self.item(language='English', title='Manchester United tracking a striker')
        feed = self.feed(self.item(), english)
        self.assertEqual(len(feed['items']), 1)
        self.assertNotIn('international', feed)

    def test_translations_bounded(self):
        rows = [self.item(url=f'https://example.org/{i}') for i in range(108)]
        self.assertEqual(len(self.feed(*rows)['international']), 100)

    def test_dedicated_outlet_tags_a_nickname(self):
        feed = next(f for f in collect.FEEDS if f[0] == 'CentreDevils')
        body = f"""<rss><channel><item><title>Reds exploring a deal for a striker</title>
          <pubDate>{collect.NOW.isoformat()}</pubDate>
          <link>https://centredevils.co.uk/story</link></item></channel></rss>"""
        with patch('collect.urllib.request.urlopen', return_value=BytesIO(body.encode())):
            rows, _ = collect.fetch(feed)
        self.assertEqual([(r['club'],r['kind']) for r in rows], [('Manchester United','transfer')])

    def test_move_wording(self):
        for title, direction in [
            ('Man Utd exploring a deal for a winger','arrival'),
            ('Manchester United agree personal terms with striker','arrival'),
            ('Man United prepared to sell winger','departure'),
            ('Man Utd accept an offer for midfielder','departure'),
            ('Man Utd have no plans to sign midfielder','unclassified'),
        ]:
            self.assertTrue(collect.is_transfer(title))
            self.assertEqual(classify(self.item(title=title))[0],direction)
        self.assertFalse(collect.is_transfer('Reds prepared to face league leaders'))
        self.assertEqual(self.feed(self.item(language='English',
            title='Manager tells Man Utd to ignore transfer rumours'))['items'], [])

    def test_exact_section_context_and_aliases(self):
        desk='https://football.london/chelsea-fc?service=rss'
        self.assertEqual(collect.story_clubs('Blues agree a deal',desk,True),['Chelsea'])
        self.assertEqual(collect.story_clubs('Blues agree a deal','https://football.london/?service=rss',True),[])
        self.assertEqual(collect.story_clubs('Arsenal injury update',desk,False),['Arsenal'])
        self.assertEqual(collect.story_clubs('Reds agree a deal','https://www.utdreport.co.uk/category/transfers/feed',True),['Manchester United'])
        self.assertEqual(collect.story_clubs('Man. Utd and MUFC eye NUFC star',desk,False),['Manchester United','Newcastle United'])
        self.assertEqual(collect.story_clubs('Inter Miami sign Newcastle Jets forward',desk,False),['Inter Miami'])
        self.assertEqual(collect.story_clubs("Nott’m Forest injury update",desk,False),['Nottingham Forest'])
        self.assertEqual(collect.story_clubs('United to face City','https://example.org/rss',False),[])
        self.assertTrue(set(collect.FEED_CLUB_CONTEXT.values())<=collect.CLUBS.keys())
        self.assertEqual(len(collect.FEEDS),len({collect.feed_key(f[2]) for f in collect.FEEDS}))

    def test_dublin_core_guid_and_atom_links(self):
        stamp=collect.NOW.isoformat()
        body=f"""<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel>
          <item><title>MUFC willing to offload winger</title><pubDate>bad</pubDate>
          <dc:date>{stamp}</dc:date><guid>https://example.org/transfer</guid></item>
          <item><title>NUFC sign winger</title><dc:date>{stamp}</dc:date>
          <guid isPermaLink="false">https://example.org/id</guid></item>
          <entry><title>LFC injury update</title><published>{stamp}</published>
          <link rel="self" href="https://example.org/feed"/><link rel="alternate" href="/news"/></entry>
        </channel></rss>"""
        with patch("collect.urllib.request.urlopen",return_value=BytesIO(body.encode())):
            rows,source=collect.fetch(('News','English','https://example.org/feed'))
        self.assertEqual(source['status'],'reachable')
        self.assertEqual([(x['url'],x['club'],x['kind']) for x in rows],[
            ('https://example.org/transfer','Manchester United','transfer'),
            ('https://example.org/news','Liverpool','news')])

    def test_date_precedence_and_no_transfer_demotion(self):
        old=self.item(date=(collect.NOW-timedelta(hours=2)).isoformat(),title='Prior headline')
        latest=self.item(kind='news',title='Updated headline')
        for pair in ((old,latest),(latest,old)):
            result=collect.merge_report(*pair)
            self.assertEqual(result['title'],'Updated headline')
            self.assertEqual(result['kind'],'transfer')

    def test_latest_news_separate_from_transfers(self):
        news=self.item(language='English',kind='news',title='MUFC injury update',
                       url='https://utdreport.co.uk/a')
        older=dict(news,title='Training update',url='https://example.org/b',
                   date=(collect.NOW-timedelta(hours=6)).isoformat())
        rows=[older,news,news,dict(news,url='https://example.org/c'),
              dict(news,title='Chelsea team news',url='https://example.org/d'),
              dict(news,title='Older',url='https://example.org/e',date=(collect.NOW-timedelta(days=3)).isoformat()),
              dict(news,title='MUFC sign a striker',url='https://example.org/f')]
        feed=self.feed(*rows)
        self.assertEqual(feed['items'],[])
        self.assertEqual(feed['report_count'],0)
        self.assertEqual([x['title'] for x in feed['news']],['MUFC injury update','Training update'])
        self.assertEqual(feed['news'][0]['source'],'utdreport')
        self.assertEqual(feed['news'][0]['club'],'manchester-united')
        self.assertEqual(len(self.feed(*[dict(news,title=f'Injury {i}',url=f'https://example.org/{i}') for i in range(20)])['news']),12)

    def test_latest_language_and_player_context(self):
        from club_snapshots import player_name
        for title,expected in [
            ('MUFC hold talks over signing striker','arrival'),
            ('Man. Utd in pole position to sign a striker','arrival'),
            ('Man United willing to offload defender','departure'),
            ('Striker set for Manchester United exit','departure'),
            ('Man Utd not willing to offload defender','unclassified'),
            ('Man Utd ruled out of race','unclassified'),
            ('Rival club want to sign Man Utd striker target','unclassified'),
        ]:
            self.assertEqual(classify(self.item(title=title))[0],expected,title)
        self.assertEqual(player_name(self.item(title='Man Utd could sign Gibbs-White as perfect Fernandes replacement',
            snippet='Bruno Fernandes could leave')),'Morgan Gibbs-White')
        self.assertEqual(player_name(self.item(title='Best signing since Bruno: Man Utd ready to buy Nico Schlotterbeck',
            url='https://example.org/nico-schlotterbeck-bruno-fernandes')),'Nico Schlotterbeck')
        self.assertFalse(collect.is_transfer('Man Utd show signs of improvement in bid to avoid relegation'))
        self.assertFalse(collect.is_transfer('Manager gives verdict on relegation battle',
                         'https://example.org/reactions/result','https://example.org/category/transfers/feed/'))

    def test_current_league_membership(self):
        from enrich import report_league, LEAGUES
        self.assertEqual(len(LEAGUES['Premier League'].split('|')),20)
        for club in ['Ipswich Town','Hull City','Coventry City','Sunderland','AFC Bournemouth','Tottenham Hotspur']:
            self.assertEqual(report_league({'club':club}),'Premier League')
        self.assertEqual(report_league({'club':'West Ham United'}),'Championship')

    def test_legacy_feed_news_matches_requested_slug(self):
        row=self.item(kind='news',language='English',club='Crystal Palace',title='Crystal Palace team news')
        feeds=build({'items':[row]})
        for slug in ['crystal-palace','category-premier-league-crystal-palace']:
            self.assertEqual(feeds[slug]['news'][0]['club'],slug)

    def test_exact_fpl_stats_and_no_inferred_destination(self):
        from article_enrich import season_record
        stats=season_record(dict(code=4201,minutes=740,goals_scored=4,assists=2),dict(short_name='CHE'))
        self.assertFalse(season_record(dict(code=4201),dict(short_name='CHE')))
        claim=dict(player_id='fpl:2026-27:17',source='official_fpl',name='James Example',
                   position='Forward',current_club='Chelsea',observed_at=collect.NOW.isoformat(),
                   aliases=['James Example','Example'])
        registry={'james example':dict(identity_status='verified',display_name='James Example',
                                       authoritative_identities={claim['player_id']:claim})}
        row=self.item(kind='transfer',title='James Example transfer update',language='English',
                      possible_players=['James Example'])
        profile=dict(claim,statistics=stats)
        def report(*profiles):
            return build(dict(items=[row],player_metadata={'players':profiles}),registry)['manchester-united']['items'][0]
        card=report(profile)
        self.assertEqual(card['season_stats']['goals'],4)
        self.assertEqual(card['season_stats']['id'],claim['player_id'])
        self.assertEqual(card['player_position'],'Forward')
        self.assertFalse(card.get('to_club'))
        self.assertNotIn('season_stats',report(profile,dict(profile,player_id='fpl:2026-27:21')))
        for changes in (dict(player_id='fpl:2026-27:19'),dict(current_club='Arsenal'),
                        dict(observed_at=(collect.NOW-timedelta(days=2)).isoformat()),
                        dict(statistics=dict(stats,minutes=-1)),dict(source='wikipedia_squad')):
            self.assertNotIn('season_stats',report(dict(profile,**changes)))

    def test_corrected_club_sections_and_language(self):
        for tag,club in [('hullcity','Hull City'),('coventry','Coventry City'),('ipswichtown','Ipswich Town'),('brightonfootball','Brighton')]:
            url='https://www.theguardian.com/football/'+tag+'/rss'
            self.assertIn(url,[x[2] for x in collect.FEEDS])
            self.assertEqual(collect.story_clubs('Club agrees a deal',url,True),[club])
        self.assertIn(('ManUtd.One','Russian','https://manutd.one/rss.xml'),collect.FEEDS)
        item=self.item(language='English',title='Трансфер защитника',url='https://manutd.one/article')
        feed=self.feed(item)
        self.assertFalse(feed['items'])
        self.assertEqual(feed['international'][0]['language'],'Russian')
        self.assertNotIn('international',self.feed(dict(item,title_en='')))

    def test_discovery_uses_same_dates_and_links_as_collection(self):
        import discover
        body=f"""<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><language>en</language>
          <item><title>NUFC sign a striker</title><dc:date>{collect.NOW.isoformat()}</dc:date>
          <guid>https://example.org/a</guid></item>
          <item><title>MUFC sign a winger</title><dc:date>{collect.NOW.isoformat()}</dc:date>
          <link rel="alternate" href="/b"/></item></channel></rss>"""
        with patch("discover.read",return_value=body.encode()):
            self.assertEqual(discover.probe('example.org')['status'],'validated')
