"""Check every pack before it is merged: whole, licensed, well-formed.

  python3 tools/check_packs.py [packs_dir]
"""
import json
import sys
from pathlib import Path

OPEN = ('public domain', 'cc0', 'cc by', 'unlicense', 'mit')


def check(d: Path) -> list[str]:
    """Return validation errors for one pack without crashing on bad input."""
    errs = []
    try:
        manifest_text = (d / 'manifest.json').read_text(encoding='utf-8')
        m = json.loads(manifest_text)
    except (OSError, UnicodeError, json.JSONDecodeError) as e:
        return [f'manifest.json unreadable: {e}']

    if not isinstance(m, dict):
        return ['manifest.json must contain a JSON object']

    for k in ('id', 'title'):
        if not m.get(k):
            errs.append(f'manifest missing {k}')
    if m.get('id') != d.name:
        errs.append(f'id {m.get("id")!r} must equal the folder name')

    source = m.get('source')
    if not isinstance(source, dict):
        lic = ''
        errs.append('manifest source must be an object')
    else:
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
    chapter_total = 0
    chapters_valid = isinstance(chapters, list)
    if not chapters_valid:
        errs.append('chapters must be a list')
    else:
        for i, chapter in enumerate(chapters, 1):
            if not isinstance(chapter, dict):
                errs.append(f'chapters item {i}: must be an object')
                chapters_valid = False
                continue
            count = chapter.get('count')
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                errs.append(f'chapters item {i}: count must be a non-negative integer')
                chapters_valid = False
            else:
                chapter_total += count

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
            v = json.loads(line)
        except json.JSONDecodeError:
            errs.append(f'verses.jsonl line {i}: not JSON')
            continue
        if not isinstance(v, dict):
            errs.append(f'verses.jsonl line {i}: must be a JSON object')
            continue

        ref, dev = v.get('ref'), v.get('dev')
        if not isinstance(ref, str) or not ref.strip() or not isinstance(dev, str) or not dev.strip():
            errs.append(f'verses.jsonl line {i}: needs non-empty string ref and dev')
            continue
        if ref in refs:
            errs.append(f'verses.jsonl line {i}: duplicate ref {ref}')
        refs.add(ref)

    if isinstance(verse_count, int) and not isinstance(verse_count, bool) and n != verse_count:
        errs.append(f'verse_count {verse_count} but {n} verses')
    if chapters_valid and chapter_total != n:
        errs.append('chapter counts do not add up to the verses')
    return errs


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else 'packs')
    if not root.is_dir():
        print(f'packs directory not found or not a directory: {root}')
        sys.exit(1)
    bad = 0
    packs = sorted(p for p in root.iterdir() if p.is_dir())
    for d in packs:
        for e in check(d):
            print(f'{d.name}: {e}')
            bad += 1
    print(f'{len(packs)} packs, {bad} problems')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
