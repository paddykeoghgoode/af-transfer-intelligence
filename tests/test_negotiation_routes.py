import unittest
from club_snapshots import negotiation_targets

class NegotiationTests(unittest.TestCase):
    def targets(self, text, title='January transfer news', club='Inter Milan', source='wikipedia_squad'):
        return negotiation_targets(dict(title=title,snippet=text,snippet_type='publisher_description',
            player_identity=dict(source=source,name='Benjamin Pavard',current_club=club)), 'Benjamin Pavard')

    def test_conflicting_clubs_and_denials(self):
        line='Manchester United allegedly open discussions regarding a potential deal for Inter Milan defender Benjamin Pavard.'
        self.assertEqual(self.targets(line),{'Manchester United':'publisher_description'})
        for title in ['Deal off', 'Club denies talks', 'Pavard should sign', 'Pavard alternative', 'United move?']:
            self.assertFalse(self.targets(line,title))
        self.assertFalse(self.targets(line,club='Liverpool'))
        self.assertFalse(self.targets(line,source='article'))
        self.assertFalse(self.targets(line.replace('Pavard','Pavard replacement')))
        self.assertFalse(self.targets('Liverpool deny this. '+line))

    def test_explicit_competing_buyers(self):
        line='Manchester United are reportedly battling with Arsenal and Tottenham Hotspur over a deal to sign Inter Milan defender Benjamin Pavard.'
        self.assertEqual(set(self.targets(line)),{'Manchester United','Arsenal','Tottenham'})
        self.assertFalse(self.targets(line.replace('Arsenal','an unnamed club')))
