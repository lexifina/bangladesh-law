# The Constitution of the People's Republic of Bangladesh

The Constitution of the People's Republic of Bangladesh (গণপ্রজাতন্ত্রী বাংলাদেশের সংবিধান), 1972, as the Laws of
Bangladesh site of the Legislative and Parliamentary Affairs Division (http://bdlaws.minlaw.gov.bd) publishes it: the current text,
as amended to The Constitution (Seventeenth Amendment) Act, 2018 (সংবিধান (সপ্তদশ সংশোধন) আইন, ২০১৮ (২০১৮ সনের ২৯ নং আইন)), the latest amending Act its footnotes name.

- `constitution/`: the English text, one file per Article (175 files with title.md; `index.txt` gives the
  order).
- `constitution/bn/`: the Bengali text, with the same file names (171 files with title.md). Under the
  proviso to Article 153(3), where the two texts conflict, the Bengali text prevails.

Each file keeps the site's footnotes word for word (`[^n]`); they say which Act inserted, substituted or omitted
which words. Omitted Articles, Parts and Chapters keep a file saying so (`article-58A.md`, `chapter-IIA.md`,
`part-VIA.md`).

## Sources

Retrieved 2026-12-10:

| Page | URL | sha256 |
| --- | --- | --- |
| `act-367.html` | http://bdlaws.minlaw.gov.bd/act-367.html | `f1ce3c91a62909491060627d445e62478dc310088c0f623bbaed36b5256c0b68` |
| `act-details-367.html` | http://bdlaws.minlaw.gov.bd/act-details-367.html | `17b9ae9e56bea74692f2148cfaac9e250ade7d0d90ad1c5c00dfdfc97a7821d9` |
| `act-957.html` | http://bdlaws.minlaw.gov.bd/act-957.html | `60433493bf9241572d8bd2062c5dee5f1b0014755036894ec48be43224b9a5ea` |
| `act-details-957.html` | http://bdlaws.minlaw.gov.bd/act-details-957.html | `82f85d89da9bb9eac8f128edbde79c0de2864b11239493c459d119d6829ae2bc` |

The English text on `main` was checked against the site on 2026-12-10: the same rendering, byte for byte. The site
gives its texts no date, so each version here is dated by the day it was retrieved.

## What the site's text does not show

No Act amending the Constitution has been made since 2018 (checked to 2026-12-10). The site's text does not reflect
these judgments of the Supreme Court:

- the Sixteenth Amendment declared void (Appellate Division, 3 July 2017; review dismissed 20 October 2024);
  Article 96 still reads as that Act substituted it;
- the Appellate Division's 2011 judgment on the Thirteenth Amendment (non-party care-taker government) set
  aside on review (Appellate Division, 20 November 2025), the restored provisions to apply prospectively;
- sections 20 and 21 of the Fifteenth Amendment Act (which omitted Article 58A and Chapter IIA) and Articles
  7A, 7B and 44(2) as that Act made them held void (High Court Division, 17 December 2024; appeals dismissed by
  the Appellate Division on 9 July 2026).

The files follow the site, except Article 58A and Chapter IIA (Articles 58B to 58E), restored in the
English text from the Constitution (Thirteenth Amendment) Act, 1996 as set out word for word in the
Appellate Division's 2011 judgment <https://www.supremecourt.gov.bd/resources/documents/526214_13thAmet.pdf> (sha256
`cc1aa3e8f5f3838b5b2cd1757690b3ad6e798e6b23faa21278fffcf49566a2f6`), with the headings of the site's
contents page of 30 July 2010 <https://web.archive.org/web/20100730133947id_/http://bdlaws.minlaw.gov.bd:80/pdf_part.php?id=367> (sha256
`d22c8a7bc5b693acf353055b36cba9142b8d466d73df0efa5adac407b6cbcf54`); see tools/constitution/caretaker.py.
constitution/bn/ still prints them as omitted.
Articles 7A and 7B and clause (2) of Article 44 are printed as void in both texts, as declared by the
High Court Division's judgment of 17 December 2024 <https://supremecourt.gov.bd/resources/documents/2990353_WPNo9935and12431of2024.pdf> (sha256
`2652690dbbefe5066f768ed22da3754d39cdea19ef0e2bf630e236f09a1cc0a4`); see tools/constitution/void.py.

## Schedules

`constitution/schedules/`: the First and Third to Seventh Schedules (and the one-line note on the omitted Second Schedule), one file each, from the PDF the site links from the Act's page (http://bdlaws.minlaw.gov.bd/act-367.html): http://bdlaws.minlaw.gov.bd/upload/act/2022-04-18-13-27-54-Scheudle__367.pdf (sha256 `671a534860d344ada60c3d31a80b88f67d56b4f9b590eba248bca8aab171982a`), retrieved 2026-12-10. Each page's footnotes are kept word for word, numbered through each file. The Fourth Schedule's marginal notes are `##` lines. See tools/constitution/schedules.py.

`notes.json` lists the provisions a judgment of the Supreme Court has annulled or restored, with the words of each order; see tools/constitution/notes.py.

## Reproduce

    python -X utf8 tools/constitution/append.py --src DIR

fetches the four pages, checks the English files, writes `constitution/bn/` and this file; `--commit` also
commits them. See the tool's docstring.
