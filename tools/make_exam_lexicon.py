"""
Make corpus/lexicon.csv: the exam lexicon (Part 1 ii, at least 80 words).

It takes the words below from Medu's dictionary (data/languages/medumba) with
their category, noun class, number, person, tense and meanings, grouped by
the exam's topics. Words the dictionary does not have yet are written as
rows "TO FILL" for Rydell (our Medumba speaker) to complete.

    python tools/make_exam_lexicon.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from medu import languages  # noqa: E402
from medu.analysis import CATEGORY_NAMES  # noqa: E402
from medu.meaning import word_of  # noqa: E402

# (word, part of speech in the dictionary, topic)
WORDS = [
    # greetings and polite words
    ("càʼtə̌", "v", "greetings"), ("mə càʼtə̌", "ij", "greetings"),
    ("nkə̂bnjʉ", "n", "greetings"), ("mfə̌dnjʉ", "n", "greetings"), ("twəʼ", "n", "greetings"),
    ("lɑ̀btə̌", "v", "greetings"), ("ŋ̂", "ij", "greetings"), ("nga", "ij", "greetings"),
    # people and family
    ("mə", "prn", "people"), ("wʉ", "prn", "people"), ("a", "prn", "people"),
    ("bag", "prn", "people"), ("bin", "prn", "people"), ("bo", "prn", "people"),
    ("mɑ", "n", "family"), ("tɑ", "n", "family"), ("mɛn", "n", "family"),
    ("mɛ̀nnzwi", "n", "family"), ("mɑndùm", "n", "family"), ("ngòn", "n", "family"),
    ("tǔnndɑ", "n", "family"), ("bə̀nntʉ̀n", "n", "family"),
    # market
    ("swɛn", "v", "market"), ("nkɑb", "n", "market"), ("be", "v", "market"),
    ("kàg", "n", "market"), ("ntɑ", "v", "market"),
    # numbers
    ("ncʉʼ", "num", "numbers"), ("bɑhɑ", "num", "numbers"), ("tad", "num", "numbers"),
    ("kuɑ̀", "num", "numbers"), ("tɑn", "num", "numbers"), ("ntogə", "num", "numbers"),
    ("sɑ̀mmbɑhɑ", "num", "numbers"), ("fomə", "num", "numbers"), ("bwə̀ʼə", "num", "numbers"),
    ("gham", "num", "numbers"), ("nkʉ", "num", "numbers"), ("ncaʼ", "num", "numbers"),
    # food
    ("caŋ", "n", "food"), ("ntsə", "n", "food"), ("jʉ", "v", "food"), ("nu", "v", "food"),
    ("kə̀lɔ̀", "n", "food"), ("ngab", "n", "food"), ("mbwə", "n", "food"),
    ("bwə", "v", "food"), ("mbogə", "n", "food"),
    # transport and places
    ("yanbàʼ", "n", "transport"), ("nzə̌", "n", "transport"), ("nɛ̀nə", "v", "transport"),
    ("səʼ", "v", "transport"), ("zìnə", "v", "transport"), ("laʼ", "n", "transport"),
    ("bàʼ", "n", "transport"), ("ndɑ", "n", "transport"),
    # school
    ("buʼŋwàʼnì", "n", "school"), ("dìbɑ̀ngàŋwàʼnì", "n", "school"), ("fə", "n", "school"),
    ("lem", "n", "school"), ("jǔncobe", "n", "school"), ("cobə", "v", "school"),
    ("yən", "v", "school"), ("juʼu", "v", "school"),
    # everyday words used in the corpus
    ("mbʉ", "n", "animals"), ("zi", "v", "everyday"), ("fɑ", "v", "everyday"),
    ("ndʉb", "adj", "describing"), ("nswə", "adj", "describing"), ("fogə", "adj", "describing"),
    ("nkòg", "adv", "time"), ("sɛn", "adv", "time"), ("ndɔ̌nni", "adv", "time"),
    # grammar words
    ("kə̀", "part", "grammar"), ("fə̀", "part", "grammar"), ("àʼ", "part", "grammar"),
    ("nɛ̌n", "v", "grammar"), ("nùm", "part", "grammar"), ("ki", "part", "grammar"),
    ("mbɑ̀", "cnj", "grammar"),
    ("yɑm", "poss", "grammar"), ("ɑm", "poss", "grammar"), ("sɑm", "poss", "grammar"),
    ("yubə", "poss", "grammar"),
    ("yə̂n", "dem", "grammar"), ("sə̂n", "dem", "grammar"), ("mə̂n", "dem", "grammar"),
    ("cə̂n", "dem", "grammar"),
]

# Exam topics the dictionary has no word for yet: Rydell fills these in
TO_FILL = [
    ("hello", "greetings"), ("goodbye", "greetings"), ("brother", "family"),
    ("sister", "family"), ("friend", "family"), ("market", "market"), ("buy", "market"),
    ("salt", "market"), ("price", "market"), ("meat", "food"), ("fish", "food"),
    ("maize / corn", "food"), ("motorbike", "transport"), ("school", "school"),
    ("teacher", "school"), ("read", "school"), ("write", "school"), ("pen", "school"),
]

# Better English than the automatic one; not confirmed by a speaker yet
PROPOSED = {"nkɑb": "money", "ncʉʼ": "one"}

HEAD = ["word", "category", "noun_class", "number", "person", "tense", "english",
        "french", "topic", "status"]


def row_for(lang, word: str, pos: str, topic: str) -> list[str]:
    g = lang.grammar
    found = [e for e in lang.entries if e["medumba"] == word and e["pos"] == pos]
    if not found:
        raise SystemExit(f"not in the dictionary: {word} ({pos})")
    e = found[0]
    cls = str(e.get("noun_class") or "")
    cls = "" if cls in ("X", "None") else cls
    number = "/".join(sorted({g.get("noun_classes", {}).get(c, "") for c in cls.split("/")} - {""}))
    person = ""
    pron = g.get("pronouns", {}).get(word)
    if pron and pos == "prn":
        person, number = str(pron["person"]), pron["number"]
    poss = g.get("possessives", {}).get(word)
    if poss and pos == "poss":
        person, number = str(poss["person"]), poss["number"]
    tags = g.get("marker_tags", {})
    tense = "/".join(tags[t] for t in e.get("tags", []) if t in tags)
    if word in g.get("aux_verbs", {}):
        tense = "progressive (before a verb)"
    if word in g.get("time_adverbs", {}):
        tense = g["time_adverbs"][word]
    english = PROPOSED.get(word) or (pron["en"] if pron and pos == "prn" else word_of(e, word).en)
    if english.startswith("["):
        english = ""
    english = {"(-ing)": "-ing"}.get(english, english)
    if not english and "neg" in e.get("tags", []):
        english = "not"
    if not english and tense:
        english = {"past": "(past marker)", "future": "will (future marker)",
                   "habitual": "always (habit marker)"}.get(tense, tense)
    if not english and "qst" in e.get("tags", []):
        english = "(question word)"
    status = ("checked" if e.get("gloss_en") or e.get("sources") == ["grammar.json"]
              else "automatic meaning: Rydell to check")
    if word in PROPOSED:
        status = "proposed meaning: Rydell to check"
    if pron and pos == "prn":
        status = "from grammar.json: Rydell to check"
    if "grammar.json" in e.get("sources", []):
        status = "from Apertium grammar tags: Rydell to check"
    return [word, CATEGORY_NAMES.get(pos, pos), cls, number, person, tense, english,
            "; ".join(e.get("gloss_fr", [])[:2]), topic, status]


def main() -> None:
    lang = languages.load("medumba")
    rows = [row_for(lang, w, pos, topic) for w, pos, topic in WORDS]
    rows += [["", "", "", "", "", "", en, "", topic, "TO FILL: Rydell"] for en, topic in TO_FILL]
    out = ROOT / "corpus" / "lexicon.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([HEAD] + rows)
    print(f"{out.relative_to(ROOT)}: {len(WORDS)} words from the dictionary "
          f"+ {len(TO_FILL)} for Rydell to fill")


if __name__ == "__main__":
    main()
