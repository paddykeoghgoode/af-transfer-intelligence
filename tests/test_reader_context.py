import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from article_enrich import pending_articles
from club_snapshots import publish_history_indexes
from collect import is_transfer
from history import merge_row
from player_photos import priorities, portrait_metadata, QUANSAH_FILE
from translate import archive_translation, cache_key


class ReaderContext(unittest.TestCase):
    def test_try_another_claim_on_same_player_only(self):
        from unittest.mock import patch
        from player_photos import refresh_active
        def claim(name, rank='normal'):
            return dict(rank=rank, mainsnak=dict(datavalue=dict(value=name)))
        claims=[claim('First.jpg'), claim('Old.jpg','deprecated'), claim('Second.jpg')]
        cache={'a':dict(qid='Q1'), 'b':dict(qid='Q2')}
        entities={'Q1':dict(claims=dict(P18=claims)), 'Q2':dict(claims=dict(P18=claims[:1]))}
        photos={'First.jpg':None, 'Second.jpg':dict(filename='Second.jpg')}
        with patch('wiki_roster.api',return_value=dict(entities=entities)), patch('wiki_roster.active_photos',return_value=photos) as fetch:
            refresh_active(cache,{'Q1','Q2'})
        fetch.assert_called_once_with(['First.jpg','Second.jpg'])
        self.assertEqual(cache['a']['image_filename'],'Second.jpg')
        self.assertNotIn('photo',cache['b'])

    def test_vague_reports_are_prioritised(self):
        title = 'Pochettino hints at contract talks for Manchester United duo'
        self.assertTrue(is_transfer(title))
        first = dict(kind='transfer', language='English', title=title, url='https://news.test/1')
        other = dict(first, title='Arsenal submit bid for Joe Example', url='https://news.test/2')
        self.assertEqual(list(pending_articles([other, first], {}, 100)), [first, other])

    def test_late_translation_does_not_change_original(self):
        row = dict(language='German', title='Neuer Vertrag')
        key = cache_key('de', row['title'])
        archive_translation(row, {key:' Neuer Vertrag  '})
        self.assertNotIn('title_en', row)
        archive_translation(row, {key:'New contract'})
        self.assertEqual(row['title_en'], 'New contract')
        self.assertEqual(row['title'], 'Neuer Vertrag')
        self.assertNotIn('title_en', merge_row(row, dict(title='Neuer Spieler')))

    def test_reviewed_translation_reaches_profile(self):
        row = dict(language='German', title='Bayer wehrt Transfer-Angriff ab',
                   url='https://www.fussballtransfers.com/a4900179400118322452-bayer-wehrt-transfer-angriff-ab',
                   source='Fussball Transfers', club='Other clubs', kind='transfer',
                   possible_players=['Jarell Quansah'], player_evidence=['structured_article'],
                   date='2027-01-01T14:20:21+00:00')
        with tempfile.TemporaryDirectory() as d:
            publish_history_indexes([row], Path(d))
            page = next(Path(d).glob('players/*/1.json'))
            report = json.loads(page.read_text())['items'][0]
        self.assertEqual(report['title_en'], 'Bayer Leverkusen fend off a transfer approach')
        self.assertEqual(report['translation_source'], 'reviewed')
        self.assertNotIn('title_en', row)
        row['url'] = 'https://other.example/story'
        archive_translation(row, {})
        self.assertNotIn('title_en', row)

    def test_profile_photo_requires_matched_current_club(self):
        now = datetime.now(timezone.utc)
        pid = 'fpl:2026-27:14'
        identity = dict(player_id=pid, player_code=963, name='John Smith', current_club='Arsenal',
                        source='official_fpl', observed_at=now.isoformat())
        row = dict(player_identity=identity, club='Arsenal', kind='transfer',
                   title='John Smith linked with a move', url='https://news.test/story', date=now.isoformat())
        claim = dict(id='wikidata:Q2', club='Arsenal', date=now.isoformat())
        registry = {'john smith':dict(identity_status='verified', authoritative_identities={pid:identity},
                                      portrait_claim=claim)}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'index.json'
            def profile():
                publish_history_indexes([row], Path(d), registry)
                archive = json.loads(path.read_text())
                return archive['players'][archive['fpl_codes']['963']]
            self.assertEqual(profile()['portrait_id'],'wikidata:Q2')
            self.assertEqual(priorities(Path(d)/'empty', path), {'Q2'})
            claim['club']='Chelsea'
            self.assertNotIn('portrait_id', profile())
            claim.update(club='Arsenal',date=(now-timedelta(days=8)).isoformat())
            self.assertNotIn('portrait_id', profile())

    def test_reviewed_photo_is_bound_to_exact_file_and_player(self):
        entry = dict(qid='Q112813857', image_filename=QUANSAH_FILE.replace('_',' '))
        self.assertEqual(portrait_metadata(entry)['author_html'], 'Bryan Berlin / WikiPortraits')
        self.assertFalse(portrait_metadata(dict(entry,qid='Q2')))
        self.assertFalse(portrait_metadata(dict(entry,image_filename='Other.jpg')))
