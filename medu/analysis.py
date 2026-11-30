"""
Whole-text analysis: every sentence through every station, with recovery.

Owner: Charllson
Used by: cli.py (medu check / tokens / tree / stats / corpus), tests.

    reports = analyse(text, lang)
    for r in reports:
        r.accepted      True / False
        r.stage         where it was rejected: "lexical", "syntax", "semantic"
        r.errors        the MeduErrors of that sentence
        r.tree          annotated parse tree (tree.Node) when it parsed
        r.gloss         "mə=I · zi=sleep"
        r.english       "I slept."

Unlike mode2.translate (which stops at the first error), this keeps going:
one wrong sentence never hides the others (panic-mode recovery).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from medu import checker_text, english, lexspec, meaning, parser_text, tree
from medu.errors import MeduError
from medu.languages import Language
from medu.lexer import tokenize_text
from medu.tokens import ERROR, PUNCT, WORD, Token

CATEGORY_NAMES = {
    "n": "noun", "np": "name", "v": "verb", "prn": "pronoun", "adj": "adjective",
    "adv": "adverb", "num": "numeral", "part": "particle", "cnj": "conjunction",
    "pr": "preposition", "ij": "interjection", "det": "determiner",
    "poss": "possessive", "dem": "demonstrative", "misc": "other",
}


@dataclass
class SentenceReport:
    number: int
    tokens: list[Token]
    errors: list[MeduError] = field(default_factory=list)
    stage: str | None = None              # lexical | syntax | semantic
    sentence: parser_text.Sentence | None = None
    tree: tree.Node | None = None
    english: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def accepted(self) -> bool:
        return not self.errors

    @property
    def text(self) -> str:
        words = []
        for t in self.tokens:
            if t.kind == PUNCT and words:
                words[-1] += t.text
            else:
                words.append(t.text)
        return " ".join(words)

    @property
    def line(self) -> int:
        return self.tokens[0].line if self.tokens else 0

    @property
    def gloss(self) -> str:
        return tree.gloss_line(self.tree) if self.tree else ""


def analyse(text: str, lang: Language) -> list[SentenceReport]:
    default = lang.grammar.get("default_tense", "past")
    tokens = tokenize_text(text, lang, errors=[])          # lexer, recovery mode
    reports = []
    for n, parsed in enumerate(parser_text.parse_all(tokens, lang), start=1):
        r = SentenceReport(n, parsed.tokens)
        if parsed.error is not None:
            r.errors = [parsed.error] + [t.value for t in parsed.tokens
                                         if t.kind == ERROR and t.value is not parsed.error]
            r.stage = "lexical" if any(t.kind == ERROR for t in parsed.tokens) else "syntax"
            reports.append(r)
            continue
        r.sentence = parsed.sentence
        semantic = checker_text.errors_in(parsed.sentence, lang)
        r.tree = tree.build(parsed.sentence, default, semantic)
        if semantic:
            r.errors, r.stage = semantic, "semantic"
        else:
            result = english.write(meaning.build([parsed.sentence], lang))
            r.english = result.lines[0]
            r.notes = result.notes
        reports.append(r)
    return reports


# ---------------------------------------------------------------------------
# Token table (lexer output)
# ---------------------------------------------------------------------------

def token_class(t: Token, lang: Language) -> str:
    if t.kind == ERROR:
        return f"ERROR {t.value.code}"
    if t.kind == PUNCT:
        return "PUNCT"
    if t.text.isdigit():
        return "NUMBER"
    special = lexspec.particle_class(t.text)
    if special:
        return special
    marker_tags = set(lang.grammar.get("marker_tags", {}))
    if any(set(e.get("tags", [])) & marker_tags for e in t.value or []):
        return "MARKER"
    if t.value and all(e.get("pos") == "np" for e in t.value) and "sources" not in t.value[0]:
        return "NAME"
    return "WORD"


def categories(t: Token) -> list[str]:
    seen: list[str] = []
    for e in (t.value or []) if t.kind == WORD else []:
        name = CATEGORY_NAMES.get(e.get("pos"), e.get("pos") or "?")
        if name not in seen:
            seen.append(name)
    return seen


def attributes(t: Token, lang: Language) -> str:
    """class, number, person, tense of a word, from the lexicon and grammar.json."""
    if t.kind != WORD:
        return ""
    g = lang.grammar
    out: list[str] = []
    pron = g.get("pronouns", {}).get(t.text)
    if pron:
        out += [f"person={pron['person']}", f"number={pron['number']}"]
    classes = sorted({str(e["noun_class"]) for e in t.value or []
                      if e.get("noun_class") and str(e["noun_class"]) != "X"})
    if classes:
        nums = g.get("noun_classes", {})
        out.append("class=" + ",".join(classes))
        number = sorted({nums.get(c, "?") for cl in classes for c in cl.split("/")})
        if not pron and number and number != ["?"]:
            out.append("number=" + "/".join(number))
    tags = g.get("marker_tags", {})
    roles = sorted({tags[tag] for e in t.value or [] for tag in e.get("tags", []) if tag in tags})
    aux = g.get("aux_verbs", {}).get(t.text)
    if aux:
        roles.append(tags.get(aux, aux) + " (before a verb)")
    if roles:
        out.append("tense/aspect=" + "/".join(roles))
    if any(g.get("question_tag", "qst") in e.get("tags", []) for e in t.value or []):
        out.append("question")
    value = g.get("numerals", {}).get(t.text)
    if value is not None or t.text.isdigit():
        out.append(f"value={value if value is not None else t.text}")
    return " ".join(out)


def token_rows(tokens: list[Token], lang: Language) -> list[list[str]]:
    rows = []
    for t in tokens:
        if t.kind == "EOF":
            continue
        rows.append([t.text, token_class(t, lang), "/".join(categories(t)) or "-",
                     attributes(t, lang) or "-", str(t.line), str(t.col)])
    return rows


TOKEN_HEAD = ["lexeme", "token class", "category", "attributes", "line", "col"]


# ---------------------------------------------------------------------------
# Statistics (Part 3 iii)
# ---------------------------------------------------------------------------

@dataclass
class Stats:
    tokens: int
    words: int
    by_class: Counter
    by_category: Counter
    top_words: list[tuple[str, int]]
    with_tone: int

    @property
    def tone_share(self) -> float:
        return self.with_tone / self.words if self.words else 0.0


def stats(text: str, lang: Language) -> Stats:
    tokens = [t for t in tokenize_text(text, lang, errors=[]) if t.kind != "EOF"]
    words = [t for t in tokens if t.kind in (WORD, ERROR)]
    by_category: Counter = Counter()
    for t in words:
        cats = categories(t)
        by_category[cats[0] if len(cats) == 1 else ("ambiguous" if cats else "unknown")] += 1
    return Stats(
        tokens=len(tokens), words=len(words),
        by_class=Counter(token_class(t, lang).split()[0] for t in tokens),
        by_category=by_category,
        top_words=Counter(t.text.lower() for t in words).most_common(10),
        with_tone=sum(1 for t in words if lexspec.has_tone(t.text)))
