"""Exam features: automata, DFA lexer, LL(1) grammar parser, recovery,
agreement checks, parse trees, token table and the corpus."""

import itertools
import re
from pathlib import Path

import pytest

from medu import analysis, automata, corpus, languages, lexspec, mode2, tree, ui
from medu.cli import main
from medu.errors import MeduError
from medu.lexer import tokenize_text
from medu.tokens import ERROR

LANG = languages.load("medumba")
ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Automata: Thompson -> subset construction -> minimisation
# ---------------------------------------------------------------------------

REGEXES = ["ab*a", "(a|b)*abb", "a+b?", "(ab|a)(ba|a)*", "ε|a(b|ε)", "((a|b)(a|b))*"]


def _words(alphabet="ab", longest=6):
    for n in range(longest + 1):
        for w in itertools.product(alphabet, repeat=n):
            yield "".join(w)


@pytest.mark.parametrize("rx", REGEXES)
def test_nfa_dfa_and_minimal_dfa_agree_with_python_re(rx):
    nfa = automata.regex_to_nfa(rx)
    dfa = automata.subset_construction(nfa)
    small = automata.minimise(dfa)
    python = re.compile(rx.replace("ε", ""))
    for w in _words():
        expected = python.fullmatch(w) is not None
        assert dfa.accepts(w) == expected, (rx, w)
        assert small.accepts(w) == expected, (rx, w)
    assert len(small.states) <= len(dfa.states)


def test_classic_textbook_example_minimises_to_four_states():
    # (a|b)*abb: the dragon-book example, minimal DFA has 4 states
    assert len(automata.regex_to_min_dfa("(a|b)*abb").states) == 4


def test_minimisation_records_its_rounds():
    steps = []
    nfa = automata.regex_to_nfa("(a|b)*abb")
    automata.minimise(automata.subset_construction(nfa), steps)
    assert len(steps) >= 2 and all(isinstance(block, list) for block in steps[0])


def test_trace_shows_where_a_word_is_rejected():
    dfa = automata.regex_to_min_dfa(lexspec.WORD_SHAPE, "WORD")
    verdict, trace = dfa.run(lexspec.syllable_symbols("mbtr"))
    assert verdict is None and trace[-1][2] is None


# ---------------------------------------------------------------------------
# Lexical specification of Medumba
# ---------------------------------------------------------------------------

def test_syllable_symbols_split_tone_marks():
    assert lexspec.syllable_symbols("nɛ̌n") == ["N", "V", "T", "N"]


@pytest.mark.parametrize("word", ["mə", "nɛ̌n", "mɛ̀nnzwi", "ntsə", "ŋ̂", "ywɛ̀n", "bɑhɑ"])
def test_real_words_have_a_valid_shape(word):
    assert lexspec.valid_shape(word)


@pytest.mark.parametrize("word", ["mbtr", "zzk", "kptl"])
def test_impossible_words_break_the_syllable_rule(word):
    assert not lexspec.valid_shape(word)


def test_almost_every_dictionary_word_has_a_valid_shape():
    words = [w for e in LANG.entries for w in e["medumba"].split() if not w[:1].isupper()]
    good = sum(lexspec.valid_shape(w) for w in words)
    assert good / len(words) > 0.99


def test_particles():
    assert lexspec.particle_class("kə̀") == "NEG"
    assert lexspec.particle_class("ki") == "QST"
    assert lexspec.particle_class("zi") is None


# ---------------------------------------------------------------------------
# Lexer: E105, recovery mode
# ---------------------------------------------------------------------------

def test_e105_for_a_word_that_breaks_the_syllable_rule():
    with pytest.raises(MeduError) as e:
        tokenize_text("mbtr zi.", LANG)
    assert e.value.code == "E105"


def test_recovery_mode_keeps_going_after_lexical_errors():
    errors = []
    toks = tokenize_text("mə zii. a jʉʉ. bo zi.", LANG, errors=errors)
    assert [e.code for e in errors] == ["E101", "E101"]
    assert sum(t.kind == ERROR for t in toks) == 2


# ---------------------------------------------------------------------------
# Parser, checker, English
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, english", [
    ("mə yən mbʉ yɑm.", "I saw my dog."),
    ("mə yən ndʉb mbʉ.", "I saw the big* dog."),
    ("ndʉb mbʉ zi.", "The big* dog slept."),
    ("mɛn cə̂n nɛ̌n zi.", "These children are sleeping."),
    ("mə yən mɛn bɑhɑ cə̂n.", "I saw these two children."),
    ("mɑ ɑm bwə caŋ.", "My mother cooked* the food*."),
    ("tɑ swɛn ngab tɑn.", "The father sold five chickens*."),
])
def test_noun_phrases_with_possessives_numbers_demonstratives(text, english):
    assert mode2.translate(text, LANG).lines == [english]


@pytest.mark.parametrize("text, code", [
    ("mə yən mɛn sə̂n.", "E321"),       # class 5 demonstrative, class 1/6 noun
    ("mɑ yɑm bwə caŋ.", "E321"),       # class 1 possessive, class 3 noun
    ("mɛn bɑhɑ yə̂n zi.", "E322"),      # two (plural) + this (singular)
    ("mə àʼ jʉ nkòg.", "E313"),        # future + yesterday
    ("mə zi mbʉ jʉ.", "E203"),         # second verb without 'and'
])
def test_errors(text, code):
    with pytest.raises(MeduError) as e:
        mode2.translate(text, LANG)
    assert e.value.code == code


def test_agreement_error_suggests_the_right_word():
    with pytest.raises(MeduError) as e:
        mode2.translate("mə yən mɛn sə̂n.", LANG)
    assert "yə̂n" in e.value.hint


def test_panic_mode_reports_every_sentence():
    reports = analysis.analyse("mə zi.\nmə kə̀.\nmbtr zi.\nmə yən mɛn sə̂n.\nbo jʉ.", LANG)
    assert [r.accepted for r in reports] == [True, False, False, False, True]
    assert [r.stage for r in reports] == [None, "syntax", "lexical", "semantic", None]


def test_annotated_tree_and_gloss():
    ui.setup(False)
    r = analysis.analyse("mə kə̀ jʉ ntsə.", LANG)[0]
    drawing = tree.render(r.tree)
    for part in ("<sentence>", "<subject>", "<predicate>", "MARKER", "VERB", "person=1"):
        assert part in drawing
    assert r.gloss == "mə=I · kə̀=not · jʉ=eat · ntsə=water"


def test_rejected_tree_marks_the_wrong_word():
    ui.setup(False)
    r = analysis.analyse("mə yən mɛn sə̂n.", LANG)[0]
    assert "× E321" in tree.render(r.tree)


def test_token_table_columns():
    rows = analysis.token_rows(tokenize_text("mə kə̀ jʉ.", LANG), LANG)
    assert rows[0][:2] == ["mə", "WORD"] and "person=1" in rows[0][3]
    assert rows[1][1] == "NEG"
    assert rows[3][1] == "PUNCT"


def test_stats():
    s = analysis.stats("mə kə̀ jʉ. a yən mbʉ ki?", LANG)
    assert s.words == 7 and s.by_class["PUNCT"] == 2 and s.with_tone == 1


# ---------------------------------------------------------------------------
# The corpus (Part 6 B: automated test of the whole corpus)
# ---------------------------------------------------------------------------

ROWS = corpus.load(ROOT / "corpus" / "sentences.csv")


def test_corpus_size_matches_the_exam():
    accept = [r for r in ROWS if r.expected == "accept"]
    reject = [r for r in ROWS if r.expected == "reject"]
    assert len(ROWS) >= 40 and len(accept) >= 30 and len(reject) >= 10


@pytest.mark.parametrize("result", corpus.run(ROWS, LANG), ids=lambda r: r.row.id)
def test_corpus_sentence(result):
    assert result.passed, result.why


def test_exam_lexicon_has_80_words():
    lines = (ROOT / "corpus" / "lexicon.csv").read_text(encoding="utf-8").splitlines()
    filled = [line for line in lines[1:] if not line.startswith(",")]
    assert len(filled) >= 80


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def _run(capsys, *argv):
    code = main(["--no-color", *argv])
    return code, capsys.readouterr().out


def test_cli_tree(capsys):
    code, out = _run(capsys, "tree", "mə kə̀ jʉ.")
    assert code == 0 and "<sentence>" in out and "Gloss" in out and "I did not eat." in out


def test_cli_tokens(capsys):
    code, out = _run(capsys, "tokens", "mə kə̀ jʉ.")
    assert code == 0 and "token class" in out and "NEG" in out


def test_cli_check_lists_every_sentence(capsys):
    code, out = _run(capsys, "check", "mə zi. mə kə̀. bo jʉ.")
    assert code == 1 and "2 accepted, 1 rejected" in out


def test_cli_corpus(capsys):
    code, out = _run(capsys, "corpus")
    assert code == 0 and f"{len(ROWS)}/{len(ROWS)}" in out


def test_cli_stats(capsys):
    code, out = _run(capsys, "stats", "samples/sentences.mdt")
    assert code == 0 and "Tone marks" in out
