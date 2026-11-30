"""
Parse trees: the annotated tree of a sentence, as text.

Owner: Charllson
Takes: a Sentence from parser_text (+ semantic errors from checker_text)
Gives: a Node tree that follows the final grammar of the report (G2 in
       medu/grammars.py), with the attributes of the attribute grammar:

    <sentence>  [type=statement]
    ├── <clause>
    │   ├── <subject>  [person=1 · number=sg]
    │   │   └── PRON  mə  "I"
    │   └── <predicate>  [tense=past · negative]
    │       ├── <markers>
    │       │   └── MARKER  kə̀  "not"
    │       └── VERB  jʉ  "eat"
    └── END  .

Empty rules (ε) are left out, so the tree stays readable. The attributes of a
noun phrase (class, number, person) are shown on its <noun> or PRON, and on
<subject> when it is the subject.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

from medu import grammars, ui
from medu.checker_text import np_number, tense
from medu.errors import MeduError
from medu.meaning import word_of
from medu.parser_text import Clause, NounPhrase, Sentence
from medu.tokens import Token


@dataclass
class Node:
    label: str                         # "<np>" (a rule) or "NOUN" (a category)
    token: Token | None = None         # leaves only
    gloss: str = ""                    # English meaning of a leaf
    attrs: dict = field(default_factory=dict)
    children: list["Node"] = field(default_factory=list)
    error: MeduError | None = None     # semantic error found at this node

    def leaves(self) -> list["Node"]:
        if self.token is not None:
            return [self]
        return [leaf for child in self.children for leaf in child.leaves()]


def _leaf(category: str, token: Token, entry: dict | None, **attrs) -> Node:
    gloss = word_of(entry, token.text).en if entry else ""
    return Node(category, token, gloss, {k: v for k, v in attrs.items() if v})


def _np(np: NounPhrase) -> Node:
    if np.kind == "pronoun":
        p = np.pronoun or {}
        attrs = {"person": p.get("person"), "number": p.get("number")}
        leaf = Node("PRON", np.token, p.get("en", ""), {})
        return Node("<np>", attrs=attrs, children=[leaf])
    classes = "/".join(sorted(np.classes()))
    head = _leaf("NAME" if np.kind == "name" else "NOUN", np.token, np.entry,
                 **{"class": classes})
    node = Node("<np>", children=[Node("<noun>", children=[head])])
    node.attrs = {"class": classes, "number": np_number(np)}
    for first in (True, False):              # before the noun, then after it
        adjs = [(tok, e) for tok, e in np.adjectives
                if ((tok.line, tok.col) < (np.token.line, np.token.col)) == first]
        if adjs:
            part = Node("<adjectives>", children=[_leaf("ADJ", tok, e) for tok, e in adjs])
            node.children.insert(0 if first else len(node.children), part)
    if np.possessive:
        tok, info = np.possessive
        node.children.append(Node("<possessive>", children=[
            Node("POSS", tok, info["en"], {"class": info.get("class")})]))
    if np.numeral:
        tok, value, entry = np.numeral
        node.children.append(Node("<numeral>", children=[
            _leaf("NUM", tok, entry, value=value)]))
    if np.demonstrative:
        tok, info = np.demonstrative
        node.children.append(Node("<demonstrative>", children=[
            Node("DEM", tok, info["en"], {"class": info.get("class")})]))
    node.attrs = {k: v for k, v in node.attrs.items() if v}
    return node


def _clause(c: Clause, default_tense: str) -> Node:
    node = Node("<clause>")
    if c.subject:
        node.children.append(Node("<subject>", children=[_np(c.subject)]))
    roles = [role for role, _ in c.markers]
    pred = Node("<predicate>", attrs={"tense": tense(c, default_tense)})
    for role in ("negative", "progressive", "habitual"):
        if role in roles:
            pred.attrs[role] = True
    if c.markers:
        pred.children.append(Node("<markers>", children=[
            Node("MARKER", tok, {"negative": "not", "past": "(past)", "future": "will",
                                 "progressive": "(-ing)", "habitual": "(always)"}.get(role, role),
                 {"role": role}) for role, tok in c.markers]))
    pred.children.append(_leaf("VERB", c.verb_token, c.verb))
    if c.objects:
        pred.children.append(Node("<objects>", children=[_np(o) for o in c.objects]))
    if c.adverbs:
        pred.children.append(Node("<adverbs>", children=[
            _leaf("ADV", tok, e) for tok, e in c.adverbs]))
    node.children.append(pred)
    return node


def _phrases(s: Sentence, default_tense: str = "past",
          errors: list[MeduError] | None = None) -> Node:
    """The sentence grouped in phrases, with attributes. errors (semantic) are
    pinned on the leaf they point at."""
    root = Node("<sentence>", attrs={"type": "question" if s.question else "statement"})
    root.children.append(_clause(s.clauses[0], default_tense))
    if len(s.clauses) > 1:
        more = Node("<more-clauses>")
        for (tok, entry), c in zip(s.connectors, s.clauses[1:]):
            more.children.append(_leaf("CONJ", tok, entry) if entry
                                 else Node("CONJ", tok, ""))
            more.children.append(_clause(c, default_tense))
        root.children.append(more)
    if s.question_token is not None:
        root.children.append(Node("<question>", children=[
            Node("QST", s.question_token, "(question)")]))
    if s.end_token is not None:
        root.children.append(Node("END", s.end_token, ""))
    for err in errors or []:
        for leaf in root.leaves():
            if leaf.token.line == err.line and leaf.token.col == err.col:
                leaf.error = err
                break
    return root


@lru_cache(maxsize=None)
def _table() -> dict:
    return grammars.ll1_table(grammars.G2)[0]


def build(s: Sentence, default_tense: str = "past",
          errors: list[MeduError] | None = None) -> Node:
    """Sentence -> parse tree of the final grammar, through its LL(1) table."""
    phrases = _phrases(s, default_tense, errors)
    leaves = phrases.leaves()
    if not grammars.ll1_parse(grammars.G2, [x.label for x in leaves]
                              + ([] if s.end_token is not None else ["END"]))[0]:
        return phrases                           # never hide a sentence the parser accepted

    heads: dict[int, dict] = {}                  # head leaf -> attributes of its noun phrase
    predicates: list[dict] = []

    def collect(n: Node) -> None:
        if n.label == "<np>":
            head = next(x for x in n.leaves() if x.label in ("PRON", "NOUN", "NAME"))
            heads[id(head)] = n.attrs
        if n.label == "<predicate>":
            predicates.append(n.attrs)
        for c in n.children:
            collect(c)
    collect(phrases)

    i = 0

    def grow(symbol: str) -> Node | None:
        nonlocal i
        if symbol not in grammars.G2:
            if i >= len(leaves):                 # END left out by the writer
                return None
            leaf = leaves[i]
            i += 1
            if leaf.label == "PRON":
                leaf.attrs = {**leaf.attrs, **heads.get(id(leaf), {})}
            return leaf
        look = leaves[i].label if i < len(leaves) else "END"
        node = Node(f"<{symbol}>")
        if symbol == "predicate":
            node.attrs = predicates.pop(0)
        for part in _table()[symbol, look][0]:
            child = grow(part)
            if child is not None and (child.token is not None or child.children):
                node.children.append(child)
        head = next((x for x in node.children if id(x) in heads), None)
        if symbol == "noun" and head is not None:
            node.attrs = heads[id(head)]
        if symbol == "subject":
            node.attrs = next((heads[id(x)] for x in node.leaves() if id(x) in heads), {})
        return node

    root = grow(grammars.start(grammars.G2))
    root.attrs = phrases.attrs
    return root


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

def _attrs(attrs: dict) -> str:
    parts = [k if v is True else f"{k}={v}" for k, v in attrs.items() if v]
    return f"  [{' · '.join(parts)}]" if parts else ""


def _line(node: Node) -> str:
    if node.token is None:
        text = ui.paint(node.label, ui.INDIGO, ui.BOLD) + ui.paint(_attrs(node.attrs), ui.DIM)
    else:
        text = (ui.paint(node.label, ui.OCHRE, ui.BOLD) + "  " + node.token.text
                + (ui.paint(f'  "{node.gloss}"', ui.GREEN) if node.gloss else "")
                + ui.paint(_attrs(node.attrs), ui.DIM))
    if node.error is not None:
        text += ui.paint(f"   × {node.error.code}", ui.RED, ui.BOLD)
    return text


def render(node: Node) -> str:
    lines = [_line(node)]

    def walk(n: Node, prefix: str) -> None:
        for i, child in enumerate(n.children):
            last = i == len(n.children) - 1
            lines.append(ui.paint(prefix + ("└── " if last else "├── "), ui.DIM) + _line(child))
            walk(child, prefix + ("    " if last else "│   "))

    walk(node, "")
    return "\n".join(lines)


def gloss_line(node: Node) -> str:
    """mə=I · kə̀=not · jʉ=eat"""
    return " · ".join(f"{leaf.token.text}={leaf.gloss}" for leaf in node.leaves()
                      if leaf.label != "END" and leaf.gloss)
