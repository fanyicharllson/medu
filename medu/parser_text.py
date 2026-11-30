"""
③ Grammar check (Mode 2): recursive-descent parser for Medumba sentences

Owner: Charllson
Takes: list[Token] from lexer.tokenize_text + the Language (grammar.json)
Gives: list[Sentence] (the tree of each sentence)

The grammar (BNF over word categories). As written here it has an LL(1)
conflict on ADJ (NOUN ADJ NOUN is ambiguous): the parser gives the adjective to
the noun that FOLLOWS when there is one. medu/grammars.py holds the same language
without the conflict (G2), and tests/test_theory.py checks that this parser
accepts exactly G2 for short sentences. The code also looks further ahead in places
(clause_follows, marker), only
to decide the category of a word that has several.

    <text>          ::= <sentence> <text> | ε
    <sentence>      ::= <clause> <more-clauses> <question> END
    <more-clauses>  ::= CONJ <clause> <more-clauses> | ε
    <clause>        ::= <subject> <predicate> | <predicate>
    <subject>       ::= <np>
    <predicate>     ::= <markers> VERB <objects> <adverbs>
    <markers>       ::= MARKER <markers> | ε
    <objects>       ::= <np> <objects> | ε
    <adverbs>       ::= ADV <adverbs> | ε
    <np>            ::= PRON | <adjectives> <noun> <adjectives> <possessive> <numeral> <demonstrative>
    <noun>          ::= NOUN | NAME
    <adjectives>    ::= ADJ <adjectives> | ε
    <possessive>    ::= POSS | ε
    <numeral>       ::= NUM | ε
    <demonstrative> ::= DEM | ε
    <question>      ::= QST | ε

    Categories: PRON (mə I), NOUN (mbʉ dog), NAME (Ariane), VERB (jʉ eat),
    MARKER (kə̀ not · fə̀ past · àʼ future · nɛ̌n -ing · nùm always), ADJ, ADV,
    POSS (yɑm my), NUM (bɑhɑ two), DEM (yə̂n this), CONJ (and, or a comma),
    QST (ki: question word at the end), END (. ? ! or the end of the text).

One method per rule. Many Medumba words have more than one category
(ki = key or question word, sə = face or his/her). The lexer keeps every
dictionary meaning in the token; each rule takes the meaning that fits its
place, so the category is decided by the grammar.

Errors (each sentence is checked on its own, see parse_all):
    E201  a grammar word with no verb after it    (mə kə̀.)
    E202  a sentence with no verb                 (mbʉ.)
    E203  a word in a place where the grammar does not allow it, with the
          categories that were expected           (mə zi mbʉ jʉ.)

Panic-mode recovery: after an error the parser skips to the next END
(. ? !) and starts again with the next sentence, so one mistake does not
hide the others.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from medu.cleaner import keyboard
from medu.errors import MeduError
from medu.languages import Language
from medu.tokens import EOF, ERROR, PUNCT, WORD, Token

NOUNISH = {"n", "np", "prn"}
END_PUNCT = {".", "?", "!"}
CLAUSE_PUNCT = {",", ";", ":"}

# What the parser can expect after the verb (for E203 messages)
AFTER_VERB = ["a noun (object)", "an adverb", "a joining word (and)",
              "a question word (ki)", "the end of the sentence (. ? !)"]


# ---------------------------------------------------------------------------
# The tree
# ---------------------------------------------------------------------------

@dataclass
class NounPhrase:
    token: Token
    entry: dict                    # the chosen dictionary meaning
    kind: str                      # pronoun | noun | name
    pronoun: dict | None = None    # from grammar.json when kind == pronoun
    adjectives: list[tuple[Token, dict]] = field(default_factory=list)
    possessive: tuple[Token, dict] | None = None      # (token, grammar.json info)
    numeral: tuple[Token, int, dict] | None = None    # (token, value, entry)
    demonstrative: tuple[Token, dict] | None = None   # (token, grammar.json info)

    def classes(self) -> set[str]:
        """Noun classes the head noun can be in: '1/6' -> {'1', '6'}."""
        raw = str(self.entry.get("noun_class") or "")
        return {c for c in raw.split("/") if c.isdigit()}


@dataclass
class Clause:
    subject: NounPhrase | None
    markers: list[tuple[str, Token]]          # ("negative", token), ("past", token) ...
    verb_token: Token
    verb: dict
    objects: list[NounPhrase] = field(default_factory=list)
    adverbs: list[tuple[Token, dict]] = field(default_factory=list)


@dataclass
class Sentence:
    clauses: list[Clause]
    connectors: list[tuple[Token, dict | None]] = field(default_factory=list)
    question: bool = False
    question_token: Token | None = None
    end: str = "."
    end_token: Token | None = None
    leftover: list[Token] = field(default_factory=list)   # kept for older callers (always empty)
    line: int = 1
    tokens: list[Token] = field(default_factory=list)     # all tokens of this sentence


@dataclass
class Parsed:
    """One sentence of the text after parsing: its tree or its error."""
    tokens: list[Token]
    sentence: Sentence | None = None
    error: MeduError | None = None

    @property
    def accepted(self) -> bool:
        return self.error is None and self.sentence is not None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _rank(entry: dict) -> int:
    for rank, key in enumerate(("gloss_en", "gloss_en_auto", "gloss_fr")):
        if entry.get(key):
            return rank
    return 3


def _pick(token: Token, pos: set[str]) -> dict | None:
    """Best meaning of this word for the given word classes, or None."""
    found = [e for e in (token.value or []) if e.get("pos") in pos]
    return min(found, key=_rank) if found else None


def _pick_tag(token: Token, tags: set[str]) -> tuple[str, dict] | None:
    for e in token.value or []:
        for t in e.get("tags", []):
            if t in tags:
                return t, e
    return None


def _visible(text: str) -> int:
    return sum(1 for ch in text if unicodedata.category(ch) != "Mn")


def _describe(t: Token | None) -> str:
    if t is None or (t.kind == PUNCT and t.text in END_PUNCT):
        return "the end of the sentence"
    return f"'{t.text}'"


class _Parser:
    def __init__(self, tokens: list[Token], lang: Language) -> None:
        self.toks = [t for t in tokens if t.kind != EOF]
        self.i = 0
        g = lang.grammar
        self.pronouns = {keyboard(w): v for w, v in g.get("pronouns", {}).items()}
        self.pronouns_exact = g.get("pronouns", {})
        self.aux = {keyboard(w): v for w, v in g.get("aux_verbs", {}).items()}
        self.marker_tags = g.get("marker_tags", {})
        self.question_tag = g.get("question_tag", "qst")
        self.possessives = g.get("possessives", {})
        self.demonstratives = g.get("demonstratives", {})
        self.numerals = {keyboard(w): v for w, v in g.get("numerals", {}).items()}

    # -- token stream -------------------------------------------------------
    def peek(self, k: int = 0) -> Token | None:
        j = self.i + k
        return self.toks[j] if j < len(self.toks) else None

    def at_end_of_sentence(self, k: int = 0) -> bool:
        t = self.peek(k)
        return t is None or (t.kind == PUNCT and t.text in END_PUNCT)

    def is_word(self, k: int = 0) -> bool:
        t = self.peek(k)
        return t is not None and t.kind == WORD

    # -- categories ---------------------------------------------------------
    def pronoun_info(self, t: Token) -> dict | None:
        return self.pronouns_exact.get(t.text) or self.pronouns.get(keyboard(t.text))

    def can_noun(self, t: Token) -> bool:
        return self.pronoun_info(t) is not None or _pick(t, NOUNISH) is not None

    def can_verb(self, t: Token) -> bool:
        return _pick(t, {"v"}) is not None

    def marker(self, k: int = 0) -> str | None:
        """Role of a grammar word before the verb ("negative", "past" ...)."""
        t = self.peek(k)
        if t is None or t.kind != WORD:
            return None
        hit = _pick_tag(t, set(self.marker_tags))
        if hit:
            return self.marker_tags[hit[0]]
        role = self.aux.get(keyboard(t.text))
        nxt = self.peek(k + 1)
        if role and nxt is not None and nxt.kind == WORD and self.can_verb(nxt):
            return self.marker_tags.get(role, role)
        return None

    def is_question_word(self, k: int = 0) -> bool:
        t = self.peek(k)
        return (t is not None and t.kind == WORD
                and _pick_tag(t, {self.question_tag}) is not None
                and self.at_end_of_sentence(k + 1))

    def is_connector(self, k: int = 0) -> bool:
        t = self.peek(k)
        if t is None:
            return False
        if t.kind == PUNCT and t.text in CLAUSE_PUNCT:
            return True
        return t.kind == WORD and _pick(t, {"cnj"}) is not None and self.clause_follows(k + 1)

    def clause_follows(self, k: int) -> bool:
        """Is there a verb before the end of the sentence, from position k?"""
        while not self.at_end_of_sentence(k):
            t = self.peek(k)
            if t.kind == WORD and self.can_verb(t):
                return True
            k += 1
        return False

    def possessive(self, t: Token) -> dict | None:
        return self.possessives.get(t.text) if _pick(t, {"poss"}) else None

    def demonstrative(self, t: Token) -> dict | None:
        return self.demonstratives.get(t.text) if _pick(t, {"dem"}) else None

    def numeral(self, t: Token) -> tuple[int, dict] | None:
        if t.text.isdigit():
            return int(t.text), t.value[0]
        entry = _pick(t, {"num"})
        value = self.numerals.get(keyboard(t.text))
        if entry is not None and value is not None:
            return value, entry
        return None

    def adjective_before_noun(self) -> bool:
        """One or more adjectives here, then their noun."""
        k = 0
        while (self.is_word(k) and _pick(self.peek(k), {"adj"})
               and self.marker(k) is None and self.pronoun_info(self.peek(k)) is None):
            k += 1
            t = self.peek(k)
            if (self.is_word(k) and _pick(t, {"n", "np"}) and self.pronoun_info(t) is None
                    and self.possessive(t) is None and self.numeral(t) is None
                    and self.demonstrative(t) is None and not self.is_question_word(k)
                    and not self.is_connector(k)):
                return True
        return False

    # -- grammar rules ------------------------------------------------------
    def sentence(self) -> Sentence:
        """<sentence> ::= <clause> <more-clauses> <question> END"""
        first = self.i
        start = self.peek()
        clauses, connectors = [self.clause()], []
        while self.is_connector():                     # <more-clauses>
            t = self.peek()
            self.i += 1
            connectors.append((t, _pick(t, {"cnj"}) if t.kind == WORD else None))
            clauses.append(self.clause())
        s = Sentence(clauses, connectors, line=start.line if start else 1)
        if self.is_question_word():                    # <question>
            s.question = True
            s.question_token = self.peek()
            self.i += 1
        if not self.at_end_of_sentence():              # END expected
            self.unexpected(self.peek(), clauses[-1])
        t = self.peek()
        if t is not None:                              # . ? !
            s.end = t.text
            s.end_token = t
            s.question = s.question or t.text == "?"
            self.i += 1
        s.tokens = self.toks[first:self.i]
        return s

    def clause(self) -> Clause:
        """<clause> ::= <subject> <predicate> | <predicate>"""
        subject = None
        t = self.peek()
        if (t is not None and t.kind == WORD and self.marker() is None
                and (self.can_noun(t) or self.adjective_before_noun())
                and (self.clause_follows(1) or self.marker(1) is not None)):
            subject = self.noun_phrase()
        markers = []                                   # <markers>
        while (role := self.marker()) is not None:
            markers.append((role, self.peek()))
            self.i += 1
        t = self.peek()
        if t is None or t.kind != WORD or not self.can_verb(t) or self.is_question_word():
            self.missing_verb(subject, markers)
        verb = _pick(t, {"v"})
        self.i += 1
        c = Clause(subject, markers, t, verb)
        while self.is_word() and not self.is_question_word() and not self.is_connector():
            t = self.peek()
            if not c.adverbs and (self.can_noun(t) or self.adjective_before_noun()):     # <objects>
                c.objects.append(self.noun_phrase())
            elif _pick(t, {"adv"}):                    # <adverbs>
                c.adverbs.append((t, _pick(t, {"adv"})))
                self.i += 1
            else:
                break
        return c

    def noun_phrase(self) -> NounPhrase:
        """<np> ::= PRON | <noun> <adjectives> <possessive> <numeral> <demonstrative>"""
        t = self.peek()
        info = self.pronoun_info(t)
        if info is not None:
            self.i += 1
            return NounPhrase(t, _pick(t, {"prn"}) or {"medumba": t.text}, "pronoun", info)
        before = []                                    # <adjectives>, usual place
        while self.adjective_before_noun():
            t = self.peek()
            before.append((t, _pick(t, {"adj"})))
            self.i += 1
        t = self.peek()
        entry = _pick(t, NOUNISH)
        kind = "name" if entry.get("pos") == "np" else "noun"
        np = NounPhrase(t, entry, kind, adjectives=before)
        self.i += 1
        while (self.is_word() and _pick(self.peek(), {"adj"})          # <adjectives>
               and not self.can_verb(self.peek()) and not self.is_question_word()
               and not self.adjective_before_noun()):
            t = self.peek()
            np.adjectives.append((t, _pick(t, {"adj"})))
            self.i += 1
        if self.is_word() and (info := self.possessive(self.peek())):   # <possessive>
            np.possessive = (self.peek(), info)
            self.i += 1
        if self.is_word() and (num := self.numeral(self.peek())):       # <numeral>
            np.numeral = (self.peek(), num[0], num[1])
            self.i += 1
        if self.is_word() and (info := self.demonstrative(self.peek())):  # <demonstrative>
            np.demonstrative = (self.peek(), info)
            self.i += 1
        return np

    # -- errors -------------------------------------------------------------
    def missing_verb(self, subject: NounPhrase | None, markers) -> None:
        t = self.peek()
        if markers:
            role, mt = markers[-1]
            where = t if t is not None and t.kind == WORD else mt
            raise MeduError("E201", f"expected a verb after '{mt.text}' ({role}), "
                            f"found {_describe(t)}",
                            where.line, where.col if where is t else mt.col + _visible(mt.text),
                            hint="put a verb after it, e.g. jʉ (eat), zi (sleep)")
        where = t if t is not None else (subject.token if subject else None)
        line, col = (where.line, where.col) if where else (1, 1)
        expected = "a verb" if subject else "a verb or a subject (mə, a, bo, a noun)"
        raise MeduError("E202", f"the sentence needs a verb: expected {expected}, "
                        f"found {_describe(t)}", line, col,
                        hint="a sentence needs an action word, e.g. mə zi (I slept)")

    def unexpected(self, t: Token, clause: Clause) -> None:
        expected = AFTER_VERB[1:] if clause.adverbs else AFTER_VERB
        what = "word"
        if t.kind == PUNCT:
            what = "sign"
        elif self.can_verb(t):
            what = "verb"
            expected = (["a joining word (and) before the second verb"]
                        + [e for e in expected if "noun" not in e and "joining" not in e])
        raise MeduError("E203", f"unexpected {what} '{t.text}': expected "
                        + ", ".join(expected[:-1]) + " or " + expected[-1],
                        t.line, t.col,
                        hint="check the word order: who + [kə̀ / fə̀ / àʼ / nɛ̌n] + verb "
                             "+ [thing] + [ki]")


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def split_sentences(tokens: list[Token]) -> list[list[Token]]:
    """Cut the token stream after every END (. ? !) and at the end of a line
    (a sentence never continues on the next line). These are also the
    synchronising tokens of panic-mode recovery."""
    out, current = [], []
    for t in tokens:
        if t.kind == EOF:
            break
        if current and t.line != current[-1].line:     # new line = new sentence
            out.append(current)
            current = []
        if t.kind == PUNCT and not current:
            continue                                   # stray sign between sentences
        current.append(t)
        if t.kind == PUNCT and t.text in END_PUNCT:
            out.append(current)
            current = []
    if current:
        out.append(current)
    return out


def parse_all(tokens: list[Token], lang: Language) -> list[Parsed]:
    """Parse every sentence, even after an error (panic-mode recovery):
    a sentence with an error is reported, then parsing restarts after its
    END token. Lexer errors (ERROR tokens) reject their sentence too."""
    results = []
    for chunk in split_sentences(tokens):
        bad = next((t for t in chunk if t.kind == ERROR), None)
        if bad is not None:
            results.append(Parsed(chunk, error=bad.value))
            continue
        try:
            results.append(Parsed(chunk, sentence=_Parser(chunk, lang).sentence()))
        except MeduError as err:
            results.append(Parsed(chunk, error=err))
    return results


def parse(tokens: list[Token], lang: Language) -> list[Sentence]:
    """Turn the word cutter's tokens into sentence trees; stop at the first error."""
    sentences = []
    for result in parse_all(tokens, lang):
        if result.error is not None:
            raise result.error
        sentences.append(result.sentence)
    return sentences
