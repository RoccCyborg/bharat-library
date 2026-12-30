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
            'source': {'title': 'Test source', 'url': '', 'licence': 'CC BY 4.0'},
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
                {'ref': '1.1', 'dev': 'पहला', 'iast': 'pahala'},
                {'ref': '1.2', 'dev': 'दूसरा', 'iast': 'dūsarā'},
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
        self.assertTrue(any('verses.jsonl unreadable' in e for e in check(self.pack)))

    def test_non_object_verse_is_reported(self):
        self.write_manifest(verse_count=1, chapters=[{'key': '1', 'count': 1}])
        self.write_verses(['not an object'])
        self.assertTrue(any('must be a JSON object' in e for e in check(self.pack)))

    def test_invalid_verse_json_is_reported(self):
        self.write_manifest(verse_count=1, chapters=[{'key': '1', 'count': 1}])
        (self.pack / 'verses.jsonl').write_text('{broken\n', encoding='utf-8')
        self.assertTrue(any('not valid JSON' in e for e in check(self.pack)))

    def test_verse_ref_and_dev_must_be_non_empty_strings(self):
        self.write_manifest(verse_count=1, chapters=[{'key': '1', 'count': 1}])
        self.write_verses([{'ref': '', 'dev': 'text', 'iast': 'text'}])
        self.assertTrue(any('non-empty string ref and dev' in e for e in check(self.pack)))

    def test_iast_must_be_string(self):
        self.write_manifest(verse_count=1, chapters=[{'key': '1', 'count': 1}])
        self.write_verses([{'ref': '1.1', 'dev': 'text', 'iast': 7}])
        self.assertTrue(any('iast must be a string' in e for e in check(self.pack)))

    def test_duplicate_refs_are_reported(self):
        self.write_manifest()
        self.write_verses([
            {'ref': '1.1', 'dev': 'पहला', 'iast': 'pahala'},
            {'ref': '1.1', 'dev': 'दूसरा', 'iast': 'dūsarā'},
        ])
        self.assertTrue(any('duplicate ref 1.1' in e for e in check(self.pack)))

    def test_chapter_keys_must_be_unique_non_empty_strings(self):
        self.write_manifest(chapters=[
            {'key': '', 'count': 1},
            {'key': '1', 'count': 1},
            {'key': '1', 'count': 0},
        ])
        self.write_verses()
        errors = check(self.pack)
        self.assertTrue(any('key must be a non-empty string' in e for e in errors))
        self.assertTrue(any('duplicate chapter key' in e for e in errors))

    def test_chapter_name_must_be_string(self):
        self.write_manifest(chapters=[{'key': '1', 'count': 2, 'name': 42}])
        self.write_verses()
        self.assertTrue(any('name must be a string' in e for e in check(self.pack)))

    def test_chapter_counts_must_be_non_negative_integers(self):
        self.write_manifest(chapters=[{'key': '1', 'count': 'two'}])
        self.write_verses()
        self.assertTrue(any('count must be a non-negative integer' in e for e in check(self.pack)))

    def test_verse_chapter_must_be_declared_and_counts_must_match(self):
        self.write_manifest(chapters=[{'key': '1', 'count': 1}])
        self.write_verses([
            {'ref': '1.1', 'dev': 'पहला', 'iast': 'pahala'},
            {'ref': '2.1', 'dev': 'दूसरा', 'iast': 'dūsarā'},
        ])
        errors = check(self.pack)
        self.assertTrue(any('not declared in manifest' in e for e in errors))
        self.assertTrue(any('chapter' in e and 'count' in e for e in errors))

    def test_source_display_fields_must_be_strings(self):
        self.write_manifest(source={'title': [], 'url': 12, 'licence': 'CC BY 4.0'})
        self.write_verses()
        errors = check(self.pack)
        self.assertTrue(any('source.title must be a string' in e for e in errors))
        self.assertTrue(any('source.url must be a string' in e for e in errors))

    def test_title_must_be_string(self):
        self.write_manifest(title=['not', 'a', 'string'])
        self.write_verses()
        self.assertTrue(any('manifest title must be a non-empty string' in e for e in check(self.pack)))

    def test_deeply_nested_manifest_json_is_reported(self):
        (self.pack / 'manifest.json').write_text('[' * 1500 + ']' * 1500, encoding='utf-8')
        self.assertTrue(any('manifest.json unreadable' in e for e in check(self.pack)))

    def test_deeply_nested_verse_json_is_reported(self):
        self.write_manifest(verse_count=1, chapters=[{'key': '1', 'count': 1}])
        (self.pack / 'verses.jsonl').write_text('[' * 1500 + ']' * 1500, encoding='utf-8')
        self.assertTrue(any('not valid JSON' in e for e in check(self.pack)))

    def test_oversized_integer_in_manifest_is_reported(self):
        (self.pack / 'manifest.json').write_text('{"value": ' + '9' * 5000 + '}', encoding='utf-8')
        self.assertTrue(any('manifest.json unreadable' in e for e in check(self.pack)))


if __name__ == '__main__':
    unittest.main()
