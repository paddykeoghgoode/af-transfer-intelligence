import unittest
from datetime import datetime, timezone
from club_snapshots import build, explicit_named_targets

class NamedRouteTests(unittest.TestCase):
    def row(self,title,**extra):
        return dict(dict(title=title,url='https://example.com/transfer',club='Manchester United',source='Example',language='English',kind='transfer',date=datetime.now(timezone.utc).isoformat(),possible_players=['Roberto Fernandez']),**extra)
    def registry(self,club='RCD Espanyol'):
        return {'roberto fernandez':{'identity_status':'verified','display_name':'Roberto Fernandez','authoritative_identities':{'fpl:2026-27:123':{'name':'Roberto Fernandez','player_id':'fpl:2026-27:123','aliases':['Roberto Fernandez'],'current_club':club,'source':'official_fpl','observed_at':datetime.now(timezone.utc).isoformat()}}}}
    def test_multiple_targets_with_current_club(self):
        item=build({'items':[self.row('Manchester United and Chelsea are keeping tabs on Roberto Fernandez')]},self.registry())['manchester-united']['items'][0]
        self.assertEqual(item['from_club'],'RCD Espanyol')
        self.assertEqual(item['to_clubs'],['Chelsea','Manchester United'])
        self.assertIsNone(item['to_club'])
    def test_missing_current_not_guessed(self):
        item=build({'items':[self.row('Manchester United keen on signing Roberto Fernandez')]})['manchester-united']['items'][0]
        self.assertEqual(item['to_club'],'Manchester United')
        self.assertIsNone(item['from_club'])
    def test_original_description_target(self):
        row=self.row('Manchester United transfer news: Spanish striker update',snippet_type='publisher_description',snippet='Manchester United are keeping tabs on Espanyol striker Roberto Fernandez. Chelsea are interested in signing another player.')
        self.assertEqual(explicit_named_targets(row,'Roberto Fernandez'),{'Manchester United':'publisher_description'})
        row['snippet_type']='generated'
        self.assertEqual(explicit_named_targets(row,'Roberto Fernandez'),{})
    def test_negative_and_opinion(self):
        for title in ['Manchester United not interested in signing Roberto Fernandez','Pundit urges Manchester United to sign Roberto Fernandez','Manchester United monitoring Roberto Fernandez instead of another striker','Manchester United tracking another striker after Roberto Fernandez injury']:
            self.assertEqual(explicit_named_targets(self.row(title),'Roberto Fernandez'),{},title)
    def test_self_route(self):
        item=build({'items':[self.row('Manchester United keen on signing Roberto Fernandez')]},self.registry('Man Utd'))['manchester-united']['items'][0]
        self.assertEqual(item['to_clubs'],[])
        self.assertIsNone(item['to_club'])
    def test_player_first_phrase(self):
        self.assertEqual(explicit_named_targets(self.row('Roberto Fernandez heavily linked with a potential move to FC Bayern Munich'),'Roberto Fernandez'),{'Bayern Munich':'headline_explicit'})
    def test_pursuit_and_loan_coverage(self):
        for title in [
            'Manchester United in pole position to sign Roberto Fernandez',
            'Manchester United line up loan move for Roberto Fernandez',
            'Manchester United make enquiries over revival of Roberto Fernandez transfer deal',
            'Manchester United have been handed fresh encouragement in their pursuit of Roberto Fernandez',
            'Manchester United could have an opportunity to sign Espanyol striker Roberto Fernandez',
        ]:
            self.assertEqual(explicit_named_targets(self.row(title),'Roberto Fernandez'),{'Manchester United':'headline_explicit'},title)
        self.assertEqual(explicit_named_targets(self.row('Manchester United look to sign their next Roberto Fernandez'),'Roberto Fernandez'),{})

    def test_enquiry_and_named_target_apply_to_both_teams(self):
        for title in [
            'Man Utd react to Bayern Munich enquiry for Roberto Fernandez transfer',
            "Roberto Fernandez 'targeted by Bayern Munich' as Man United exit talks initiated",
            'Roberto Fernandez a shock Bayern Munich transfer target',
            'Bayern Munich make contact to sign Man Utd star Roberto Fernandez',
            'Bayern Munich weighing up move for Roberto Fernandez from Manchester United',
        ]:
            rows=[self.row(title,club=c) for c in ('Manchester United','Bayern Munich')]
            feeds=build({'items':rows},self.registry('Man Utd'))
            for slug,direction in [('manchester-united','departure'),('bayern-munich','arrival')]:
                item=feeds[slug]['items'][0]
                self.assertEqual(item['direction'],direction,title)
                self.assertEqual(item['to_club'],'Bayern Munich',title)

    def test_context_and_unrelated_players(self):
        from club_snapshots import player_name
        claim=next(iter(self.registry()['roberto fernandez']['authoritative_identities'].values()))
        row=self.row('Roberto Fernandez targeted by Bayern Munich',player_identity=claim,
                     snippet='Harry Kane is injured and his club need cover.')
        self.assertEqual(player_name(row),'Roberto Fernandez')
        for title in ['Bayern deny interest after Roberto Fernandez ruled out',
                      'Roberto Fernandez not targeted by Bayern Munich',
                      'Is Roberto Fernandez a Bayern Munich transfer target?']:
            self.assertFalse(explicit_named_targets(self.row(title),'Roberto Fernandez'))
        title='Liverpool rekindle interest in Roberto Fernandez as Man Utd weigh up move for German defender'
        items=[self.row(title,club=c,player_identity=claim,identity_evidence='official_roster_name_match')
               for c in ('Manchester United','Liverpool')]
        feeds=build({'items':items},self.registry())
        self.assertFalse(feeds['manchester-united']['items'][0].get('player_id'))
        self.assertFalse(feeds['manchester-united']['items'][0].get('player_candidate'))
        self.assertEqual(feeds['liverpool']['items'][0]['player_candidate'],'Roberto Fernandez')
        self.assertFalse(build({'items':[self.row('Forward wants to leave Aston Villa')]})['manchester-united']['items'])

    def test_transfer_headlines_missed_by_generic_news(self):
        from collect import is_transfer
        for title in ['Man Utd reach decision on selling striker to Bayern',
                      'Bayern Munich weighing up move for Marcus Rashford from Manchester United',
                      "Manchester United held talks with Fulham defender's agent"]:
            self.assertTrue(is_transfer(title),title)
        self.assertFalse(is_transfer('Manchester United held talks with the local council'))

    def test_window_interest_and_departure(self):
        from collect import is_transfer
        from club_snapshots import classify
        for phrase in ('considering move for','ready to reignite interest in','remain keen on January move for'):
            title='Manchester United '+phrase+' Roberto Fernandez'
            self.assertTrue(is_transfer(title))
            self.assertEqual(classify(self.row(title))[0],'arrival')
            self.assertEqual(set(explicit_named_targets(self.row(title),'Roberto Fernandez')),{'Manchester United'})
        title='Roberto Fernandez wants Manchester United exit in January'
        self.assertTrue(is_transfer(title))
        self.assertEqual(classify(self.row(title))[0],'departure')
        for title in ('Club wants more games in January','Villa cup exit in January',
                      'United considering tactical move for derby','Fans want a win in January'):
            self.assertFalse(is_transfer(title),title)
        for word in ('deny','ruled out'):
            row=self.row('Man Utd '+word+' renewed interest in Roberto Fernandez')
            self.assertFalse(explicit_named_targets(row,'Roberto Fernandez'))

    def test_backlog_keeps_latest_instant_across_timezones(self):
        from collect import retain_reports
        title='Man Utd considering move for Roberto Fernandez'
        old=self.row(title,kind='news',date='2026-12-26T14:00:00+05:00',url='https://example.org/old')
        new=dict(old,date='2026-12-26T10:00:00Z',url='https://example.org/new')
        news=dict(old,title='Team sheet',date='2026-12-26T11:00:00Z')
        out=retain_reports([old,news,new])
        self.assertEqual([x['title'] for x in out],['Team sheet',title])
        self.assertEqual(out[1]['url'],new['url'])
        self.assertEqual(retain_reports([news,new],1)[0]['kind'],'transfer')
        self.assertEqual(new['kind'],'news')

    def test_short_name_requires_transfer_context(self):
        from club_snapshots import player_name, classify
        row=self.row('Garnacho wants to leave Villa in January',club='Aston Villa',possible_players=[])
        self.assertEqual(classify(row)[0],'departure')
        self.assertEqual(player_name(row),'Alejandro Garnacho')
        row.update(title='Man Utd considering move for Bassey',snippet='Marcus Rashford missed training')
        self.assertEqual(player_name(row),'Calvin Bassey')
        row.update(title='United beat rivals after Rashford injury',snippet='')
        self.assertFalse(player_name(row))
        row.update(title='Man Utd considering move for Bassey and Chelsea bid for Garnacho')
        self.assertFalse(player_name(row))

class WireExamples(unittest.TestCase):
    def test_talks_and_positions(self):
        from club_snapshots import description_membership, reported_position, player_name
        row=dict(title='Milan open talks to sign Amad Diallo',snippet_type='publisher_description',
                 snippet='AC Milan have opened talks with Manchester United over a January move for winger Amad Diallo.')
        self.assertEqual(explicit_named_targets(row,'Amad Diallo'),{'AC Milan':'headline_explicit'})
        self.assertEqual(explicit_named_targets(dict(row,title='January update'),'Amad Diallo'),{'AC Milan':'publisher_description'})
        row.update(title='Everton explore January move',snippet='Everton are reportedly pushing to sign Nottingham Forest right-back Ola Aina as David Moyes looks to strengthen his defence.')
        self.assertEqual(description_membership(row,'Ola Aina'),'Nottingham Forest')
        self.assertEqual(reported_position(row,'Ola Aina'),'DF')
        self.assertIsNone(reported_position(row,'David Moyes'))
        self.assertEqual(explicit_named_targets(row,'Ola Aina'),{'Everton':'publisher_description'})
        self.assertFalse(player_name(dict(title='Arsenal eye £83m Rated Nusa Alternative',possible_players=['Rated Nusa Alternative'])))
        self.assertFalse(explicit_named_targets(dict(title='Milan deny they opened talks to sign Amad Diallo'),'Amad Diallo'))

    def test_talks_reach_both_clubs_and_keep_squad_position(self):
        stamp=datetime.now(timezone.utc).isoformat()
        identity=dict(source='official_fpl',name='Amad Diallo',player_id='fpl:2026-27:123',
                      current_club='Manchester United',observed_at=stamp,position='MF')
        row=dict(title='Milan open talks to sign Amad Diallo',url='https://example.com/transfer',
                 club='AC Milan',source='Example',language='English',kind='transfer',date=stamp,
                 possible_players=['Amad Diallo'],player_identity=identity,identity_evidence='official_roster_name_match',
                 snippet='AC Milan have opened talks with Manchester United over a January move for winger Amad Diallo.',
                 snippet_type='publisher_description')
        feeds=build({'items':[row]})
        for team,direction in [('ac-milan','arrival'),('manchester-united','departure')]:
            card=feeds[team]['items'][0]
            self.assertEqual((card['from_club'],card['to_club'],card['direction'],card['player_position']),
                             ('Manchester United','AC Milan',direction,'MF'))
