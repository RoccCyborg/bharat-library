"""Unit tests for the Bharat Library pack validator."""
import json
import tempfile
import unittest
from pathlib import Path

from tools.check_packs import check


class CheckPackTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.pack = Path(self.temp_dir.name) / 'sample-pack'
        self.pack.mkdir()

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_manifest(self, **overrides):
        manifest = {
            'id': 'sample-pack',
            'title': 'Sample Pack',
            'source': {'licence': 'CC BY 4.0'},
            'complete': True,
            'verse_count': 2,
            'chapters': [{'key': '1', 'count': 2}],
        }
        manifest.update(overrides)
        (self.pack / 'manifest.json').write_text(
            json.dumps(manifest), encoding='utf-8'
        )

    def write_verses(self, verses=None):
        if verses is None:
            verses = [
                {'ref': '1.1', 'dev': 'पहला'},
                {'ref': '1.2', 'dev': 'दूसरा'},
            ]
        (self.pack / 'verses.jsonl').write_text(
            ''.join(json.dumps(v, ensure_ascii=False) + '\n' for v in verses),
            encoding='utf-8',
        )

    def test_valid_pack_has_no_errors(self):
        self.write_manifest()
        self.write_verses()
        self.assertEqual(check(self.pack), [])

    def test_missing_manifest_is_reported(self):
        self.write_verses()
        self.assertTrue(any('manifest.json unreadable' in e for e in check(self.pack)))

    def test_invalid_manifest_json_is_reported(self):
        (self.pack / 'manifest.json').write_text('{broken', encoding='utf-8')
        self.assertTrue(any('manifest.json unreadable' in e for e in check(self.pack)))

    def test_manifest_must_be_object(self):
        (self.pack / 'manifest.json').write_text('[]', encoding='utf-8')
        self.assertIn('manifest.json must contain a JSON object', check(self.pack))

    def test_missing_verses_file_is_reported(self):
        self.write_manifest()
        errors = check(self.pack)
        self.assertTrue(any('verses.jsonl unreadable' in e for e in errors))

    def test_non_object_verse_is_reported(self):
        self.write_manifest(verse_count=1, chapters=[{'key': '1', 'count': 1}])
        self.write_verses(['not an object'])
        self.assertTrue(any('must be a JSON object' in e for e in check(self.pack)))

    def test_invalid_verse_json_is_reported(self):
        self.write_manifest(verse_count=1, chapters=[{'key': '1', 'count': 1}])
        (self.pack / 'verses.jsonl').write_text('{broken\n', encoding='utf-8')
        self.assertTrue(any('not JSON' in e for e in check(self.pack)))

    def test_verse_ref_and_dev_must_be_non_empty_strings(self):
        self.write_manifest(verse_count=1, chapters=[{'key': '1', 'count': 1}])
        self.write_verses([{'ref': '', 'dev': 'text'}])
        self.assertTrue(any('non-empty string ref and dev' in e for e in check(self.pack)))

    def test_duplicate_refs_are_reported(self):
        self.write_manifest()
        self.write_verses([
            {'ref': '1.1', 'dev': 'पहला'},
            {'ref': '1.1', 'dev': 'दूसरा'},
        ])
        self.assertTrue(any('duplicate ref 1.1' in e for e in check(self.pack)))

    def test_chapters_must_be_list_of_objects_with_integer_counts(self):
        self.write_manifest(chapters=[{'key': '1', 'count': 'two'}])
        self.write_verses()
        errors = check(self.pack)
        self.assertTrue(any('count must be a non-negative integer' in e for e in errors))

    def test_source_must_be_object(self):
        self.write_manifest(source=[])
        self.write_verses()
        self.assertTrue(any('source must be an object' in e for e in check(self.pack)))


if __name__ == '__main__':
    unittest.main()
