import unittest

from article_enrich import intro_target
from club_snapshots import named_objects, object_subject, learned_membership, roster_key
from collect import off_topic_transfer


class ReportEvidence(unittest.TestCase):
    def test_primary(self):
        row = dict(title='Everton submit an offer for a defender', language='English',
                   snippet_type='publisher_description',
                   snippet='Everton have submitted an offer to sign Nottingham Forest right-back Ola Aina, as they also push to sign Espanyol striker Roberto Fernandez.',
                   player_identity={'name':'Roberto Fernandez','id':'stale'}, possible_players=['Roberto Fernandez'])
        index = {'ola aina':{'Ola Aina'}, 'roberto fernandez':{'Roberto Fernandez'}}
        result = object_subject(row, named_objects(row,index))
        self.assertEqual(result['possible_players'], ['Ola Aina'])
        self.assertNotIn('player_identity',result)

    def test_pair(self):
        row = dict(title='Southampton submit enquiry',language='English',snippet_type='publisher_description',
                   snippet='Southampton are reportedly interested in strikers Daniel Jebbison and Andri Gudjohnsen as they look to strengthen their squad in the January window.')
        index = {'daniel jebbison':{'Daniel Jebbison'},'andri gudjohnsen':{'Andri Gudjohnsen'}}
        self.assertEqual(named_objects(row,index), [(name,['Southampton']) for name in ['Daniel Jebbison','Andri Gudjohnsen']])
        row['title']='Southampton deny interest'
        self.assertFalse(named_objects(row,index))

    def test_membership(self):
        entry={'membership_claims':{h:dict(club='Fulham',date='2026-12-20T00:00:00+00:00',
               url='https://'+h+'/1',excerpt_key='same') for h in ('a.example','b.example')}}
        now='2026-12-23T00:00:00+00:00'
        self.assertIsNone(learned_membership(entry,now))
        entry['membership_claims']['a.example']['excerpt_key']='different'
        self.assertEqual(learned_membership(entry,now)['club'],'Fulham')
        entry['membership_reset']='2026-12-21T00:00:00+00:00'
        self.assertIsNone(learned_membership(entry,now))
        del entry['membership_reset']
        entry['wiki_memberships']={'Everton':{}}
        self.assertIsNone(learned_membership(entry,now))

    def test_intro(self):
        row=dict(language='English',title='Everton target a defender',url='https://example.org/ola-aina')
        args=(['Everton are interested in signing Ola Aina.'],{'ola aina':{'Ola Aina'}})
        self.assertTrue(intro_target(row,*args))
        self.assertIsNone(intro_target(dict(row,url='https://example.org/news'),*args))
        self.assertIsNone(intro_target(dict(row,title='Everton deny interest'),*args))
        self.assertEqual(roster_key('Andri Guðjohnsen'),roster_key('Andri Gudjohnsen'))
        self.assertTrue(off_topic_transfer({'title':'New Sunderland shop lodges bid to sell alcohol'}))
