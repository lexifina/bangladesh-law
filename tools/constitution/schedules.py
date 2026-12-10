"""Add the Schedules of the Constitution (First, Third to Seventh) to constitution/schedules/.

Run from the repository root, with standard-library Python 3.10 or later and xpdf's `pdftotext` (4.x, for
`-nodiag`, which drops the page watermark):

    python -X utf8 tools/constitution/schedules.py --src DIR             # fetch, check, write the files
    python -X utf8 tools/constitution/schedules.py --src DIR --commit    # ... and commit them on HEAD

Why: the Laws of Bangladesh site (bdlaws.minlaw.gov.bd, Legislative and Parliamentary Affairs Division) prints
the Articles of the Constitution as HTML, but its Schedules only as a PDF linked from the Act's page
(SOURCE). The Schedules are part of the Constitution: the First (Article 47(2)), the Third (Article 148), the
Fourth (Article 150(1)) and the Fifth to Seventh (Article 150(2), added by section 50 of the Constitution
(Fifteenth Amendment) Act, 2011). The Second Schedule was omitted in 1975; the PDF says so in one line.

What it does:

1. Fetches the PDF into DIR (unless already there) and records its sha256.
2. Extracts it with `pdftotext -enc UTF-8 -layout -nodiag`, drops the page numbers and the footer
   "(c)Legislative & Parliamentary Affairs Division", and splits it at the Schedule headings. Each page's
   footnotes (the numbered lines at its foot) become Markdown footnotes `[^n]`, numbered through each file,
   joined to the markers `n[` in that page's text (a marker whose number repeats on a page refers to the same
   note). Paragraphs (blank-line or indent separated) become one line each. The Fourth Schedule's marginal
   notes become `## ` lines above the paragraph they stand beside.
3. Checks every paragraph and footnote against a second extraction (`pdftotext -raw`, watermark lines
   dropped), letters and digits only: each must occur in it, whole or in at most three consecutive pieces
   (a paragraph split by a page break). It stops if any does not.
4. Writes constitution/schedules/<name>.md and constitution/schedules/index.txt, and the Schedules' section of
   constitution/README.md.
5. --commit: one commit on HEAD, authored by the site, dated noon in Dhaka on the retrieval day, `In-force:`
   that day (the site gives its texts no date; the latest change the footnotes name is the Constitution
   (Fifteenth Amendment) Act, 2011); committer Lexifina, dated now, never earlier than HEAD's committer date.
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

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'http://bdlaws.minlaw.gov.bd/upload/act/2022-04-18-13-27-54-Scheudle__367.pdf'
PAGE = 'http://bdlaws.minlaw.gov.bd/act-367.html'
PDF = 'Scheudle__367.pdf'
OUT = ROOT / 'constitution' / 'schedules'
NAMES = [('FIRST SCHEDULE', 'first-schedule', 'First Schedule'),
         ('Second Schedule', 'second-schedule', 'Second Schedule'),
         ('THIRD SCHEDULE', 'third-schedule', 'Third Schedule'),
         ('FOURTH SCHEDULE', 'fourth-schedule', 'Fourth Schedule'),
         ('FIFTH SCHEDULE', 'fifth-schedule', 'Fifth Schedule'),
         ('SIXTH SCHEDULE', 'sixth-schedule', 'Sixth Schedule'),
         ('SEVENTH SCHEDULE', 'seventh-schedule', 'Seventh Schedule')]
CHARS = {'': '—', '': '–', '\r': ''}
FOOTER = re.compile(r'^\s*\S?Legislative & Parliamentary Affairs Division\s*$')
PAGENO = re.compile(r'^\s*(?:6[2-9]|7[0-9]|80)\s*$')
NOTE = re.compile(r'^\s{0,4}(\d{1,2}) ?(?=[A-Z"\u201c\u2018]|paragraphs? )')
MARK = re.compile(r'(?<![\w.,])(\d{1,2}) ?\[')
MARGIN_COL = 74
WATERMARK = {'Legislative', '&', 'Parliam', 'entary', 'Affairs', 'D', 'ivision'}
COMMITTER = ('Lexifina', 'bangladesh-law@lexifina.com')
AUTHOR = ('Laws of Bangladesh (Legislative and Parliamentary Affairs Division)', 'bdlaws@bdlaws-minlaw-gov-bd.invalid')


def text(pdf: Path, *mode: str) -> str:
    out = subprocess.run(['pdftotext', '-enc', 'UTF-8', *mode, str(pdf), '-'], capture_output=True, check=True)
    t = out.stdout.decode('utf-8')
    for a, b in CHARS.items():
        t = t.replace(a, b)
    return t


def margin_col(lines: list) -> int:
    """The page's marginal-note column: the commonest start of text set off by 4+ spaces past MARGIN_COL."""
    cols = [m.start(2) for l in lines for m in [re.match(r'^(.*?\S)?\s{4,}(\S.*)$', l)] if m and m.start(2) >= MARGIN_COL]
    return max(set(cols), key=cols.count) if cols else 0


def split_line(line: str, col: int) -> tuple:
    if col and len(line) > col and line[col - 1] == ' ' and line[col] != ' ':
        return line[:col].rstrip(), line[col:].strip()
    m = re.match(r'^(.*\S) ([A-Z][a-z]+)$', line)  # a justified line pushing the note to a single space
    if col and m and len(line) > 78 and m.start(2) >= MARGIN_COL:
        return m.group(1), m.group(2)
    return line, ''


def parse(lay: str) -> list:
    """[(file name, title, [lines])] in order."""
    units, cur = [], None
    para, margin, pending, first_ind = [], None, [], 0

    def flush():
        nonlocal para
        if para and cur is not None:
            s = ''
            for piece in para:
                s = s[:-1] + piece if s.endswith('-') and not s.endswith(' -') else (s + ' ' + piece if s else piece)
            cur[2].append(s)
        para = []
        if cur is not None:
            cur[2].extend(pending)
        pending.clear()

    for page in lay.split('\f'):
        lines = [l for l in page.split('\n') if not FOOTER.match(l) and not PAGENO.match(l)]
        k = next((i for i, l in enumerate(lines) if NOTE.match(l)), len(lines))
        body, foot = lines[:k], lines[k:]
        notes = []
        for l in foot:
            m = NOTE.match(l)
            if m:
                notes.append([l[m.end():].strip()])
            elif l.strip():
                notes[-1].append(l.strip())
        notes = [' '.join(n) for n in notes]
        marks = {}
        for l in body:
            for m in MARK.finditer(l):
                marks.setdefault(m.group(1), None)
        if len(marks) != len(notes):
            sys.exit(f'page {lay.split(chr(12)).index(page)}: {len(marks)} markers, {len(notes)} footnotes: {notes[:1]}')
        bynum = dict(zip(marks, notes))
        local = {}

        def sub(m):
            n = m.group(1)
            if n not in local:  # first use on this page: the note joins the file the marker is in
                cur[3].append((len(cur[3]) + 1, bynum[n]))
                local[n] = len(cur[3])
            return f'[^{local[n]}]['

        col = margin_col(body) if cur is not None and cur[0] == 'fourth-schedule' else 0
        for l in body:
            heading = False
            for head, name, title in NAMES:
                if re.match(r'^\s*(?:\d{1,2} ?\[)?\[?' + head + r'\b', l):
                    flush()
                    if cur is not None:
                        units.append(cur)
                    cur = (name, title, [], [])
                    col = margin_col(body) if name == 'fourth-schedule' else 0
                    local, heading = {}, True
                    break
            main, side = split_line(l, col)
            ind = len(main) - len(main.lstrip())
            bare = main.strip()
            # a line stands alone if it is a heading: far right (signatures), or centred and in capitals or brackets
            alone = (heading and len(bare) < 40) or ind >= 40 or (ind >= 15 and len(bare) < 70 and (bare.startswith('[') or bare.upper() == bare))
            hanging = para and first_ind < 5 and ind <= 12  # (a), (b) items: their own lines are indented
            if not bare or alone or (5 <= ind < 15 and not hanging):
                flush()
            if not para:
                first_ind = ind
            if side:
                if margin is None:
                    margin = [side]
                    (pending if para or not bare else cur[2]).append(('margin', margin))
                else:
                    margin.append(side)
            else:
                margin = None
            if not bare:
                continue
            if alone:
                para = [MARK.sub(sub, bare)]
                flush()
                continue
            para.append(MARK.sub(sub, main.strip()))
    flush()
    units.append(cur)
    return units


def render(unit) -> str:
    name, title, items, notes = unit
    out = [f'# {title}']
    for it in items:
        if isinstance(it, tuple):
            out.append('## ' + ' '.join(it[1]))
        else:
            out.append(it)
    out.append('')
    out += [f'[^{n}]: {t}' for n, t in sorted(notes)]
    return '\n'.join(out) + '\n'


def keep(s: str) -> str:
    return re.sub(r'[^A-Za-z0-9]', '', s)


def covered(piece: str, stream: str, start: int) -> int:
    """End offset in stream after finding piece whole or in <= 3 consecutive parts from start, else -1."""
    pos, rest = start, piece
    for _ in range(3):
        i = stream.find(rest, pos)
        if i >= 0:
            return i + len(rest)
        lo, hi = 0, len(rest)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if stream.find(rest[:mid], pos) >= 0:
                lo = mid
            else:
                hi = mid - 1
        if lo < 20:
            return -1
        pos = stream.find(rest[:lo], pos) + lo
        rest = rest[lo:]
    return -1


def check(units: list, raw: str) -> tuple:
    lines = [l for l in raw.split('\n') if l.strip() not in WATERMARK and not FOOTER.match(l)]
    stream = keep(MARK.sub('[', '\n'.join(lines)))
    ok = bad = 0
    for name, title, items, notes in units:
        for it in [x for x in items if not isinstance(x, tuple)] + [' '.join(x[1]) for x in items if isinstance(x, tuple)] + [t for _, t in notes]:
            piece = keep(re.sub(r'\[\^\d+\]', '', it))
            if not piece:
                continue
            if covered(piece, stream, 0) >= 0:
                ok += 1
            else:
                bad += 1
                print('NOT FOUND', name, it[:90])
    return ok, bad


def git(*a, env=None):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True, env=env).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, type=Path)
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    a.src.mkdir(parents=True, exist_ok=True)
    pdf = a.src / PDF
    if not pdf.exists():
        req = urllib.request.Request(SOURCE, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=300) as r:
            pdf.write_bytes(r.read())
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    units = parse(text(pdf, '-layout', '-nodiag'))
    ok, bad = check(units, text(pdf, '-raw'))
    print(f'{ok}/{ok + bad} paragraphs and footnotes match the PDF')
    if bad:
        sys.exit(1)
    OUT.mkdir(parents=True, exist_ok=True)
    for u in units:
        (OUT / f'{u[0]}.md').write_text(render(u), encoding='utf-8', newline='\n')
    (OUT / 'index.txt').write_text('\n'.join(u[0] for u in units) + '\n', encoding='utf-8', newline='\n')
    readme = ROOT / 'constitution' / 'README.md'
    r = readme.read_text(encoding='utf-8')
    section = ('\n## Schedules\n\n`constitution/schedules/`: the First and Third to Seventh Schedules (and the one-line note on the '
               'omitted Second Schedule), one file each, from the PDF the site links from the Act\'s page '
               f'({PAGE}): {SOURCE} (sha256 `{sha}`), retrieved {dt.date.today().isoformat()}. Each page\'s footnotes '
               'are kept word for word, numbered through each file. The Fourth Schedule\'s marginal notes are `##` lines. '
               'See tools/constitution/schedules.py.\n')
    r = re.sub(r'\n## Schedules\n.*?(?=\n## |\Z)', '', r, flags=re.S)
    r = r.replace('\n## Reproduce', section + '\n## Reproduce') if '\n## Reproduce' in r else r + section
    readme.write_text(r, encoding='utf-8', newline='\n')
    if a.commit:
        day = dt.date.today().isoformat()
        floor = int(git('log', '-1', '--format=%ct', 'HEAD').strip())
        now = max(int(dt.datetime.now(dt.timezone.utc).timestamp()), floor)
        env = dict(os.environ, GIT_AUTHOR_NAME=AUTHOR[0], GIT_AUTHOR_EMAIL=AUTHOR[1],
                   GIT_AUTHOR_DATE=f'{day}T12:00:00+06:00', GIT_COMMITTER_NAME=COMMITTER[0],
                   GIT_COMMITTER_EMAIL=COMMITTER[1], GIT_COMMITTER_DATE=f'{now} +0000')
        git('add', 'constitution/schedules', 'constitution/README.md', 'tools/constitution/schedules.py')
        msg = ('Constitution: the First and Third to Seventh Schedules\n\n'
               'The Schedules as the Laws of Bangladesh site prints them in the PDF linked from the Act\'s page.\n\n'
               f'In-force: {day}\nSource: {SOURCE}\nKind: constitution\n')
        git('-c', f'user.name={COMMITTER[0]}', '-c', f'user.email={COMMITTER[1]}', 'commit', '-q', '-m', msg, env=env)
        print(git('log', '-1', '--format=%H'))


if __name__ == '__main__':
    main()
