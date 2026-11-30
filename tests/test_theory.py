"""The grammar of the report is the grammar of the code."""

from itertools import product
from pathlib import Path

import pytest

from medu import analysis, corpus, languages, parser_text
from medu import grammars as gr
from medu.tokens import PUNCT, WORD, Token

LANG = languages.load("medumba")
ROOT = Path(__file__).resolve().parent.parent

# One token per category, with that single meaning: no word has two categories,
# so only the grammar decides.
WORDS = {
    "PRON": ("mə", {"pos": "prn"}), "NOUN": ("mbʉ", {"pos": "n"}),
    "NAME": ("Ariane", {"pos": "np"}), "VERB": ("jʉ", {"pos": "v"}),
    "MARKER": ("kə̀", {"pos": "part", "tags": ["neg"]}), "ADJ": ("ndʉb", {"pos": "adj"}),
    "ADV": ("nkòg", {"pos": "adv"}), "POSS": ("yɑm", {"pos": "poss"}),
    "NUM": ("tad", {"pos": "num"}), "DEM": ("yə̂n", {"pos": "dem"}),
    "CONJ": ("mbɑ̀", {"pos": "cnj"}), "QST": ("ki", {"pos": "part", "tags": ["qst"]}),
}


def code_accepts(categories) -> bool:
    toks = []
    for col, c in enumerate(categories, start=1):
        if c == "END":
            toks.append(Token(PUNCT, ".", None, 1, col))
        else:
            text, entry = WORDS[c]
            toks.append(Token(WORD, text, [{"medumba": text, "gloss_en": ["x"], **entry}], 1, col))
    results = parser_text.parse_all(toks, LANG)
    return len(results) == 1 and results[0].accepted


def test_final_grammar_is_ll1():
    assert gr.ll1_table(gr.G2)[1] == []


def test_unambiguous_rewrite():
    words = "PRON VERB NOUN ADJ NOUN END".split()
    assert gr.count_trees(gr.G1, words) == 2
    assert gr.count_trees(gr.G2, words) == 1
    assert all(gr.count_trees(gr.G2, s) == 1 for s in gr.language(gr.G2, 5))


def test_the_three_grammars_accept_the_same_sentences():
    assert gr.language(gr.G0, 5) == gr.language(gr.G1, 5) == gr.language(gr.G2, 5)


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_code_accepts_exactly_the_grammar(n):
    wanted = gr.language(gr.G2, n + 1)
    for s in product(WORDS, repeat=n):
        s = s + ("END",)
        assert code_accepts(s) == (s in wanted), s


def test_code_accepts_longer_grammar_sentences():
    for s in sorted(gr.language(gr.G2, 5)):
        assert code_accepts(s), s


def test_ll1_driver_agrees_with_the_corpus():
    for row in corpus.load(ROOT / "corpus" / "sentences.csv"):
        r = analysis.analyse(row.medumba, LANG)[0]
        if r.tree is not None:
            assert gr.ll1_parse(gr.G2, [leaf.label for leaf in r.tree.leaves()])[0], row.id


def test_slr1_noun_phrase():
    assert gr.slr_table(gr.NP)[1] == []
    wanted = gr.language(gr.NP, 5)
    for n in range(1, 5):
        for s in product(gr.terminals(gr.NP), repeat=n):
            assert gr.slr_parse(gr.NP, s)[0] == (s in wanted), s


def test_textbook_first_follow_and_tables():
    g = gr.grammar("E → T E2\nE2 → + T E2 | ε\nT → F T2\nT2 → * F T2 | ε\nF → ( E ) | id")
    assert gr.first_sets(g)["E"] == {"(", "id"}
    assert gr.follow_sets(g)["F"] == {"+", "*", ")", "$"}
    assert gr.ll1_table(g)[1] == []
    h = gr.grammar("E → E + T | T\nT → T * F | F\nF → ( E ) | id")
    assert len(gr.lr0(h)[0]) == 12 and gr.slr_table(h)[1] == []
