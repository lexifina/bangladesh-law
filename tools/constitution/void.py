"""Print Articles 7A and 7B and clause (2) of Article 44 as void, in both texts in constitution/.

Run from the repository root, with standard-library Python 3.10 or later and poppler's `pdftotext`:

    python -X utf8 tools/constitution/void.py --src DIR             # fetch, check, write the files
    python -X utf8 tools/constitution/void.py --src DIR --commit    # ... and commit them on HEAD

Why: the Laws of Bangladesh site still prints Articles 7A and 7B (inserted by section 7 of the Constitution
(Fifteenth Amendment) Act, 2011) and clause (2) of Article 44 (as section 18 of that Act substituted the
Article). On 17 December 2024 the High Court Division, in Writ Petitions Nos. 9935 and 12431 of 2024, declared
section 7 void, and section 18 void so far as it relates to Article 44(2); the Appellate Division dismissed the
appeals on 9 July 2026.

What it does:

1. Fetches the High Court Division's judgment, published by the Supreme Court (SOURCES['judgment']), into DIR
   (unless already there) and checks its sha256.
2. Checks that the judgment's operative order (`pdftotext`, whitespace normalised) holds both declarations
   (DECLARATIONS).
3. Rewrites constitution/article-7A.md, article-7B.md and bn/article-7A.md, bn/article-7B.md as void (heading
   and `[***]`, keeping the site's footnotes and adding one for the judgment), replaces clause (2) of
   constitution/article-44.md and bn/article-44.md with `[***]` and a footnote, and notes this in
   constitution/README.md.
4. --commit: one commit on HEAD, authored by the judgment of 17 December 2024, dated noon in Dhaka that day,
   `In-force: 2024-12-17`; committer Lexifina, dated now, never earlier than HEAD's committer date.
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
    'judgment': ('https://supremecourt.gov.bd/resources/documents/2990353_WPNo9935and12431of2024.pdf',
                 'WPNo9935and12431of2024.pdf',
                 '2652690dbbefe5066f768ed22da3754d39cdea19ef0e2bf630e236f09a1cc0a4'),
}
DECLARATIONS = [
    'Section 7 of the Act, 2011 incorporating Articles 7A and 7B after Article 7 of the Constitution is hereby '
    'declared void being ultra-vires the Constitution',
    'Section 18 of the Act No.14 of 2011 so far it relates to incorporation of Article 44(2) is hereby declared as '
    'void, non-est and a nullity',
]
EN = ('the High Court Division on 17 December 2024 (Writ Petitions Nos. 9935 and 12431 of 2024); the Appellate '
      'Division dismissed the appeals on 9 July 2026.')
BN = ('হাইকোর্ট বিভাগ ১৭ ডিসেম্বর ২০২৪ তারিখে (রিট পিটিশন নং ৯৯৩৫ ও ১২৪৩১/২০২৪) {what} বাতিল ঘোষণা করেন; '
      'আপিল বিভাগ ৯ জুলাই ২০২৬ তারিখে আপিল খারিজ করেন।')
VOID_7 = {
    'article-7A.md': ('# [DECLARED VOID]\n[^10][^v7][***]\n\n'
                      '[^10]: Article 7A and 7B were inserted by the Constitution (Fifteenth Amendment) Act, 2011 '
                      '(Act XIV of 2011), section 7.\n'
                      '[^v7]: Section 7 of that Act was declared void by ' + EN + '\n'),
    'article-7B.md': ('# [DECLARED VOID]\n[^v7][***]\n\n'
                      '[^v7]: Article 7B was inserted by the Constitution (Fifteenth Amendment) Act, 2011 '
                      '(Act XIV of 2011), section 7, which was declared void by ' + EN + '\n'),
}
FOOT_44_EN = ('[^v44]: Section 18 of the Constitution (Fifteenth Amendment) Act, 2011, so far as it relates to '
              'clause (2), was declared void by ' + EN)
FOOT_44_BN = '[^v44]: ' + BN.format(what='সংবিধান (পঞ্চদশ সংশোধন) আইন, ২০১১-এর ১৮ ধারা, (২) দফা সংক্রান্ত অংশে,')
README_OLD = 'constitution/bn/ still prints them as omitted.'
README_NEW = (README_OLD + '\n'
              'Articles 7A and 7B and clause (2) of Article 44 are printed as void in both texts, as declared by the\n'
              'High Court Division\'s judgment of 17 December 2024 <' + SOURCES['judgment'][0] + '> (sha256\n'
              '`' + SOURCES['judgment'][2] + '`); see tools/constitution/void.py.')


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


def norm(s: str) -> str:
    return re.sub(r'\s+', ' ', s).strip()


def git(*a, env=None) -> str:
    return subprocess.run(['git', *a], check=True, capture_output=True, env=env).stdout.decode('utf-8').strip()


def bn_void(text: str, num: str) -> str:
    """The Bengali file as void: heading `<num> [বাতিল]`, the site's footnotes kept, one added."""
    feet = [ln for ln in text.split('\n') if ln.startswith('[^')  and ']: ' in ln]
    marks = ''.join(re.findall(r'\[\^\d+\]', text.split('\n')[1])) if feet else ''
    what = 'সংবিধান (পঞ্চদশ সংশোধন) আইন, ২০১১-এর ৭ ধারা'
    return (f'# {num} [বাতিল]\n{marks}[^v7][***]\n\n' + ''.join(f + '\n' for f in feet)
            + '[^v7]: ' + BN.format(what=what) + '\n')


def drop_clause_2(text: str, first: str, foot: str) -> str:
    lines = text.split('\n')
    i = next(k for k, ln in enumerate(lines) if ln.startswith(first))
    if not lines[i].endswith(']'):
        sys.exit(f'clause (2) does not close the substitution: {lines[i][-20:]!r}')
    lines[i] = f'{first} [^v44][***]]'
    body = '\n'.join(lines).rstrip('\n')
    return body + '\n' + foot + '\n'


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, type=Path)
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    a.src.mkdir(parents=True, exist_ok=True)
    pdf = fetch(a.src, 'judgment')
    text = norm(subprocess.run(['pdftotext', '-enc', 'UTF-8', str(pdf), '-'], check=True,
                               capture_output=True).stdout.decode('utf-8'))
    for d in DECLARATIONS:  # gate: the operative order holds both declarations
        if norm(d) not in text:
            sys.exit(f'declaration not found in the judgment: {d[:60]}')
    c = Path('constitution')
    if (c / 'article-7A.md').read_text(encoding='utf-8').startswith('# [DECLARED VOID]'):
        sys.exit('already applied')
    out = dict(VOID_7)
    out['bn/article-7A.md'] = bn_void((c / 'bn/article-7A.md').read_text(encoding='utf-8'), '৭ক')
    out['bn/article-7B.md'] = bn_void((c / 'bn/article-7B.md').read_text(encoding='utf-8'), '৭খ')
    out['article-44.md'] = drop_clause_2((c / 'article-44.md').read_text(encoding='utf-8'), '(2)', FOOT_44_EN)
    out['bn/article-44.md'] = drop_clause_2((c / 'bn/article-44.md').read_text(encoding='utf-8'), '(২)', FOOT_44_BN)
    for name, body in out.items():
        (c / name).write_text(body, encoding='utf-8', newline='\n')
    readme = (c / 'README.md').read_text(encoding='utf-8')
    if README_OLD not in readme:
        sys.exit('README: anchor not found')
    (c / 'README.md').write_text(readme.replace(README_OLD, README_NEW, 1), encoding='utf-8', newline='\n')
    print(f'{len(DECLARATIONS)}/{len(DECLARATIONS)} declarations found in the judgment; {len(out)} files written')
    if a.commit:
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        head = dt.datetime.fromisoformat(git('log', '-1', '--format=%cI'))
        when = max(now, head + dt.timedelta(seconds=1))
        env = dict(os.environ, GIT_AUTHOR_NAME='High Court Division judgment of 2024-12-17',
                   GIT_AUTHOR_EMAIL='hcd-2024-12-17@supremecourt.gov.bd.invalid',
                   GIT_AUTHOR_DATE='2024-12-17T12:00:00+06:00', GIT_COMMITTER_DATE=when.isoformat())
        git('add', '--sparse', 'constitution', 'tools/constitution/void.py')
        msg = ('Constitution: Articles 7A and 7B and Article 44(2) printed as void\n\n'
               'The High Court Division declared void section 7 of the Fifteenth Amendment Act, 2011 (which\n'
               'inserted Articles 7A and 7B) and section 18 so far as it relates to Article 44(2) (Writ Petitions\n'
               'Nos. 9935 and 12431 of 2024, 17 December 2024); the Appellate Division dismissed the appeals on\n'
               '9 July 2026. English and Bengali texts.\n\n'
               'Kind: constitution\nIn-force: 2024-12-17\n'
               'In-force-basis: High Court Division judgment, 17 December 2024; appeals dismissed 9 July 2026\n'
               f'Source: {SOURCES["judgment"][0]}\n')
        git('-c', 'user.name=Lexifina', '-c', 'user.email=bangladesh-law@lexifina.com', 'commit', '-q', '-m', msg,
            env=env)
        print(git('log', '-1', '--format=%H'))


if __name__ == '__main__':
    main()
