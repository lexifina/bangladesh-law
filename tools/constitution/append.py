"""Add the Bengali text of the Constitution to constitution/bn/ and check the English text main holds.

Run from the repository root, with standard-library Python 3.10 or later:

    python -X utf8 tools/constitution/append.py --src DIR                # fetch, check, write the files
    python -X utf8 tools/constitution/append.py --src DIR --commit       # ... and commit them on HEAD
    python -X utf8 tools/constitution/append.py --src DIR --no-fetch     # use the pages already in DIR

What it does:

1. Fetches four pages of the Laws of Bangladesh site (bdlaws.minlaw.gov.bd, Legislative and Parliamentary
   Affairs Division) into DIR, unless --no-fetch: act-367.html and act-details-367.html, the English text of
   the Constitution of the People's Republic of Bangladesh, and act-957.html and act-details-957.html, its
   Bengali text (গণপ্রজাতন্ত্রী বাংলাদেশের সংবিধান). The site keeps only the current text of each law, with
   footnotes naming the Act behind each change; it gives the text no date.
2. Renders both with this repository's own builder (tools/build/parse.py and build.py): one file per Article,
   Part and Chapter headings as `##` lines, each footnote word for word at the end of the file that first
   cites it, title.md (title and preamble) and index.txt (the file order).
3. Checks that the English rendering equals constitution/ on HEAD byte for byte, so the English text main
   holds is still the site's current text. It stops if not.
4. Writes the Bengali rendering to constitution/bn/, with the English file names: an Article is named from
   its number in the Bengali contents list (৫৮ক = 58A). The two rows the Bengali list gives no number,
   the omitted Chapter IIA and Part VIA, take the name of the English row at the same place, after checking
   that row is the same omitted heading. The Bengali page prints Article 58A after Article 58 (the English
   page before it), so bn/index.txt keeps the Bengali order.
5. Checks the Bengali files against the page without the builder, as tools/build/check_repo.py does: the
   page is cut between the act's title section and the copyright section and split at the footnote list,
   tags are removed and only letters, marks and digits kept; the files, read in index.txt order, must hold
   exactly those characters (text and footnotes separately), and every Article of the English text must have
   its Bengali file.
6. Writes constitution/README.md: the act, its version (the latest amending Act the footnotes name), the
   source pages with their sha256, the retrieval date.
7. --commit: two commits on HEAD. First the Bengali text, as build.py commits a law: author the site,
   dated noon in Dhaka on the retrieval day, `In-force:` that day. Then constitution/README.md and this
   tool. Committer Lexifina, dated the time of committing, never earlier than HEAD's committer date.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'tools' / 'build'))
import build as B  # noqa: E402
import check_repo as C  # noqa: E402
import parse as P  # noqa: E402

SITE = 'http://bdlaws.minlaw.gov.bd'
EN, BN = 367, 957
PAGES = [f'act-{EN}.html', f'act-details-{EN}.html', f'act-{BN}.html', f'act-details-{BN}.html']
COMMITTER = ('Lexifina', 'bangladesh-law@lexifina.com')
OMITTED = re.compile(r'(?i)omitted|repealed|\*\s*\*\s*\*|বিলুপ্ত')  # বিলুপ্ত
BN_NUMBER = re.compile('^([০-৯]+)([ক-হ]?)\\s*\\[')  # '৫৮ক [বিলুপ্ত]'


def fetch(src: Path) -> None:
    src.mkdir(parents=True, exist_ok=True)
    for name in PAGES:
        for attempt in range(4):
            try:
                req = urllib.request.Request(f'{SITE}/{name}', headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = r.read()
                if len(data) < 10000:
                    raise OSError(f'{name}: only {len(data)} bytes')
                (src / name).write_bytes(data)
                break
            except OSError as e:
                if attempt == 3:
                    sys.exit(f'fetch {name}: {e}')
                time.sleep(5 * (attempt + 1))


def law(sid: int) -> dict:
    out = B.law_meta({'id': sid, 'index_year': '1972'})
    if out.get('act') is None or out.get('det') is None or out.get('kind') != 'constitution':
        sys.exit(f'site page {sid}: not read as the Constitution')
    return out


def row_names(lw: dict) -> list:
    """The file name build.unit_files gives each row (None: the row joins the file above)."""
    toc, rows = lw['act']['toc'], lw['det']['rows']
    names = []
    for i, r in enumerate(rows):
        name = P.unit_name(toc[i][1], True)
        if not name:
            m = BN_NUMBER.match(P.norm(toc[i][1]))
            if m:
                letter = m.group(2)
                name = f'article-{P.number(m.group(1))}' + (chr(ord('A') + P.BN_LETTERS.index(letter)) if letter else '')
        if not name and r['text']:
            name = P.unit_name(re.sub(r'^(?:\[\^\d+\]|\[|\s)+', '', r['text'][0]), True)
        if not name and r['heads'] and OMITTED.search(' '.join(r['name'] + r['text'])):
            hm = re.match(r'(?i)^(part|chapter)\s+([0-9IVXLC]+[A-Z]*)\b', r['heads'][0][1])
            name = f'{hm.group(1).lower()}-{hm.group(2).upper()}' if hm else None
        names.append(name)
    return names


def render(lw: dict, base: str, names: list) -> dict:
    """build.unit_files with the given row names (so no row is merged into the one above)."""
    lw = dict(lw, dir=base, act=dict(lw['act'], toc=[(a, f'\x00{i}') for i, (a, _) in enumerate(lw['act']['toc'])]))
    orig = P.unit_name
    P.unit_name = lambda label, c: names[int(label[1:])] if label.startswith('\x00') else orig(label, c)
    try:
        files, _amend, issues = B.unit_files(lw)
    finally:
        P.unit_name = orig
    if issues:
        sys.exit(f'{base}: ' + '; '.join(issues))
    return files


def page_letters(path: Path) -> tuple:
    t = P.decode(path.read_bytes())
    body = t[t.index('<section class="bg-act-section'):t.index('<section class="copy-right')]
    k = body.find('<div class="footnoteListAll">')
    text, notes = (body[:k], body[k:]) if k >= 0 else (body, '')
    return C.keep(C.strip_html(text)), C.keep(C.strip_html(notes))


def file_letters(files: dict, base: str) -> tuple:
    text, notes = [], {}
    for fn in files[f'{base}/index.txt'].split():
        for line in files[f'{base}/{fn}'].split('\n'):
            m = C.NOTE.match(line)
            if m:
                notes[int(m.group(1))] = m.group(1) + m.group(2)
            else:
                text.append(line.replace('[image]', ''))
    return C.keep('\n'.join(text)), C.keep(''.join(notes[n] for n in sorted(notes)))


def git(*a: str, env=None, inp=None) -> str:
    r = subprocess.run(['git', '-C', str(ROOT), '-c', 'core.quotepath=false', *a], capture_output=True,
                       env=env, input=inp, encoding='utf-8')
    if r.returncode:
        sys.exit(f'git {a[0]}: {r.stderr[-1500:]}')
    return r.stdout


def latest_amendment(en_files: dict, bn_files: dict) -> tuple:
    """The latest amending Act of the Constitution the footnotes name, by year: English name, Bengali name with
    its number as the Bengali footnote gives it."""
    en = set()
    for v in en_files.values():
        en.update(re.findall(r'Constitution \((\w+) Amendment\) Act, (\d{4})', v))
    name, year = max(en, key=lambda x: x[1])
    bn = set()
    for v in bn_files.values():
        bn.update(re.findall('(সংবিধান \\([^()]+ সংশোধন\\) '
                             'আইন, ([০-৯]{4}) \\([^()]+\\))', v))
    bn_latest = max(bn, key=lambda x: x[1].translate(C.BN_DIGITS))
    if bn_latest[1].translate(C.BN_DIGITS) != year:
        sys.exit(f'latest amendment: English {year}, Bengali {bn_latest[1]}')
    return f'The Constitution ({name} Amendment) Act, {year}', bn_latest[0]


def readme(day: str, latest: tuple, hashes: dict, n_en: int, n_bn: int) -> str:
    rows = '\n'.join(f'| `{n}` | {SITE}/{n} | `{h}` |' for n, h in hashes.items())
    return f'''# The Constitution of the People's Republic of Bangladesh

The Constitution of the People's Republic of Bangladesh (গণপ্রজাতন্ত্রী বাংলাদেশের সংবিধান), 1972, as the Laws of
Bangladesh site of the Legislative and Parliamentary Affairs Division ({SITE}) publishes it: the current text,
as amended to {latest[0]} ({latest[1]}), the latest amending Act its footnotes name.

- `constitution/`: the English text, one file per Article ({n_en} files with title.md; `index.txt` gives the
  order).
- `constitution/bn/`: the Bengali text, with the same file names ({n_bn} files with title.md). Under the
  proviso to Article 153(3), where the two texts conflict, the Bengali text prevails.

Each file keeps the site's footnotes word for word (`[^n]`); they say which Act inserted, substituted or omitted
which words. Omitted Articles, Parts and Chapters keep a file saying so (`article-58A.md`, `chapter-IIA.md`,
`part-VIA.md`).

## Sources

Retrieved {day}:

| Page | URL | sha256 |
| --- | --- | --- |
{rows}

The English text on `main` was checked against the site on {day}: the same rendering, byte for byte. The site
gives its texts no date, so each version here is dated by the day it was retrieved.

## What the site's text does not show

No Act amending the Constitution has been made since 2018 (checked to {day}). The site's text does not reflect
these judgments of the Supreme Court:

- the Sixteenth Amendment declared void (Appellate Division, 3 July 2017; review dismissed 20 October 2024);
  Article 96 still reads as that Act substituted it;
- the Appellate Division's 2011 judgment on the Thirteenth Amendment (non-party care-taker government) set
  aside on review (Appellate Division, 20 November 2025), the restored provisions to apply prospectively;
- sections 20 and 21 of the Fifteenth Amendment Act (which omitted Article 58A and Chapter IIA) and Articles
  7A, 7B and 44(2) as that Act made them held void (High Court Division, 17 December 2024; appeals dismissed by
  the Appellate Division on 9 July 2026).

The files follow the site.

## Reproduce

    python -X utf8 tools/constitution/append.py --src DIR

fetches the four pages, checks the English files, writes `constitution/bn/` and this file; `--commit` also
commits them. See the tool's docstring.
'''


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', type=Path, required=True, help='folder for the downloaded pages')
    ap.add_argument('--no-fetch', action='store_true')
    ap.add_argument('--day', help='retrieval day (default: the pages\' modification day, Asia/Dhaka)')
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    if not a.no_fetch:
        fetch(a.src)
    P.RAW = a.src
    day = a.day or datetime.fromtimestamp((a.src / PAGES[3]).stat().st_mtime + 6 * 3600, timezone.utc).strftime('%Y-%m-%d')

    en, bn = law(EN), law(BN)
    en_names, bn_names = row_names(en), row_names(bn)
    if None in en_names:
        sys.exit('English page: a row without a name')
    if len(bn_names) != len(en_names):
        sys.exit(f'{len(en_names)} English rows, {len(bn_names)} Bengali rows')
    for i, n in enumerate(bn_names):
        if n is None:
            if not en_names[i].startswith(('part-', 'chapter-')) or not bn['det']['rows'][i]['heads']:
                sys.exit(f'Bengali row {i}: no number, and the English row is {en_names[i]}')
            bn_names[i] = en_names[i]
    if sorted(bn_names) != sorted(en_names) or len(set(bn_names)) != len(bn_names):
        sys.exit('the Bengali Articles differ from the English ones: ' + ' '.join(sorted(set(bn_names) ^ set(en_names))))

    en_files = render(en, 'constitution', en_names)
    head = {p for p in git('ls-tree', '--name-only', 'HEAD', 'constitution/').split()
            if p.endswith(('.md', '.txt')) and p != 'constitution/README.md'}
    if set(en_files) != head:
        sys.exit('English files differ from HEAD: ' + ' '.join(sorted(set(en_files) ^ head)[:10]))
    diff = [p for p, v in en_files.items() if git('show', f'HEAD:{p}') != v]
    if diff:
        sys.exit(f'{len(diff)} English files differ from the site: {" ".join(diff[:10])}')
    print(f'English: {len(en_files) - 1} files equal HEAD byte for byte')

    bn_files = render(bn, 'constitution/bn', bn_names)
    got, want = file_letters(bn_files, 'constitution/bn'), page_letters(a.src / PAGES[3])
    for what, g, w in (('text', got[0], want[0]), ('footnotes', got[1], want[1])):
        if g != w:
            sys.exit(f'Bengali {what}: {C.first_diff(g, w)}')
    print(f'Bengali: {len(bn_files) - 1} files; {len(want[0]):,} letters and digits in the text and '
          f'{len(want[1]):,} in the footnotes equal the page')
    got = file_letters(en_files, 'constitution')
    want = page_letters(a.src / PAGES[1])
    if got != want:
        sys.exit('English letters differ from the page')

    hashes = {n: hashlib.sha256((a.src / n).read_bytes()).hexdigest() for n in PAGES}
    latest = latest_amendment(en_files, bn_files)
    for p in list(Path(ROOT, 'constitution', 'bn').glob('*')):
        p.unlink()
    for p, v in bn_files.items():
        f = ROOT / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(v.encode('utf-8'))
    (ROOT / 'constitution' / 'README.md').write_bytes(
        readme(day, latest, hashes, len(en_files) - 1, len(bn_files) - 1).encode('utf-8'))
    print(f'wrote constitution/bn/ and constitution/README.md (retrieved {day}; latest amendment: {latest[0]})')
    if not a.commit:
        return

    noon = f'{B.git_date(day)}'
    floor = int(git('log', '-1', '--format=%ct', 'HEAD').strip())
    now = max(int(time.time()), floor)
    title = P.norm(re.sub(r'\[\^\d+\]', '', bn['title']))
    msg1 = (f'{title}\n\nThe current text of the {title} (the Constitution of the People\'s Republic of Bangladesh, '
            f'in Bengali), as the Laws of Bangladesh site\n(bdlaws.minlaw.gov.bd, Legislative and Parliamentary '
            f'Affairs Division) published it, retrieved on {day}.\n\nThe Bengali text of the Constitution main holds '
            f'in English (constitution/), with the same file names. Under the\nproviso to Article 153(3) the Bengali text prevails '
            f'where the two conflict. The site keeps only the current text and gives\nit no date, so this commit is '
            f'dated by the retrieval day; the footnotes name the Act behind each change.\nLatest amending Act named: '
            f'{latest[1]}.\n\n'
            f'Kind: constitution\nIn-force: {day}\nConsolidated: {day}\nDate-source: retrieved\nLaw: {title}\n'
            f'Law-kind: constitution\nLaw-year: 1972\nLanguage: bn\nEnglish-version: {SITE}/act-details-{EN}.html\n'
            f'Source: {SITE}/act-details-{BN}.html\n')
    msg2 = ('Constitution: README and the tool that adds the Bengali text\n\nconstitution/README.md names the act, its '
            'version, the source pages with their sha256 and the retrieval\nday. tools/constitution/append.py fetches '
            'the pages, checks the English text on main against the site,\nwrites constitution/bn/ and README.md, and '
            f'makes these commits.\n\nKind: documentation\nIn-force: {day}\nSource: {SITE}/act-details-{BN}.html\n')
    env = dict(os.environ, GIT_AUTHOR_NAME=B.PUBLISHER[0], GIT_AUTHOR_EMAIL=B.PUBLISHER[1], GIT_AUTHOR_DATE=noon,
               GIT_COMMITTER_NAME=COMMITTER[0], GIT_COMMITTER_EMAIL=COMMITTER[1], GIT_COMMITTER_DATE=f'{now} +0600')
    git('add', '--', 'constitution/bn')
    git('-c', f'user.name={COMMITTER[0]}', '-c', f'user.email={COMMITTER[1]}', 'commit', '-q', '-F', '-',
        env=env, inp=msg1)
    env.update(GIT_AUTHOR_NAME=COMMITTER[0], GIT_AUTHOR_EMAIL=COMMITTER[1], GIT_AUTHOR_DATE=f'{now} +0600',
               GIT_COMMITTER_DATE=f'{now + 1} +0600')
    git('add', '--', 'constitution/README.md', 'tools/constitution/append.py')
    git('-c', f'user.name={COMMITTER[0]}', '-c', f'user.email={COMMITTER[1]}', 'commit', '-q', '-F', '-',
        env=env, inp=msg2)
    print(git('log', '-2', '--format=%h %an | %s'))


if __name__ == '__main__':
    main()
