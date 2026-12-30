import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from article_extract import extract
from transfer_research import scorecards, attach
from transfer_ledger import publish
from club_snapshots import player_name, unrelated_clause


class Research(unittest.TestCase):
    def test_outcomes(self):
        now=datetime(2026,12,27,tzinfo=timezone.utc)
        rows={str(i):dict(source='https://news.test/story',byline='writer',observed=(now-timedelta(days=66)).isoformat()) for i in range(30)}
        reviews={key:dict(completed=int(key)<12,reviewer='editor',evidence='https://club.test/news',
                          reviewed_at=(now-timedelta(days=2)).isoformat()) for key in rows}
        cards=scorecards(rows,reviews,now)
        self.assertEqual(cards['writer:news.test|writer']['percent'],40)
        self.assertLess(cards['all']['interval95'][0],40)
        reviews.pop('0')
        self.assertIsNone(scorecards(rows,reviews,now)['host:news.test']['percent'])
        self.assertEqual(scorecards(rows,{},now)['all']['pending'],30)

    def test_depth(self):
        now=datetime.now(timezone.utc)
        rows={i:dict(wiki_memberships={'a':dict(position=p,observed_at=now.isoformat())})
              for i,p in enumerate(['GK']*2+['DF']*7+['MF']*6+['FW']*3)}
        feed={'a':{'items':[dict(player_name='Candidate Name',player_id='wikidata:Q2',url='https://news.test/s',player_position='FW',direction='arrival')]}}
        attach(feed,rows,{},{},now,str,{'wikidata:Q2'})
        self.assertEqual(feed['a']['research']['depth']['FW'],3)
        self.assertEqual(feed['a']['research']['links']['FW'],['Candidate Name'])
        attach(feed,rows,{},{},now+timedelta(days=9),str,set())
        self.assertNotIn('depth',feed['a']['research'])

    def test_language(self):
        for phrase in ('hermano de','frère de','figlio di','Bruder von','filho de'):
            row=dict(title=phrase+' João Silva',possible_players=['João Silva'],player_evidence=['structured_article'])
            self.assertFalse(player_name(row))
            self.assertTrue(unrelated_clause(row,'João Silva'))
        self.assertEqual(extract('<article><p>El equipo quiere fichar al delantero Carlos López en enero.</p></article>')['player'],'Carlos López')
        self.assertIsNone(extract('<article><p>El delantero Carlos López y el defensa Juan Ruiz interesan al equipo.</p></article>')['player'])

    def test_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            publish(Path(d))
            old,new=[json.loads((Path(d)/p).read_text()) for p in ('ledger.json','ledger-expanded.json')]
            self.assertGreater(len(new['transfers']),len(old['transfers']))
            self.assertGreaterEqual(new['clubs']['2026-summer']['arsenal']['spending']['undisclosed'],1)

    def test_out_of_time_calibration(self):
        from transfer_research import calibrated_links
        now=datetime(2026,12,27,tzinfo=timezone.utc)
        rows,reviews={},{}
        for wave in range(3):
            at=now-timedelta(days=70*(2-wave))
            for i in range(30 if wave<2 else 1):
                key=f"{wave}-{i}"
                rows[key]=dict(observed=at.isoformat(),review_after=(at+timedelta(days=60)).isoformat(),
                               source="https://news.test/story")
                if wave<2:
                    reviews[key]=dict(completed=i<(13 if wave==0 else 15),reviewed_at=(at+timedelta(days=61)).isoformat())
        result=calibrated_links(rows,reviews,now)
        self.assertEqual(result["2-0"]["percent"],50)
        self.assertEqual(result["2-0"]["n"],30)
        reviews["1-1"]["reviewed_at"]=now.isoformat()
        self.assertFalse(calibrated_links(rows,reviews,now))

    def test_profile_links(self):
        from club_snapshots import link_profiles, publish_history_indexes
        now=datetime.now(timezone.utc)
        claims=dict(name='John Smith',squad=dict(club='Porto',observed=now.isoformat()))
        wiki=dict(player_id='wiki:john smith|porto',name='John Smith',current_club='Porto',source='wikipedia_squad')
        player=dict(player_id='fpl:2026-27:14',player_code=963,name='John Smith',current_club='Arsenal',source='official_fpl')
        def item(identity):
            return dict(player_identity=identity,player_id=identity['player_id'],player_name=identity['name'],
                        club='Arsenal',kind='transfer',title='John Smith linked with a move',
                        url='https://news.test/story',date=now.isoformat())
        with tempfile.TemporaryDirectory() as d:
            publish_history_indexes([item(player),dict(item(player),club='Fulham')],Path(d))
            archive=json.loads((Path(d)/'index.json').read_text())
            self.assertEqual(archive['players'][archive['fpl_codes']['963']]['reports'],1)
            archive['players']['test']=claims
            archive['verified_player_aliases']={'wikidata:Q2':['test']}
            items=[item(wiki),item(player),item(dict(wiki,current_club='Roma'))]
            link_profiles({'a':{'items':items}},archive,now)
            self.assertEqual([x.get('archive_profile') for x in items],['wikidata:Q2','fpl-code:963',None])
            archive['verified_player_aliases']['wikidata:Q3']=['test']
            one=item(wiki)
            link_profiles({'a':{'items':[one]}},archive,now)
            self.assertNotIn('archive_profile',one)
