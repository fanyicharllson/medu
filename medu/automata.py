"""
Automata: regular expression -> NFA -> DFA -> minimal DFA.

Owner: Charllson
Used by: lexspec.py (the token classes of Medumba), lexer.py (scanning),
         tools/automata_report.py (diagrams and tables for the report).

The three classic steps of a lexer generator, written by hand:

    1. parse_regex("N? C V")      the regular expression as a tree
    2. thompson(tree)             NFA by Thompson's construction (ε-moves)
    3. subset_construction(nfa)   DFA: each DFA state = a set of NFA states
    4. minimise(dfa)              smallest DFA (partition refinement, Moore)

Regular expression syntax (over symbols, not only characters):
    a            one symbol (a character)
    {Name}       a named symbol, e.g. {V} = "any vowel" (a character class)
    AB           concatenation
    A|B          choice
    A*  A+  A?   zero or more, one or more, zero or one
    ( )          grouping
    ε            the empty word
Spaces are ignored. Write \\x for a literal x (\\| \\* \\( ...).
"""

from __future__ import annotations

from dataclasses import dataclass, field

EPS = "ε"


# ---------------------------------------------------------------------------
# 1. Regular expression -> syntax tree
# ---------------------------------------------------------------------------

class RegexError(ValueError):
    pass


# Tree nodes: ("sym", s) ("eps",) ("cat", a, b) ("alt", a, b) ("star", a) ("plus", a) ("opt", a)

def _tokens(text: str) -> list[tuple[str, str]]:
    out, i = [], 0
    while i < len(text):
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch == "\\" and i + 1 < len(text):
            out.append(("sym", text[i + 1]))
            i += 2
        elif ch == "{":
            end = text.find("}", i)
            if end < 0:
                raise RegexError(f"missing '}}' in {text!r}")
            out.append(("sym", text[i + 1:end]))
            i = end + 1
        elif ch in "|*+?()":
            out.append(("op", ch))
            i += 1
        elif ch == EPS:
            out.append(("eps", ch))
            i += 1
        else:
            out.append(("sym", ch))
            i += 1
    return out


def parse_regex(text: str):
    """Recursive descent:  alt := cat ('|' cat)* ;  cat := rep+ ;
    rep := atom ('*' | '+' | '?')* ;  atom := symbol | ε | '(' alt ')'."""
    toks = _tokens(text)
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else ("end", "")

    def alt():
        nonlocal pos
        node = cat()
        while peek() == ("op", "|"):
            pos += 1
            node = ("alt", node, cat())
        return node

    def cat():
        node = None
        while peek()[0] in ("sym", "eps") or peek() == ("op", "("):
            part = rep()
            node = part if node is None else ("cat", node, part)
        if node is None:
            raise RegexError(f"expected a symbol in {text!r}")
        return node

    def rep():
        nonlocal pos
        node = atom()
        while peek()[0] == "op" and peek()[1] in "*+?":
            node = ({"*": "star", "+": "plus", "?": "opt"}[peek()[1]], node)
            pos += 1
        return node

    def atom():
        nonlocal pos
        kind, value = peek()
        pos += 1
        if kind == "sym":
            return ("sym", value)
        if kind == "eps":
            return ("eps",)
        if (kind, value) == ("op", "("):
            node = alt()
            if peek() != ("op", ")"):
                raise RegexError(f"missing ')' in {text!r}")
            pos += 1
            return node
        raise RegexError(f"unexpected '{value}' in {text!r}")

    tree = alt()
    if pos != len(toks):
        raise RegexError(f"unexpected '{toks[pos][1]}' in {text!r}")
    return tree


def symbols_of(tree) -> list[str]:
    """Every symbol used in the expression, in order of first use."""
    out: list[str] = []

    def walk(n):
        if n[0] == "sym":
            if n[1] not in out:
                out.append(n[1])
        else:
            for child in n[1:]:
                walk(child)
    walk(tree)
    return out


# ---------------------------------------------------------------------------
# 2. Thompson's construction: tree -> NFA
# ---------------------------------------------------------------------------

@dataclass
class NFA:
    start: int
    accept: int
    moves: dict[int, list[tuple[str, int]]] = field(default_factory=dict)   # EPS = ε-move
    count: int = 0

    def add(self, a: int, symbol: str, b: int) -> None:
        self.moves.setdefault(a, []).append((symbol, b))

    @property
    def states(self) -> list[int]:
        return list(range(self.count))

    @property
    def alphabet(self) -> list[str]:
        seen: list[str] = []
        for a in sorted(self.moves):
            for s, _ in self.moves[a]:
                if s != EPS and s not in seen:
                    seen.append(s)
        return seen


def thompson(tree) -> NFA:
    """One small NFA per tree node, glued with ε-moves (the textbook rules):

        symbol a :  i --a--> f
        A B      :  A's accept --ε--> B's start
        A | B    :  i --ε--> A, B ;  A, B --ε--> f
        A*       :  i --ε--> A, f ;  A --ε--> A's start, f
        A+       :  i --ε--> A ;     A --ε--> A's start, f
        A?       :  i --ε--> A, f ;  A --ε--> f
    """
    nfa = NFA(0, 0)

    def new() -> int:
        nfa.count += 1
        return nfa.count - 1

    def build(n) -> tuple[int, int]:
        kind = n[0]
        if kind in ("sym", "eps"):
            i, f = new(), new()
            nfa.add(i, n[1] if kind == "sym" else EPS, f)
            return i, f
        if kind == "cat":
            a_start, a_end = build(n[1])
            b_start, b_end = build(n[2])
            nfa.add(a_end, EPS, b_start)
            return a_start, b_end
        if kind == "alt":
            i = new()
            a_start, a_end = build(n[1])
            b_start, b_end = build(n[2])
            f = new()
            nfa.add(i, EPS, a_start)
            nfa.add(i, EPS, b_start)
            nfa.add(a_end, EPS, f)
            nfa.add(b_end, EPS, f)
            return i, f
        i = new()
        a_start, a_end = build(n[1])
        f = new()
        nfa.add(i, EPS, a_start)
        if kind in ("star", "opt"):
            nfa.add(i, EPS, f)
        if kind in ("star", "plus"):
            nfa.add(a_end, EPS, a_start)
        nfa.add(a_end, EPS, f)
        return i, f

    nfa.start, nfa.accept = build(tree)
    return nfa


def regex_to_nfa(text: str) -> NFA:
    return thompson(parse_regex(text))


# ---------------------------------------------------------------------------
# 3. Subset construction: NFA -> DFA
# ---------------------------------------------------------------------------

@dataclass
class DFA:
    start: int
    moves: dict[int, dict[str, int]]          # state -> symbol -> state
    accept: dict[int, str]                    # accepting state -> token class
    alphabet: list[str]
    subsets: list[frozenset] = field(default_factory=list)   # NFA states behind each state

    @property
    def states(self) -> list[int]:
        return sorted(set(self.moves) | set(self.accept) | {self.start})

    def run(self, symbols) -> tuple[str | None, list[tuple[int, str, int | None]]]:
        """Feed the symbols one by one. Returns (token class or None, trace).
        The trace lists every step: (state, symbol, next state or None = stuck)."""
        state, trace = self.start, []
        for s in symbols:
            nxt = self.moves.get(state, {}).get(s)
            trace.append((state, s, nxt))
            if nxt is None:
                return None, trace
            state = nxt
        return self.accept.get(state), trace

    def accepts(self, symbols) -> bool:
        return self.run(symbols)[0] is not None

    def longest_match(self, symbols, start: int = 0) -> tuple[int, str | None]:
        """Maximal munch from symbols[start]: (length, token class) of the
        longest accepted prefix, or (0, None)."""
        state, best = self.start, (0, None)
        for i in range(start, len(symbols)):
            state = self.moves.get(state, {}).get(symbols[i])
            if state is None:
                break
            if state in self.accept:
                best = (i - start + 1, self.accept[state])
        return best


def epsilon_closure(nfa: NFA, states) -> frozenset:
    stack, seen = list(states), set(states)
    while stack:
        s = stack.pop()
        for symbol, t in nfa.moves.get(s, []):
            if symbol == EPS and t not in seen:
                seen.add(t)
                stack.append(t)
    return frozenset(seen)


def move(nfa: NFA, states, symbol: str) -> set[int]:
    return {t for s in states for sym, t in nfa.moves.get(s, []) if sym == symbol}


def subset_construction(nfa: NFA, tags: dict[int, str] | None = None,
                        alphabet: list[str] | None = None) -> DFA:
    """tags: NFA accept state -> token class. When one DFA state contains the
    accept states of several classes, the class listed first in tags wins
    (e.g. a negation particle before an ordinary word)."""
    tags = tags or {nfa.accept: "accept"}
    priority = list(tags)
    alphabet = alphabet or nfa.alphabet
    start = epsilon_closure(nfa, {nfa.start})
    subsets, moves, accept = [start], {}, {}
    todo = [start]
    while todo:
        current = todo.pop(0)
        i = subsets.index(current)
        hits = [s for s in priority if s in current]
        if hits:
            accept[i] = tags[hits[0]]
        moves[i] = {}
        for symbol in alphabet:
            target = epsilon_closure(nfa, move(nfa, current, symbol))
            if not target:
                continue
            if target not in subsets:
                subsets.append(target)
                todo.append(target)
            moves[i][symbol] = subsets.index(target)
    return DFA(0, moves, accept, list(alphabet), subsets)


def union(nfas: dict[str, NFA]) -> tuple[NFA, dict[int, str]]:
    """One NFA for several token classes: a new start with ε to each.
    Returns the NFA and its tags (accept state -> class), in the given order."""
    big = NFA(0, 0)
    big.count = 1
    tags: dict[int, str] = {}
    for name, nfa in nfas.items():
        shift = big.count
        for a, outs in nfa.moves.items():
            for symbol, b in outs:
                big.add(a + shift, symbol, b + shift)
        big.add(0, EPS, nfa.start + shift)
        tags[nfa.accept + shift] = name
        big.count += nfa.count
    big.accept = -1
    return big, tags


# ---------------------------------------------------------------------------
# 4. Minimisation (partition refinement)
# ---------------------------------------------------------------------------

DEAD = "∅"


def minimise(dfa: DFA, steps: list | None = None) -> DFA:
    """Start with groups {non-accepting} and {accepting, one group per class};
    split a group while two of its states go to different groups on some
    symbol. Missing moves go to a dead state ∅. steps (optional list) receives
    the partition after every round, for the report."""
    states = dfa.states
    alphabet = dfa.alphabet

    def target(s, a):
        return dfa.moves.get(s, {}).get(a, DEAD)

    group = {s: dfa.accept.get(s, "") for s in states}
    group[DEAD] = ""
    while True:
        if steps is not None:
            steps.append(_blocks(group, states))
        signature = {s: (group[s],) + tuple(group[target(s, a)] for a in alphabet)
                     for s in states}
        signature[DEAD] = (group[DEAD],) + tuple(group[DEAD] for _ in alphabet)
        ids: dict[tuple, int] = {}
        new_group = {s: ids.setdefault(signature[s], len(ids)) for s in [DEAD] + states}
        if len(set(new_group.values())) == len(set(group.values())):
            break
        group = new_group
    # Number the new states: the start first, the dead group dropped
    dead = group[DEAD]
    order: list = []
    for s in [dfa.start] + states:
        if group[s] != dead and group[s] not in order:
            order.append(group[s])
    number = {g: i for i, g in enumerate(order)}
    moves: dict[int, dict[str, int]] = {i: {} for i in range(len(order))}
    accept: dict[int, str] = {}
    subsets: list[frozenset] = [frozenset() for _ in order]
    for s in states:
        if group[s] == dead:
            continue
        i = number[group[s]]
        subsets[i] = subsets[i] | {s}
        if s in dfa.accept:
            accept[i] = dfa.accept[s]
        for a in alphabet:
            t = target(s, a)
            if t != DEAD and group[t] != dead:
                moves[i][a] = number[group[t]]
    return DFA(0, moves, accept, list(alphabet), subsets)


def _blocks(group: dict, states) -> list[list]:
    by: dict = {}
    for s in states:
        by.setdefault(group[s], []).append(s)
    return [sorted(b) for b in by.values()]


def regex_to_min_dfa(text: str, name: str = "accept") -> DFA:
    nfa = regex_to_nfa(text)
    return minimise(subset_construction(nfa, {nfa.accept: name}))


# ---------------------------------------------------------------------------
# Tables (for the report and `medu automata`)
# ---------------------------------------------------------------------------

def nfa_table(nfa: NFA) -> tuple[list[str], list[list[str]]]:
    cols = nfa.alphabet + [EPS]
    rows = []
    for s in nfa.states:
        mark = ("→" if s == nfa.start else "") + ("*" if s == nfa.accept else "")
        row = [f"{mark}{s}"]
        for a in cols:
            targets = sorted(t for sym, t in nfa.moves.get(s, []) if sym == a)
            row.append("{" + ",".join(map(str, targets)) + "}" if targets else "-")
        rows.append(row)
    return ["state"] + cols, rows


def dfa_table(dfa: DFA, names: bool = True) -> tuple[list[str], list[list[str]]]:
    rows = []
    for s in dfa.states:
        mark = ("→" if s == dfa.start else "") + ("*" if s in dfa.accept else "")
        row = [f"{mark}{_name(s, names)}"]
        for a in dfa.alphabet:
            t = dfa.moves.get(s, {}).get(a)
            row.append(_name(t, names) if t is not None else "-")
        if dfa.subsets and s < len(dfa.subsets):
            row.append("{" + ",".join(map(str, sorted(dfa.subsets[s]))) + "}")
        row.append(dfa.accept.get(s, ""))
        rows.append(row)
    head = ["state"] + list(dfa.alphabet) + (["NFA states"] if dfa.subsets else []) + ["accepts"]
    return head, rows


def _name(s, names: bool) -> str:
    return f"q{s}" if names else str(s)


def _width(text: str) -> int:
    """Width on screen: tone marks (combining characters) take no space."""
    import unicodedata
    return sum(1 for ch in str(text) if unicodedata.category(ch) != "Mn")


def format_table(head: list[str], rows: list[list[str]]) -> str:
    widths = [max(_width(r[i]) for r in [head] + rows) for i in range(len(head))]

    def line(r):
        return "  ".join(str(c) + " " * (w - _width(c)) for c, w in zip(r, widths)).rstrip()
    return "\n".join([line(head), "  ".join("-" * w for w in widths)] + [line(r) for r in rows])
