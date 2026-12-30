"""Check every pack before it is merged: whole, licensed, well-formed.

  python3 tools/check_packs.py [packs_dir]
"""
import json
import sys
from pathlib import Path

OPEN = ('public domain', 'cc0', 'cc by', 'unlicense', 'mit')


def _load_json(text: str):
    """Parse JSON while converting pathological input failures into validation errors."""
    return json.loads(text)


def check(d: Path) -> list[str]:
    """Return validation errors for one pack without crashing on malformed input."""
    errs = []
    try:
        m = _load_json((d / 'manifest.json').read_text(encoding='utf-8'))
    except (OSError, UnicodeError, ValueError, RecursionError) as e:
        return [f'manifest.json unreadable: {e}']

    if not isinstance(m, dict):
        return ['manifest.json must contain a JSON object']

    pack_id = m.get('id')
    if not isinstance(pack_id, str) or not pack_id.strip():
        errs.append('manifest id must be a non-empty string')
    elif pack_id != d.name:
        errs.append(f'id {pack_id!r} must equal the folder name')

    title = m.get('title')
    if not isinstance(title, str) or not title.strip():
        errs.append('manifest title must be a non-empty string')

    source = m.get('source')
    if not isinstance(source, dict):
        errs.append('manifest source must be an object')
        source = {}
    for field in ('title', 'url'):
        value = source.get(field)
        if value is not None and not isinstance(value, str):
            errs.append(f'source.{field} must be a string when present')
    lic = source.get('licence', '')
    if not isinstance(lic, str):
        errs.append(f'licence must be a string: {lic!r}')
        lic = ''
    if not any(o in lic.lower() for o in OPEN):
        errs.append(f'licence not open or missing: {lic!r}')

    if m.get('complete') is not True:
        errs.append('complete must be true — only whole texts are published')

    verse_count = m.get('verse_count')
    if isinstance(verse_count, bool) or not isinstance(verse_count, int) or verse_count < 0:
        errs.append(f'verse_count must be a non-negative integer: {verse_count!r}')

    chapters = m.get('chapters')
    chapter_counts = {}
    chapters_valid = isinstance(chapters, list)
    if not chapters_valid:
        errs.append('chapters must be a list')
    else:
        for i, chapter in enumerate(chapters, 1):
            if not isinstance(chapter, dict):
                errs.append(f'chapters item {i}: must be an object')
                chapters_valid = False
                continue
            key = chapter.get('key')
            if not isinstance(key, str) or not key.strip():
                errs.append(f'chapters item {i}: key must be a non-empty string')
                chapters_valid = False
            elif key in chapter_counts:
                errs.append(f'chapters item {i}: duplicate chapter key {key!r}')
                chapters_valid = False
            else:
                chapter_counts[key] = 0

            name = chapter.get('name')
            if name is not None and not isinstance(name, str):
                errs.append(f'chapters item {i}: name must be a string when present')
                chapters_valid = False

            count = chapter.get('count')
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                errs.append(f'chapters item {i}: count must be a non-negative integer')
                chapters_valid = False

    try:
        verse_lines = (d / 'verses.jsonl').read_text(encoding='utf-8').splitlines()
    except (OSError, UnicodeError) as e:
        errs.append(f'verses.jsonl unreadable: {e}')
        return errs

    refs, n = set(), 0
    for i, line in enumerate(verse_lines, 1):
        if not line.strip():
            continue
        n += 1
        try:
            v = _load_json(line)
        except (ValueError, RecursionError):
            errs.append(f'verses.jsonl line {i}: not valid JSON')
            continue
        if not isinstance(v, dict):
            errs.append(f'verses.jsonl line {i}: must be a JSON object')
            continue

        ref, dev, iast = v.get('ref'), v.get('dev'), v.get('iast')
        if not isinstance(ref, str) or not ref.strip() or not isinstance(dev, str) or not dev.strip():
            errs.append(f'verses.jsonl line {i}: needs non-empty string ref and dev')
            continue
        if not isinstance(iast, str):
            errs.append(f'verses.jsonl line {i}: iast must be a string')
        if ref in refs:
            errs.append(f'verses.jsonl line {i}: duplicate ref {ref}')
        refs.add(ref)

        chapter = v.get('chapter')
        if chapter is None or chapter == '':
            chapter = ref.rsplit('.', 1)[0] if '.' in ref else '1'
        elif not isinstance(chapter, str) or not chapter.strip():
            errs.append(f'verses.jsonl line {i}: chapter must be a non-empty string when present')
            continue

        if chapters_valid:
            if chapter not in chapter_counts:
                errs.append(f'verses.jsonl line {i}: chapter {chapter!r} is not declared in manifest')
            else:
                chapter_counts[chapter] += 1

    if isinstance(verse_count, int) and not isinstance(verse_count, bool) and n != verse_count:
        errs.append(f'verse_count {verse_count} but {n} verses')

    if chapters_valid:
        for chapter in chapters:
            key, expected = chapter.get('key'), chapter.get('count')
            if isinstance(key, str) and key in chapter_counts and isinstance(expected, int) and not isinstance(expected, bool):
                actual = chapter_counts[key]
                if actual != expected:
                    errs.append(f'chapter {key!r} count {expected} but {actual} verses')
        if sum(c.get('count', 0) for c in chapters if isinstance(c, dict)
               and isinstance(c.get('count'), int) and not isinstance(c.get('count'), bool)) != n:
            errs.append('chapter counts do not add up to the verses')
    return errs


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else 'packs')
    try:
        if not root.is_dir():
            print(f'packs directory not found or not a directory: {root}')
            sys.exit(1)
        packs = sorted(p for p in root.iterdir() if p.is_dir())
    except OSError as e:
        print(f'cannot list packs directory {root}: {e}')
        sys.exit(1)

    bad = 0
    for d in packs:
        for e in check(d):
            print(f'{d.name}: {e}')
            bad += 1
    print(f'{len(packs)} packs, {bad} problems')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
