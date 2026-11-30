"""
④ Sense check (Mode 2): semantic analysis with an attribute grammar

Owner: Charllson
Takes: Sentence trees from parser_text.parse + the Language (grammar.json)
Gives: Nothing (check) or a list of errors (errors_in). A sentence can be
       well formed (the parser accepts it) and still make no sense.

Syntax-directed definition (the attribute grammar). ↑ = synthesized
(computed from the children), ↓ = inherited (given by the parent).

    <np> ::= <adjectives> <noun> <adjectives> <possessive> <numeral> <demonstrative>
        <noun>.classes↑         = noun classes of the noun in the lexicon ('1/6' -> {1, 6})
        <possessive>.class↑     = class of the possessive (yɑm -> 1)
        <demonstrative>.class↑  = class of the demonstrative (cə̂n -> 6)
        <possessive>.classes↓   = <demonstrative>.classes↓ = <noun>.classes↑
        RULE E321: <possessive>.class ∈ <possessive>.classes↓  (same for <demonstrative>)
        <numeral>.value↑        = the number (bɑhɑ -> 2)
        <np>.number↑            = pl if a modifier is in a plural class (4, 6) or the
                                  number is 2 or more; sg if a modifier is in class
                                  1 or 3 or the number is 1
        RULE E322: all the modifiers of one <np> agree in number

    <np> ::= PRON
        <np>.person↑ = PRON.person,  <np>.number↑ = PRON.number   (grammar.json)

    <predicate> ::= <markers> VERB <objects> <adverbs>
        <markers>.roles↑     = the marker roles (negative, past, future, ...)
        <predicate>.tense↑   = future | past | present, from <markers>.roles
        <adverbs>.tense↓     = <predicate>.tense↑
        RULE E311: no role twice in <markers>.roles
        RULE E312: not both past and future in <markers>.roles
        RULE E313: a time adverb (nkòg yesterday) agrees with <adverbs>.tense↓

Medumba verbs do not change with the person of the subject (mə jʉ, a jʉ,
bo jʉ), so there is no subject-verb person rule; the person and number of
the subject are still computed (they choose am / is / are in the English).
"""

from __future__ import annotations

from medu.errors import MeduError
from medu.languages import Language
from medu.parser_text import Clause, NounPhrase, Sentence

PLURAL_CLASSES = {"4", "6"}
SINGULAR_CLASSES = {"1", "3"}


def _label(tok, info: dict) -> str:
    """'cə̂n' (these)"""
    en = info.get("en")
    if not en and info.get("medumba"):
        from medu.meaning import word_of
        en = word_of(info).en
    return f"'{tok.text}' ({en})" if en else f"'{tok.text}'"


# ---------------------------------------------------------------------------
# Noun phrase attributes
# ---------------------------------------------------------------------------

def number_votes(np: NounPhrase) -> list[tuple[str, object, str]]:
    """(sg|pl, token, reason) for each modifier that marks number."""
    votes = []
    for part in (np.possessive, np.demonstrative):
        if part:
            tok, info = part
            c = info.get("class")
            if c in PLURAL_CLASSES:
                votes.append(("pl", tok, f"{_label(tok, info)} is plural (class {c})"))
            elif c in SINGULAR_CLASSES:
                votes.append(("sg", tok, f"{_label(tok, info)} is singular (class {c})"))
    if np.numeral:
        tok, value, entry = np.numeral
        n = "pl" if value >= 2 else "sg"
        votes.append((n, tok, f"{_label(tok, entry)} needs a "
                              + ("plural" if n == "pl" else "singular") + " noun"))
    return votes


def np_number(np: NounPhrase) -> str | None:
    """<np>.number↑ : 'sg', 'pl' or None (not marked)."""
    if np.kind == "pronoun":
        return (np.pronoun or {}).get("number")
    votes = number_votes(np)
    return votes[0][0] if votes else None


def _same_meaning(grammar: dict, info: dict, classes: set[str]) -> tuple[str, str] | None:
    """The right word for a wrong class: 'sə̂n' (this, cl 5) + noun in class 1 -> 'yə̂n'."""
    for table in (grammar.get("possessives", {}), grammar.get("demonstratives", {})):
        if info not in table.values():
            continue
        for word, other in table.items():
            if (other.get("en") == info.get("en") and other.get("class") in classes
                    and other.get("person") == info.get("person")):
                return word, other["class"]
    return None


def _class_agreement(np: NounPhrase, grammar: dict) -> list[MeduError]:
    """RULE E321"""
    classes = np.classes()
    if np.kind != "noun" or not classes:
        return []                       # class of the noun unknown: nothing to check
    errors = []
    noun_cls = "/".join(sorted(classes))
    from medu.meaning import word_of
    noun = f"'{np.token.text}' ({word_of(np.entry).en})"
    for part, what in ((np.possessive, "possessive"), (np.demonstrative, "demonstrative")):
        if not part:
            continue
        tok, info = part
        c = info.get("class")
        if c and c not in classes:
            right = _same_meaning(grammar, info, classes)
            errors.append(MeduError(
                "E321", f"agreement: the {what} {_label(tok, info)} is in class {c}, "
                        f"but the noun {noun} is in class {noun_cls}",
                tok.line, tok.col,
                hint=(f"use the class {right[1]} form '{right[0]}'" if right
                      else f"use a {what} of class {noun_cls}")))
    return errors


def _number_agreement(np: NounPhrase) -> list[MeduError]:
    """RULE E322"""
    votes = number_votes(np)
    if len({n for n, _, _ in votes}) < 2:
        return []
    first = votes[0]
    clash = next(v for v in votes if v[0] != first[0])
    return [MeduError("E322", f"agreement: {first[2]}, but {clash[2]}",
                      clash[1].line, clash[1].col,
                      hint="make the words of this noun phrase all singular or all plural")]


# ---------------------------------------------------------------------------
# Predicate attributes
# ---------------------------------------------------------------------------

def tense(clause: Clause, default: str = "past") -> str:
    """<predicate>.tense↑"""
    roles = {role for role, _ in clause.markers}
    if "future" in roles:
        return "future"
    if "past" in roles:
        return "past"
    if roles & {"progressive", "habitual"} or clause.subject is None:
        return "present"
    return default


def _no_repeated_marker(clause: Clause) -> list[MeduError]:
    """RULE E311"""
    seen: set[str] = set()
    for role, tok in clause.markers:
        if role in seen:
            return [MeduError("E311", f"'{tok.text}' ({role}) appears twice in one sentence",
                              tok.line, tok.col, hint=f"remove one '{tok.text}'")]
        seen.add(role)
    return []


def _one_time(clause: Clause) -> list[MeduError]:
    """RULE E312"""
    roles = {role: tok for role, tok in clause.markers}
    if "past" in roles and "future" in roles:
        tok = roles["future"]
        return [MeduError("E312", "a sentence cannot be in the past and the future at once",
                          tok.line, tok.col,
                          hint=f"keep either '{roles['past'].text}' (past) or "
                               f"'{tok.text}' (future)")]
    return []


def _time_adverb(clause: Clause, grammar: dict) -> list[MeduError]:
    """RULE E313"""
    times = grammar.get("time_adverbs", {})
    marker = next((tok for role, tok in clause.markers if role in ("future", "past")), None)
    if marker is None:
        return []
    t = tense(clause)
    for tok, entry in clause.adverbs:
        when = times.get(tok.text) or times.get(entry.get("medumba", ""))
        if when and when != t:
            return [MeduError("E313", f"tense: '{tok.text}' is about the {when}, but "
                                      f"'{marker.text}' puts the sentence in the {t}",
                              tok.line, tok.col,
                              hint=f"remove '{marker.text}' or '{tok.text}'")]
    return []


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def errors_in(sentence: Sentence, lang: Language | None = None) -> list[MeduError]:
    """Every semantic error of one sentence (empty list = it makes sense)."""
    grammar = lang.grammar if lang is not None else {}
    errors: list[MeduError] = []
    for clause in sentence.clauses:
        errors += _no_repeated_marker(clause)
        errors += _one_time(clause)
        errors += _time_adverb(clause, grammar)
        for np in ([clause.subject] if clause.subject else []) + clause.objects:
            errors += _class_agreement(np, grammar)
            errors += _number_agreement(np)
    return errors


def check(sentences: list[Sentence], lang: Language | None = None) -> None:
    """Raise the first semantic error, if any."""
    for sentence in sentences:
        errors = errors_in(sentence, lang)
        if errors:
            raise errors[0]
