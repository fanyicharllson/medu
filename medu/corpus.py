"""
The test corpus: sentences with the result we expect from Medu.

Owner: Charllson (data: Rydell)
File:  corpus/sentences.csv   (UTF-8, comma separated)

    id, medumba, english, type, expected, error, note

    type      statement | negation | question | possessive | number | adjective |
              two clauses | ...   (what the sentence shows)
    expected  accept | reject
    error     for reject only, the kind of mistake:
                spelling   -> must be rejected by the lexer      (E1xx)
                word order -> must be rejected by the parser     (E2xx)
                agreement / tense -> rejected by the checker     (E3xx)

`medu corpus` and tests/test_corpus.py run every row and compare.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from medu.analysis import SentenceReport, analyse
from medu.languages import Language

STAGE_OF_ERROR = {
    "spelling": "lexical", "unknown word": "lexical", "syllable": "lexical",
    "character": "lexical",
    "word order": "syntax", "missing verb": "syntax", "syntax": "syntax",
    "agreement": "semantic", "tense": "semantic", "meaning": "semantic",
}


@dataclass
class Row:
    id: str
    medumba: str
    english: str
    type: str
    expected: str           # accept | reject
    error: str = ""
    note: str = ""


@dataclass
class Result:
    row: Row
    report: SentenceReport
    passed: bool
    why: str = ""


def load(path: Path) -> list[Row]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [Row(**{k: (v or "").strip() for k, v in rec.items() if k in Row.__annotations__})
                for rec in csv.DictReader(f) if (rec.get("medumba") or "").strip()]


def run(rows: list[Row], lang: Language) -> list[Result]:
    results = []
    for row in rows:
        reports = analyse(row.medumba, lang)
        results.append(_judge(row, reports[0], len(reports)))   # one row = one sentence
    return results


def _judge(row: Row, report: SentenceReport, count: int) -> Result:
    want = row.expected.lower()
    if count != 1:
        return Result(row, report, False, f"the row holds {count} sentences, not 1")
    if want == "accept":
        if report.accepted:
            return Result(row, report, True)
        e = report.errors[0]
        return Result(row, report, False, f"rejected: {e.code} {e.message}")
    if report.accepted:
        return Result(row, report, False, "accepted, but it is labelled as a mistake")
    stage = STAGE_OF_ERROR.get(row.error.lower())
    if stage and stage != report.stage:
        return Result(row, report, False,
                      f"rejected for the wrong reason: a {row.error} mistake should be "
                      f"a {stage} error, Medu found a {report.stage} error "
                      f"({report.errors[0].code})")
    return Result(row, report, True)
