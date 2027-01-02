import unittest
from datetime import datetime, timezone

from club_snapshots import (build, description_membership, explicit_named_targets,
                            summary_subject, transfer_relationship, player_name)
from collect import is_transfer, retain_reports


class TransferMapping(unittest.TestCase):
    def test_interested_club_is_the_one_tied_to_the_player(self):
        for name, title, teams in [
            ('Benjamin Pavard', 'Man Utd open talks to bring Benjamin Pavard to Old Trafford', ['Manchester United']),
            ('Lamine Camara', 'Liverpool win Lamine Camara battle after Chelsea transfer collapse', ['Liverpool']),
            ('Lamine Camara', 'Monaco’s Lamine Camara favours Liverpool switch', ['Liverpool']),
            ('Leif Davis', 'Nottingham Forest table £20m+ bid to sign Leif Davis alongside Araujo', ['Nottingham Forest']),
            ('Harvey Elliott', 'Hull City launch transfer bid for Liverpool forward Harvey Elliott', ['Hull City']),
            ('Kenan Yıldız', 'Arsenal make progress in talks with Kenan Yildiz, hope to beat PSG', ['Arsenal']),
            ('Amad Diallo', 'Manchester United’s Amad Diallo keen on Amorim reunion at Milan', ['AC Milan']),
            ('Rio Ngumoha', 'Bayern contact Liverpool about signing Rio Ngumoha', ['Bayern Munich']),
            ('John Stones', 'Everton lead race to re-sign John Stones from Inter Milan', ['Everton']),
            ('David Raum', 'Man Utd hold talks with agent of David Raum over January move', ['Manchester United']),
            ('Jack Moylan', 'West Ham prepare second bid for Jack Moylan as Cardiff fight to keep him', ['West Ham']),
            ('Paul Wanner', 'Liverpool, Manchester United, Barcelona vying for Paul Wanner', ['Liverpool','Manchester United','Barcelona']),
        ]:
            with self.subTest(title=title):
                self.assertEqual(set(explicit_named_targets({'title': title},name)),set(teams))

    def test_skip_denials_and_other_subjects(self):
        for title in ['Marcus Rashford to Bayern Munich speculation shut down by manager',
                      'Liverpool deny talks to sign Marcus Rashford',
                      'Arsenal have not made an offer for Marcus Rashford',
                      'Real Madrid have made an offer for Harry Kane after Marcus Rashford injury',
                      'Pundit urges Arsenal to make a bid for Marcus Rashford',
                      'Should Liverpool make an offer for Marcus Rashford?',
                      'Gary Neville feels Marcus Rashford move to Bayern Munich could be good for Man United']:
            self.assertFalse(explicit_named_targets({'title':title},'Marcus Rashford'),title)

    def test_alias_requires_verified_context(self):
        row=dict(title='Amad linked with Amorim reunion at AC Milan',
                 player_identity=dict(name='Amad Diallo',source='official_fpl',aliases=['Amad']),
                 snippet='Manchester United winger Amad Diallo remains a target.',
                 snippet_type='publisher_description')
        self.assertEqual(explicit_named_targets(row,'Amad Diallo'),{'AC Milan':'headline_explicit'})
        self.assertFalse(explicit_named_targets(dict(row,snippet_type='generated'),'Amad Diallo'))
        self.assertFalse(explicit_named_targets(dict(row,snippet='Other news'),'Amad Diallo'))

    def test_conflicting_parent_club_is_not_a_loan_club_sale(self):
        row=dict(title='Roma want to sign Chelsea winger',club='Chelsea',
                 player_identity=dict(name='Alejandro Garnacho Ferreyra',aliases=['Alejandro Garnacho'],
                                      current_club='Aston Villa',source='official_fpl'),
                 snippet_type='publisher_description',
                 snippet='Roma are exploring a January move to sign Alejandro Garnacho from Chelsea.')
        item=dict(player_name='Alejandro Garnacho Ferreyra',direction='unclassified')
        self.assertFalse(transfer_relationship(row,item)['to_clubs'])

    def test_second_target_does_not_replace_first_bid(self):
        row=dict(title='Everton submit bid to Forest for Aina',language='English',
                 snippet_type='publisher_description',possible_players=['Roberto Fernandez'],
                 snippet='Everton have submitted an offer to sign Nottingham Forest right-back Ola Aina, as they also push to sign Espanyol striker Roberto Fernandez.')
        names={'ola aina':{'Ola Aina'},'roberto fernandez':{'Roberto Fernandez'}}
        self.assertEqual(player_name(summary_subject(row,names)),'Ola Aina')
        self.assertEqual(description_membership(row,'Ola Aina'),'Nottingham Forest')

    def test_former_club_and_generated_snippet_are_not_membership(self):
        for prefix in ('former ', 'ex-', 'on loan from '):
            self.assertIsNone(description_membership(dict(snippet=prefix+'Chelsea winger John Doe'),'John Doe'))
        self.assertIsNone(description_membership(dict(snippet_type='generated',snippet='Chelsea winger John Doe'),'John Doe'))

    def test_recover_news_and_explicit_origin(self):
        title='Everton explore January move for 30-year-old PL ace after submitting opening proposal'
        self.assertTrue(is_transfer(title))
        row=dict(title=title,kind='news',url='https://example.org/transfer-example',club='Everton',
                 date=datetime.now(timezone.utc).isoformat(),language='English',source='Example')
        self.assertEqual(retain_reports([row])[0]['kind'],'transfer')
        item=dict(player_name='Darwin Núñez',direction='unclassified')
        story=dict(row,title='Darwin Nunez reaches decision on joining Man Utd from Al-Hilal in January')
        links=transfer_relationship(story,item)
        self.assertEqual((links['from_club'],links['to_club']),('Al-Hilal','Manchester United'))
        story.update(kind='transfer',club='Manchester United',title='Man Utd keen on signing Paris FC wonderkid',
                     snippet_type='publisher_description',possible_players=['Mohamed Sylla'],
                     snippet='Manchester United have entered the race to sign Paris FC teenage centre-back Mohamed Sylla.')
        card=build({'items':[story]})['manchester-united']['items'][0]
        self.assertEqual((card['from_club'],card['to_club']),('Paris FC','Manchester United'))
