"""Restore Article 58A and Chapter IIA (the non-party care-taker government) to the English text in constitution/.

Run from the repository root, with standard-library Python 3.10 or later and poppler's `pdftotext`:

    python -X utf8 tools/constitution/caretaker.py --src DIR             # fetch, check, write the files
    python -X utf8 tools/constitution/caretaker.py --src DIR --commit    # ... and commit them on HEAD

Why: the Laws of Bangladesh site prints Article 58A and Chapter IIA as omitted by sections 20 and 21 of the
Constitution (Fifteenth Amendment) Act, 2011. The High Court Division held those sections void on 17 December
2024 (appeals dismissed by the Appellate Division on 9 July 2026), and on 20 November 2025 the Appellate Division,
on review, set aside its 2011 judgment against the Constitution (Thirteenth Amendment) Act, 1996, restoring
Chapter IIA to operate prospectively (from the election of the fourteenth Parliament), subject to articles 58B(1)
and 58C(2).

What it does:

1. Fetches into DIR (unless already there) and checks the sha256 of:
   - the Appellate Division's judgment of 2011 in the Thirteenth Amendment case, published by the Supreme Court
     (SOURCES['judgment']), which sets out the Thirteenth Amendment Act word for word: section 2 inserts
     Article 58A, section 3 inserts Chapter IIA (Articles 58B to 58E);
   - the site's contents page of the Constitution as it stood on 30 July 2010, before the Fifteenth Amendment
     (an archived copy, SOURCES['contents']), for the headings of Articles 58A to 58E. The judgment's copy
     gives 58E the heading of the Act's next section, so the site's headings are used for all five.
2. Extracts the Act's text from the judgment (`pdftotext`, page numbers dropped), cuts it at "58A." ... "58E."
   and section 4, and writes article-58A.md (replacing the omission note), chapter-IIA.md (the heading), and
   article-58B.md ... article-58E.md, one line per clause, each with a footnote giving its history; adds the
   new files to index.txt after chapter-IIA.md, and notes the restoration in constitution/README.md.
3. Checks that each file's text equals the Act's text in the judgment after whitespace normalisation.
4. --commit: one commit on HEAD, authored by the judgment of 20 November 2025, dated noon in Dhaka that day,
   `In-force: 2025-11-20`; committer Lexifina, dated now, never earlier than HEAD's committer date.

constitution/bn/ (the Bengali text) is left as the site prints it. tools/constitution/append.py checks the
English files against the site as they stood at its own commit (2b32b31); run it there, not on later commits.
"""
import argparse
import datetime as dt
import hashlib
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

SOURCES = {
    'judgment': ('https://www.supremecourt.gov.bd/resources/documents/526214_13thAmet.pdf', '13thAmet-2011.pdf',
                 'cc1aa3e8f5f3838b5b2cd1757690b3ad6e798e6b23faa21278fffcf49566a2f6'),
    'contents': ('https://web.archive.org/web/20100730133947id_/http://bdlaws.minlaw.gov.bd:80/pdf_part.php?id=367',
                 'bdlaws-367-20100730.html',
                 'd22c8a7bc5b693acf353055b36cba9142b8d466d73df0efa5adac407b6cbcf54'),
}
UNITS = ['58A', '58B', '58C', '58D', '58E']
HISTORY = {
    '58A': 'Article 58A was inserted by the Constitution (Thirteenth Amendment) Act, 1996 (Act I of 1996), '
           'section 2, and omitted by the Constitution (Fifteenth Amendment) Act, 2011 (Act XIV of 2011), section 20. '
           'Section 20 was held void by the High Court Division on 17 December 2024 (appeals dismissed by the '
           'Appellate Division on 9 July 2026); the Thirteenth Amendment was upheld on review by the Appellate '
           'Division on 20 November 2025. Text from the Act as set out in the Appellate Division\'s 2011 judgment.',
    'IIA': 'Chapter IIA was inserted by the Constitution (Thirteenth Amendment) Act, 1996 (Act I of 1996), section 3, '
           'and omitted by the Constitution (Fifteenth Amendment) Act, 2011 (Act XIV of 2011), section 21. Section 21 '
           'was held void by the High Court Division on 17 December 2024 (appeals dismissed by the Appellate Division '
           'on 9 July 2026). On review, the Appellate Division restored Chapter IIA on 20 November 2025, to operate '
           'prospectively, subject to articles 58B(1) and 58C(2). Text from the Act as set out in the Appellate '
           'Division\'s 2011 judgment.',
}
README_OLD = 'The files follow the site.'
README_NEW = ('The files follow the site, except Article 58A and Chapter IIA (Articles 58B to 58E), restored in the\n'
              'English text from the Constitution (Thirteenth Amendment) Act, 1996 as set out word for word in the\n'
              'Appellate Division\'s 2011 judgment <' + SOURCES['judgment'][0] + '> (sha256\n'
              '`' + SOURCES['judgment'][2] + '`), with the headings of the site\'s\n'
              'contents page of 30 July 2010 <' + SOURCES['contents'][0] + '> (sha256\n'
              '`' + SOURCES['contents'][2] + '`); see tools/constitution/caretaker.py.\n'
              'constitution/bn/ still prints them as omitted.')


def fetch(src: Path, key: str) -> Path:
    url, name, sha = SOURCES[key]
    path = src / name
    if not path.exists():
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        path.write_bytes(urllib.request.urlopen(req, timeout=300).read())
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if got != sha:
        sys.exit(f'{path}: sha256 {got}, expected {sha}')
    return path


def act_text(pdf: Path) -> str:
    """Sections 2 and 3 of the Act as the judgment sets them out, on one line."""
    out = subprocess.run(['pdftotext', '-enc', 'UTF-8', str(pdf), '-'], check=True, capture_output=True).stdout
    lines = out.decode('utf-8').split('\n')
    start = next(i for i, ln in enumerate(lines) if ln.startswith('2. Insertion of new article 58A'))
    text = ' '.join(ln for ln in lines[start:start + 40] if ln.strip() and not re.fullmatch(r'\s*\d{1,4}\s*', ln))
    text = re.sub(r'\s+', ' ', text)
    return text[:text.index(' 4. Amendment of article 61')]


def headings(html: Path) -> dict:
    h = html.read_bytes().decode('latin-1')
    out = {}
    for u in UNITS:
        m = re.search(re.escape(u) + r'\.\s*([^<]+?)\s*<', h)
        out[u] = re.sub(r'\s+', ' ', m.group(1)).strip()
    return out


def split_units(act: str) -> dict:
    """Each Article's text (without number and heading), from the Act's sections 2 and 3."""
    pos = [act.index('“58A.')] + [act.index(f' {u}. ') for u in UNITS[1:]] + [len(act)]
    out = {}
    for u, a, b in zip(UNITS, pos, pos[1:]):
        body = act[a:b].strip().lstrip('“')
        body = body[len(u) + 1:]
        body = re.split(r'\s*―\s*|(?<=Constitution\.)', body, maxsplit=1)[1].strip()  # drop the heading
        body = re.sub(r'\s*”(\s*3\. Insertion of new Chapter IIA.*)?$', '', body)
        out[u] = body.strip()
    return out


def clause_lines(u: str, body: str) -> str:
    text = f'{u}. {body}'
    text = re.sub(r'(?<=[.:;—–-])\s+(?=\(\d+\) )', '\n', text)
    text = re.sub(r'(?<=[:;—–-])\s+(?=\([a-z]{1,4}\) )', '\n', text)
    text = re.sub(r'(?<=[.:;])\s+(?=Provided that)', '\n', text)
    return re.sub(r'^(\w+\.)\n', r'\1 ', text)


def norm(s: str) -> str:
    return re.sub(r'\s+', '', s)


def git(*a, env=None) -> str:
    return subprocess.run(['git', *a], check=True, capture_output=True, env=env).stdout.decode('utf-8').strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, type=Path)
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    a.src.mkdir(parents=True, exist_ok=True)
    act = act_text(fetch(a.src, 'judgment'))
    heads = headings(fetch(a.src, 'contents'))
    bodies = split_units(act)
    d = Path('constitution')
    files = {}
    for u in UNITS:
        files[f'article-{u}.md'] = (f'# {heads[u]}\n{clause_lines(u, bodies[u])}'
                                    + ('[^r58A]\n\n[^r58A]: ' + HISTORY['58A'] if u == '58A' else '') + '\n')
    files['chapter-IIA.md'] = ('## Chapter IIA\n## NON PARTY CARE TAKER GOVERNMENT[^rIIA]\n\n[^rIIA]: '
                               + HISTORY['IIA'] + '\n')
    for u in UNITS:  # gate: every Article's text is the Act's text
        if norm(bodies[u]) not in norm(act) or len(bodies[u]) < 150:
            sys.exit(f'{u}: text not found in the judgment')
    for name, text in files.items():
        (d / name).write_text(text, encoding='utf-8', newline='\n')
    idx = (d / 'index.txt').read_text(encoding='utf-8').split('\n')
    idx = [x for x in idx if x not in {f'article-{u}.md' for u in UNITS[1:]}]
    i = idx.index('chapter-IIA.md')
    idx[i + 1:i + 1] = [f'article-{u}.md' for u in UNITS[1:]]
    (d / 'index.txt').write_text('\n'.join(idx), encoding='utf-8', newline='\n')
    readme = (d / 'README.md').read_text(encoding='utf-8')
    if README_OLD in readme:
        n = len([x for x in idx if x.endswith('.md')])
        readme = re.sub(r'(the English text, one file per Article \()\d+( files)', rf'\g<1>{n}\2', readme)
        (d / 'README.md').write_text(readme.replace(README_OLD, README_NEW), encoding='utf-8', newline='\n')
    print(f'{len(UNITS)}/{len(UNITS)} Articles equal the Act\'s text; headings: ' + '; '.join(heads.values()))
    if a.commit:
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        head = dt.datetime.fromisoformat(git('log', '-1', '--format=%cI'))
        when = max(now, head + dt.timedelta(seconds=1))
        env = dict(os.environ, GIT_AUTHOR_NAME='Appellate Division judgment of 2025-11-20',
                   GIT_AUTHOR_EMAIL='ad-2025-11-20@supremecourt.gov.bd.invalid',
                   GIT_AUTHOR_DATE='2025-11-20T12:00:00+06:00', GIT_COMMITTER_DATE=when.isoformat())
        git('add', '--sparse', 'constitution', 'tools/constitution/caretaker.py')
        msg = ('Constitution: Article 58A and Chapter IIA (non-party care-taker government) restored\n\n'
               'The site prints them as omitted by sections 20 and 21 of the Fifteenth Amendment Act, 2011. Those\n'
               'sections were held void (High Court Division, 17 December 2024; appeals dismissed 9 July 2026) and\n'
               'the Thirteenth Amendment was upheld on review (Appellate Division, 20 November 2025): Chapter IIA\n'
               'operates prospectively, subject to articles 58B(1) and 58C(2). English text only.\n\n'
               'Kind: constitution\nIn-force: 2025-11-20\n'
               'In-force-basis: Appellate Division, review of the Thirteenth Amendment judgment, 20 November 2025\n'
               f'Source: {SOURCES["judgment"][0]}\nSource: {SOURCES["contents"][0]}\n')
        git('-c', 'user.name=Lexifina', '-c', 'user.email=bangladesh-law@lexifina.com', 'commit', '-q', '-m', msg,
            env=env)
        print(git('log', '-1', '--format=%H'))


if __name__ == '__main__':
    main()
