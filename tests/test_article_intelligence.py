import json
import unittest
from article_extract import extract
from article_enrich import pending_articles
from club_snapshots import article_targets, transfer_relationship, explicit_named_targets
from enrich import norm
from collect import excluded, is_transfer, off_topic_transfer


class ReportSelection(unittest.TestCase):
    def test_general_news_tag(self):
        self.assertTrue(excluded("Police issue witness appeal", "https://www.irishpost.com/news/story"))
        self.assertTrue(excluded("New road signs announced", "https://irishpost.com/news/signs"))
        self.assertFalse(excluded("Dundalk sign Chris Forrester", "https://irishpost.com/sport/deal"))

    def test_football_context(self):
        self.assertTrue(is_transfer("Bournemouth shortlist Vitor Reis"))
        self.assertFalse(is_transfer("Arsenal captain on player of the year shortlist"))
        self.assertFalse(is_transfer("Chelsea draw up manager shortlist"))
        for title in ("Liverpool win: 5 things spotted", "Director tells story of signing Jamal Musiala",
                      "Defender finally makes debut 16 months on from Parma transfer"):
            self.assertTrue(off_topic_transfer(dict(title=title)))
        self.assertFalse(off_topic_transfer(dict(title="Player ratings: striker agrees personal terms")))


class PublisherEvidence(unittest.TestCase):
    def setUp(self):
        self.row=dict(title="Latest transfer news on Vitor Reis", language="English",club="Bournemouth")
        self.roster=[dict(name="Vitor Reis",aliases=["Vitor Reis"],player_id="verified:1")]

    def read(self,html):
        return extract(html,self.roster,resolve_targets=lambda player,lines:article_targets(self.row,player,lines))

    def test_graph(self):
        node={'@type':['NewsArticle','Article'],'headline':'Vitor Reis attracts interest',
              'author':{'@type':'Person','name':'Sam Jones'},
              'description':'Bournemouth are monitoring Vitor Reis ahead of the January window. '+('test '*30),
              'articleBody':'This text must never appear in the results.'}
        doc={'@graph':[{'@type':'WebSite','description':'The wrong description'},node]}
        result=self.read('<script type="application/ld+json">'+json.dumps(doc)+'</script>')
        self.assertEqual(result['player'],'Vitor Reis')
        self.assertEqual(result['byline'],'Sam Jones')
        self.assertEqual(len(result['snippet'].split()),25)
        self.assertNotIn('wrong',str(result))
        self.assertNotIn('must never',str(result))

    def test_ambiguous_documents_and_authors(self):
        node={'@type':'NewsArticle','headline':'Vitor Reis transfer',
              'author':{'@type':'Person','name':'Vitor Reis'}}
        for data in (json.dumps(node),json.dumps([node,dict(node,author=None)]),'[invalid'):
            self.assertIsNone(self.read('<script type="application/ld+json">'+data+'</script>')['player'])

    def test_body_and_sidebars(self):
        lead='Bournemouth and Everton are monitoring Vitor Reis this January.'
        related='<p>Arsenal are tracking Vitor Reis ahead of the new window.</p>'
        html='<article><p>'+lead+'</p><aside>'+related+'</aside><div class="related-posts">'+related+'</div></article>'
        result=self.read(html)
        self.assertEqual(result['article_targets'],['Bournemouth','Everton'])
        self.assertNotIn(lead,str(result))
        self.assertEqual(result['snippet'],'')
        self.assertIsNone(self.read('<article><aside>'+related+'</aside></article>')['player'])

    def test_scoped_fallback(self):
        card=dict(player_name='Vitor Reis',direction='unclassified')
        cache=dict(target_headline=norm(self.row['title']),player='Vitor Reis',article_targets=['Everton'])
        route=transfer_relationship(self.row,card,cache)
        self.assertEqual((route['from_club'],route['to_club'],route['relationship_evidence']),
                         (None,'Everton','publisher_article'))
        for changed in (dict(player='Other Player'),dict(target_headline='different'),dict(article_targets=['Invented FC'])):
            self.assertFalse(transfer_relationship(self.row,card,dict(cache,**changed))['to_clubs'])
        summary=dict(self.row,snippet='Chelsea are tracking Vitor Reis this January.',snippet_type='publisher_description')
        self.assertEqual(transfer_relationship(summary,card,cache)['to_clubs'],['Chelsea'])
        denied=dict(self.row,snippet='Everton are not interested in Vitor Reis.')
        self.assertFalse(transfer_relationship(denied,card,cache)['to_clubs'])

    def test_shortlist(self):
        text='Bournemouth have placed 20-year-old Brazilian Manchester City centre-back Vitor Reis on their short list of defensive targets.'
        self.assertEqual(explicit_named_targets(dict(title=text),'Vitor Reis'),{'Bournemouth':'headline_explicit'})
        for text in ['Arsenal are not interested in Vitor Reis','Everton previously shortlisted Vitor Reis',
                     'Should Arsenal shortlist Vitor Reis?', 'Everton shortlist a different player']:
            self.assertFalse(article_targets(self.row,'Vitor Reis',[text]))

    def test_limited_slots(self):
        def row(n,title):
            return dict(kind='transfer',url='https://example.test/'+str(n),club='Arsenal',title=title)
        low=row(1,'Routine contract renewal')
        high=row(2,'Arsenal shortlist defender')
        self.assertEqual(list(pending_articles([low,high,high],{},100)),[high,low])

    def test_cross_club_requires_recent_verified_origin(self):
        from datetime import datetime, timezone, timedelta
        from club_snapshots import route_hubs
        now=datetime.now(timezone.utc)
        item=dict(self.row,player_name="Vitor Reis",relationship_evidence="publisher_article",
                  from_club="Manchester City",to_clubs=["Bournemouth"],player_id="verified:1",
                  player_metadata_source="official_fpl")
        self.assertFalse(route_hubs(item,now))
        identity=dict(source='official_fpl',player_id='verified:1',current_club='Manchester City',
                      observed_at=now.isoformat())
        item['player_identity']=identity
        self.assertEqual(route_hubs(item,now),{'manchester-city':'departure','bournemouth':'arrival'})
        identity['observed_at']=(now-timedelta(days=8)).isoformat()
        self.assertFalse(route_hubs(item,now))

    def test_graph_author_ref_and_article_body(self):
        doc={'@graph':[{'@type':'Person','@id':'#author','name':'Sam Jones'},
                       {'@type':'NewsArticle','author':{'@id':'#author'}}]}
        result=self.read('<script type="application/ld+json">'+json.dumps(doc)+'</script>'
                         '<div itemprop="articleBody"><p>Bournemouth have put Vitor Reis on their shortlist this winter.</p></div>')
        self.assertEqual(result['byline'],'Sam Jones')
        self.assertEqual(result['article_targets'],['Bournemouth'])

    def test_enrichment_run(self):
        import tempfile
        from contextlib import chdir
        from pathlib import Path
        from unittest.mock import patch
        import article_enrich
        url='https://publisher.test/transfer'
        text='Bournemouth are tracking defender Vitor Reis ahead of the January transfer window.'
        row=dict(self.row,url=url,kind='transfer')
        def fetch(address,limit):
            if address.endswith('robots.txt'):
                return 'User-agent: *\nAllow: /'
            if address==url:
                return '<article><p>'+text+'</p></article>'
            raise OSError('roster unavailable')
        with tempfile.TemporaryDirectory() as d,chdir(d),patch.object(article_enrich,'fetch',fetch), \
                patch.object(article_enrich,'safe',return_value=True),patch.object(article_enrich.time,'sleep'):
            Path('data.json').write_text(json.dumps({'items':[row,row]}))
            article_enrich.main()
            cache=Path('article-cache.json').read_text()
            data=Path('data.json').read_text()
            self.assertNotIn(text,cache+data)
            self.assertEqual(json.loads(cache)[url]['article_targets'],['Bournemouth'])
            self.assertEqual(json.loads(data)['article_extraction_summary']['attempted_this_run'],1)
            for article in json.loads(data)['items']:
                self.assertEqual(article['possible_players'],['Vitor Reis'])

class FeedCoverage(unittest.TestCase):
    def test_publisher_labels_and_club_scope(self):
        from collect import FEEDS, feed_key, story_clubs
        from league_desks import WITNESS
        self.assertEqual(len(WITNESS),11)
        for slug,club in WITNESS:
            url='https://sportwitness.co.uk/category/premier-league/'+slug+'/feed/'
            labels=[name for name,_,link in FEEDS if feed_key(link)==feed_key(url)]
            self.assertEqual(labels,['Sport Witness'])
            self.assertEqual(story_clubs('Defender set to join in January',url,True),[club])
            self.assertNotIn(club,story_clubs('Napoli sign Roma forward',url,True))

    def test_report_gain_counts_urls_once(self):
        from unittest.mock import patch
        from check_sources import coverage_gain
        from article_url import article_key
        desk=('Example','https://example.test/arsenal/feed/','Arsenal')
        row=dict(title='Arsenal sign Joe Example',kind='transfer',url='https://example.test/a',club='Arsenal')
        rows=[row,dict(row,url=row['url']+'?utm_source=x'),dict(row,url='https://example.test/b'),
              dict(row,url='https://example.test/c',title='Club announces ticket prices')]
        with patch('check_sources.fetch',return_value=(rows,dict(status='reachable',freshness='recent'))):
            self.assertEqual(coverage_gain(desk,{article_key(row['url'])})[-4:],('relevant',2,'additional',1))

    def test_snapshot_without_confirmed_origin(self):
        from datetime import datetime, timezone
        from club_snapshots import build
        row=dict(title='Vitor Reis transfer update', player_evidence=['structured_article'],
                 possible_players=['Vitor Reis'],url='https://example.test/transfer',club='Bournemouth',
                 kind='transfer',language='English',date=datetime.now(timezone.utc).isoformat(),source='Example')
        links={row['url']:dict(player='Vitor Reis',target_headline=norm(row['title']),
                               article_targets=['Everton','Bournemouth'])}
        feed=build({'items':[row]},article_links=links)
        report=feed['bournemouth']['items'][0]
        self.assertEqual(report['to_clubs'],['Bournemouth','Everton'])
        self.assertEqual(report['relationship_evidence'],'publisher_article')
        self.assertIsNone(report['from_club'])
        self.assertNotIn('target_headline',report)
        self.assertFalse(feed.get('everton',{}).get('items'))
