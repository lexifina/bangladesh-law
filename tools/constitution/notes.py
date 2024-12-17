"""Write constitution/notes.json: provisions of the Constitution whose printed text a court has annulled or restored.

Run from the repository root, with standard-library Python 3.10 or later and `pdftotext`:

    python -X utf8 tools/constitution/notes.py --src DIR             # fetch, check, write the file
    python -X utf8 tools/constitution/notes.py --src DIR --commit    # ... and commit it on HEAD

What it does:

1. Fetches the Supreme Court's judgments in SOURCES into DIR (unless already there) and checks their sha256.
2. Checks that each entry's `quote` (the words of the operative order it rests on) occurs in the judgment's
   text (`pdftotext`, whitespace normalised). It stops if any does not.
3. Writes constitution/notes.json ({"status": [...], "notes": []}, each status entry with provision, state, by,
   date, source and quote) and one line about it in constitution/README.md.
4. --commit: one commit on HEAD, `Kind: documentation`, authored by the latest judgment it cites, dated noon in
   Dhaka on that day; committer Lexifina, dated now, never earlier than HEAD's committer date.

The files in constitution/ are not changed by this tool: Article 96 still prints clauses (2) to (4) as the
Constitution (Sixteenth Amendment) Act, 2014 substituted them, and Article 142 the text substituted by section
42 of the Constitution (Fifteenth Amendment) Act, 2011. notes.json records the judgments that annul them.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SC = 'https://supremecourt.gov.bd/resources/documents/'
SOURCES = {
    'ad-2017': (SC + '1082040_C.A.6of2017_Final_3.8.2017_2.pdf',
                '7f2d2c6c83677ec403f82b7c440ab78292df1c5277f8d08cf89164199ef85f14'),
    'ad-2024': (SC + '1884348_Civil_Review_Petiton_751_of_2017.pdf',
                'd20a6b70acd566410ec75637cf22a8f98230b211fc66463f80e73104c5717764'),
    'hcd-2024': (SC + '2990353_WPNo9935and12431of2024.pdf',
                 '2652690dbbefe5066f768ed22da3754d39cdea19ef0e2bf630e236f09a1cc0a4'),
}
HCD = 'High Court Division, judgment of 17 December 2024 in Writ Petitions Nos. 9935 and 12431 of 2024'
STATUS = [
    ('ad-2017', {'provision': 'Article 96, clauses (2) to (4) (as substituted by the Constitution (Sixteenth Amendment) Act, 2014)',
                 'state': 'annulled',
                 'by': 'Appellate Division, judgment of 3 July 2017 in Civil Appeal No. 6 of 2017 (appeal against the '
                       'High Court Division declaring the Sixteenth Amendment void dismissed; clauses (2) to (7) of '
                       'Article 96 as they stood before restored)',
                 'date': '2017-07-03',
                 'quote': 'we unanimously dismiss the appeal, expunge the remarks made by the High Court Division as '
                          'quoted in the judgment of the learned Chief Justice and also restore clause (2) (3), (4), '
                          '(5), (6) and (7) of article 96'}),
    ('ad-2024', {'provision': 'Article 96',
                 'state': 'annulled',
                 'by': 'Appellate Division, judgment of 20 October 2024 in Civil Review Petition No. 751 of 2017 '
                       '(review of the judgment of 3 July 2017 disposed of; Article 96 as it stood before the '
                       'Sixteenth Amendment restored in its entirety)',
                 'date': '2024-10-20',
                 'quote': 'Resultantly, Article 96 of the Constitution stands restored in its entirety'}),
    ('hcd-2024', {'provision': 'Article 58A and Chapter IIA (Articles 58B to 58E): their omission by sections 20 and 21 '
                               'of the Constitution (Fifteenth Amendment) Act, 2011',
                  'state': 'annulled', 'by': HCD + ' (sections 20 and 21 void, with prospective effect)',
                  'date': '2024-12-17',
                  'quote': 'those two sections are declared void being ultra vires the Constitution, with prospective effect'}),
    ('hcd-2024', {'provision': 'Article 142 (as substituted by section 42 of the Constitution (Fifteenth Amendment) Act, '
                               '2011, so far as it repealed the referendum provisions)',
                  'state': 'annulled', 'by': HCD + ' (Article 142 as it stood under the Constitution (Twelfth '
                                                   'Amendment) Act, 1991 restored)',
                  'date': '2024-12-17',
                  'quote': 'Consequently, Article 142 as it then was vide Twelfth Amendment Act, 1991 is hereby restored'}),
    ('hcd-2024', {'provision': 'Articles 7A and 7B', 'state': 'annulled',
                  'by': HCD + ' (section 7 of the Constitution (Fifteenth Amendment) Act, 2011 void)',
                  'date': '2024-12-17',
                  'quote': 'incorporating Articles 7A and 7B after Article 7 of the Constitution is hereby declared '
                           'void being ultra-vires the Constitution'}),
    ('hcd-2024', {'provision': 'Article 44, clause (2)', 'state': 'annulled',
                  'by': HCD + ' (section 18 of the Constitution (Fifteenth Amendment) Act, 2011 void so far as it '
                              'relates to Article 44(2))',
                  'date': '2024-12-17',
                  'quote': 'incorporation of Article 44(2) is hereby declared as void, non-est and a nullity'}),
]
COMMITTER = ('Lexifina', 'bangladesh-law@lexifina.com')
AUTHOR = ('High Court Division judgment of 2024-12-17', 'hcd-2024-12-17@supremecourt.gov.bd.invalid')
LINE = ('`notes.json` lists the provisions a judgment of the Supreme Court has annulled or restored, with the '
        'words of each order; see tools/constitution/notes.py.')


def norm(s: str) -> str:
    return re.sub(r'\s+', ' ', s.replace('’', "'")).strip()


def git(*a, env=None):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True, env=env).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, type=Path)
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    a.src.mkdir(parents=True, exist_ok=True)
    texts = {}
    for key, (url, sha) in SOURCES.items():
        f = a.src / url.rsplit('/', 1)[1]
        if not f.exists():
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=300) as r:
                f.write_bytes(r.read())
        if hashlib.sha256(f.read_bytes()).hexdigest() != sha:
            sys.exit(f'{f.name}: sha256 differs')
        out = subprocess.run(['pdftotext', '-enc', 'UTF-8', '-raw', str(f), '-'], capture_output=True, check=True)
        texts[key] = norm(re.sub(r'(?m)^\s*\d+\s*$', '', out.stdout.decode('utf-8')))  # page numbers dropped
    ok = 0
    for key, e in STATUS:
        if norm(e['quote']) not in texts[key]:
            sys.exit(f'quote not found in {key}: {e["quote"][:60]}')
        ok += 1
    print(f'{ok}/{len(STATUS)} quotes found in the judgments')
    data = {'status': [dict(e, source=SOURCES[k][0]) for k, e in STATUS], 'notes': []}
    (ROOT / 'constitution' / 'notes.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                                     encoding='utf-8', newline='\n')
    readme = ROOT / 'constitution' / 'README.md'
    r = readme.read_text(encoding='utf-8')
    if LINE not in r:
        r = r.replace('\n## Reproduce', '\n' + LINE + '\n\n## Reproduce', 1)
        readme.write_text(r, encoding='utf-8', newline='\n')
    if a.commit:
        floor = int(git('log', '-1', '--format=%ct', 'HEAD').strip())
        now = max(int(dt.datetime.now(dt.timezone.utc).timestamp()), floor)
        env = dict(os.environ, GIT_AUTHOR_NAME=AUTHOR[0], GIT_AUTHOR_EMAIL=AUTHOR[1],
                   GIT_AUTHOR_DATE='2024-12-17T12:00:00+06:00', GIT_COMMITTER_NAME=COMMITTER[0],
                   GIT_COMMITTER_EMAIL=COMMITTER[1], GIT_COMMITTER_DATE=f'{now} +0000')
        git('add', 'constitution/notes.json', 'constitution/README.md', 'tools/constitution/notes.py')
        msg = ('Constitution: notes.json, the provisions annulled or restored by the Supreme Court\n\n'
               'Article 96 (Sixteenth Amendment void; Article 96 restored in its entirety), Article 142 (referendum '
               'provisions restored), Articles 7A, 7B and 44(2), and the omission of Article 58A and Chapter IIA.\n\n'
               f'In-force: 2024-12-17\nSource: {SOURCES["hcd-2024"][0]}\nKind: documentation\n')
        git('-c', f'user.name={COMMITTER[0]}', '-c', f'user.email={COMMITTER[1]}', 'commit', '-q', '-m', msg, env=env)
        print(git('log', '-1', '--format=%H'))


if __name__ == '__main__':
    main()
