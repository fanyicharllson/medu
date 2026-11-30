"""
Grammar theory: the Medumba grammar as data, FIRST, FOLLOW, the LL(1) table,
LR(0) items and the SLR(1) table.

Owner: Charllson
Used by: tools/exam_theory.py (report pages), tests/test_theory.py

A grammar is {nonterminal: [alternative, ...]}; an alternative is a tuple of
symbols, () is ε. The first nonterminal is the start symbol.
"""

from __future__ import annotations

EPS, END = "ε", "$"


def grammar(text: str) -> dict[str, list[tuple[str, ...]]]:
    g: dict[str, list[tuple[str, ...]]] = {}
    for line in text.strip().splitlines():
        left, _, right = line.partition("→")
        g.setdefault(left.strip(), []).extend(
            tuple(s for s in alt.split() if s != EPS) for alt in right.split("|"))
    return g


# G0: the rules as one would first write them: left recursion, a common prefix
# (<sentence>) and an ambiguity (NOUN ADJ NOUN).
G0 = grammar("""
sentence → clauses END | clauses QST END
clauses → clauses CONJ clause | clause
clause → np predicate | predicate
predicate → markers VERB objects adverbs
markers → markers MARKER | ε
objects → objects np | ε
adverbs → adverbs ADV | ε
np → PRON | adjectives noun adjectives possessive numeral demonstrative
adjectives → adjectives ADJ | ε
noun → NOUN | NAME
possessive → POSS | ε
numeral → NUM | ε
demonstrative → DEM | ε
""")

# G1: G0 without left recursion, left factored. Still ambiguous.
G1 = grammar("""
sentence → clause more question END
more → CONJ clause more | ε
question → QST | ε
clause → np predicate | predicate
predicate → markers VERB objects adverbs
markers → MARKER markers | ε
objects → np objects | ε
adverbs → ADV adverbs | ε
np → PRON | adjectives noun adjectives possessive numeral demonstrative
adjectives → ADJ adjectives | ε
noun → NOUN | NAME
possessive → POSS | ε
numeral → NUM | ε
demonstrative → DEM | ε
""")

# G2: the final grammar. In NOUN ADJ NOUN the adjective always belongs to the
# noun that follows (the usual Medumba order), so there is one tree, and LL(1).
G2 = grammar("""
sentence → clause more question END
more → CONJ clause more | ε
question → QST | ε
clause → subject predicate | predicate
subject → PRON | before noun last details
predicate → markers VERB objects adverbs
markers → MARKER markers | ε
objects → PRON objects | ADJ before noun after | noun after | ε
after → ADJ after-adj | det objects | PRON objects | noun after | ε
after-adj → ADJ after-adj | det objects | PRON objects | noun after | ε
adverbs → ADV adverbs | ε
before → ADJ before | ε
last → ADJ last | ε
noun → NOUN | NAME
details → det | ε
det → POSS numeral demonstrative | NUM demonstrative | DEM
numeral → NUM | ε
demonstrative → DEM | ε
""")

# The noun phrase alone, for SLR(1)
NP = grammar("""
np → PRON | core possessive numeral demonstrative
core → ADJ core | NOUN
possessive → POSS | ε
numeral → NUM | ε
demonstrative → DEM | ε
""")


def start(g) -> str:
    return next(iter(g))


def terminals(g) -> list[str]:
    out: list[str] = []
    for alts in g.values():
        for s in (s for alt in alts for s in alt):
            if s not in g and s not in out:
                out.append(s)
    return out


# ---------------------------------------------------------------------------
# FIRST, FOLLOW, LL(1)
# ---------------------------------------------------------------------------

def first_of(seq, first, g) -> set[str]:
    out: set[str] = set()
    for s in seq:
        f = first[s] if s in g else {s}
        out |= f - {EPS}
        if EPS not in f:
            return out
    return out | {EPS}


def first_sets(g) -> dict[str, set[str]]:
    first: dict[str, set[str]] = {n: set() for n in g}
    changed = True
    while changed:
        changed = False
        for n, alts in g.items():
            for alt in alts:
                new = first_of(alt, first, g)
                if not new <= first[n]:
                    first[n] |= new
                    changed = True
    return first


def follow_sets(g) -> dict[str, set[str]]:
    first = first_sets(g)
    follow: dict[str, set[str]] = {n: set() for n in g}
    follow[start(g)].add(END)
    changed = True
    while changed:
        changed = False
        for n, alts in g.items():
            for alt in alts:
                for i, s in enumerate(alt):
                    if s not in g:
                        continue
                    rest = first_of(alt[i + 1:], first, g)
                    new = (rest - {EPS}) | (follow[n] if EPS in rest else set())
                    if not new <= follow[s]:
                        follow[s] |= new
                        changed = True
    return follow


def ll1_table(g) -> tuple[dict, list]:
    """({(nonterminal, terminal): [alternatives]}, conflicting cells)"""
    first, follow = first_sets(g), follow_sets(g)
    table: dict = {}
    for n, alts in g.items():
        for alt in alts:
            f = first_of(alt, first, g)
            for t in (f - {EPS}) | (follow[n] if EPS in f else set()):
                table.setdefault((n, t), []).append(alt)
    return table, [cell for cell, alts in table.items() if len(alts) > 1]


def ll1_parse(g, words) -> tuple[bool, list[tuple[str, str, str]]]:
    """Table-driven parser: (accepted, trace of (stack, input, action))."""
    table, _ = ll1_table(g)
    stack, rest, trace = [END, start(g)], list(words) + [END], []
    while stack:
        shown = (" ".join(reversed(stack)), " ".join(rest))
        top, look = stack.pop(), rest[0]
        if top in g:
            alts = table.get((top, look))
            if not alts:
                trace.append((*shown, "error"))
                return False, trace
            trace.append((*shown, rule(top, alts[0])))
            stack.extend(reversed(alts[0]))
        elif top == look:
            trace.append((*shown, "accept" if top == END else f"match {top}"))
            rest = rest[1:]
        else:
            trace.append((*shown, "error"))
            return False, trace
    return True, trace


def rule(left: str, alt) -> str:
    return f"{left} → {' '.join(alt) or EPS}"


def leftmost(g, words) -> list[str]:
    """Leftmost derivation, one sentential form per line."""
    table, _ = ll1_table(g)
    form, i, rest, lines = [start(g)], 0, list(words) + [END], [start(g)]
    while i < len(form):
        if form[i] in g:
            form[i:i + 1] = table[form[i], rest[i]][0]
            lines.append(" ".join(form))
        else:
            i += 1
    return lines


# ---------------------------------------------------------------------------
# Every sentence up to a length (to compare grammars by brute force)
# ---------------------------------------------------------------------------

def language(g, longest: int) -> set[tuple[str, ...]]:
    # shortest sentence of each symbol: never build a prefix that cannot be finished
    short = {n: longest + 1 for n in g}
    for _ in g:
        for n, alts in g.items():
            short[n] = min([short[n]] + [sum(short.get(s, 1) for s in alt) for alt in alts])

    # by[n][k] = sentences of n with exactly k words; grown one length at a time
    by: dict[str, list[set]] = {n: [set() for _ in range(longest + 1)] for n in g}

    def words(symbols, k) -> set:
        if not symbols:
            return {()} if k == 0 else set()
        head, tail = symbols[0], symbols[1:]
        need = sum(short.get(s, 1) for s in tail)
        if head not in g:
            return {(head,) + w for w in words(tail, k - 1)} if k >= 1 + need else set()
        out: set = set()
        for i in range(short[head], k - need + 1):
            if by[head][i]:
                out |= {a + b for a in by[head][i] for b in words(tail, k - i)}
        return out

    for k in range(longest + 1):
        changed = True
        while changed:
            changed = False
            for n, alts in g.items():
                for alt in alts:
                    made = words(alt, k)
                    if not made <= by[n][k]:
                        by[n][k] |= made
                        changed = True
    return set().union(*by[start(g)])


def count_trees(g, words) -> int:
    """Number of parse trees (2 or more = ambiguous). g: no left recursion."""
    from functools import lru_cache
    words = tuple(words)

    @lru_cache(maxsize=None)
    def seq(symbols, i, j):
        if not symbols:
            return int(i == j)
        head, tail = symbols[0], symbols[1:]
        if head not in g:
            return seq(tail, i + 1, j) if i < j and words[i] == head else 0
        total = 0
        for k in range(i, j + 1):
            trees = one(head, i, k)          # first, so an empty head never recurses
            if trees:
                total += trees * seq(tail, k, j)
        return total

    @lru_cache(maxsize=None)
    def one(n, i, j):
        return sum(seq(alt, i, j) for alt in g[n])

    return one(start(g), 0, len(words))


# ---------------------------------------------------------------------------
# LR(0) items and SLR(1)
# ---------------------------------------------------------------------------

def augment(g) -> dict:
    return {start(g) + "'": [(start(g),)], **g}


def productions(g) -> list[tuple[str, tuple]]:
    return [(n, alt) for n, alts in g.items() for alt in alts]


def closure(items, g) -> frozenset:
    out, todo = set(items), list(items)
    while todo:
        _, alt, dot = todo.pop()
        if dot < len(alt) and alt[dot] in g:
            for new in g[alt[dot]]:
                item = (alt[dot], new, 0)
                if item not in out:
                    out.add(item)
                    todo.append(item)
    return frozenset(out)


def lr0(g) -> tuple[list[frozenset], dict]:
    """Canonical collection and goto of the augmented grammar."""
    a = augment(g)
    symbols = list(g) + terminals(g)
    states, goto, i = [closure([(start(a), a[start(a)][0], 0)], a)], {}, 0
    while i < len(states):
        for s in symbols:
            moved = [(n, alt, d + 1) for n, alt, d in states[i] if d < len(alt) and alt[d] == s]
            if moved:
                new = closure(moved, a)
                if new not in states:
                    states.append(new)
                goto[i, s] = states.index(new)
        i += 1
    return states, goto


def slr_table(g) -> tuple[dict, list]:
    """({(state, symbol): [actions]}, conflicts): s3 shift, r2 reduce, acc, or a goto."""
    states, goto = lr0(g)
    follow, prods, table = follow_sets(g), productions(augment(g)), {}

    def put(i, s, action):
        if action not in table.setdefault((i, s), []):
            table[i, s].append(action)
    for (i, s), j in goto.items():
        put(i, s, str(j) if s in g else f"s{j}")
    for i, items in enumerate(states):
        for n, alt, dot in items:
            if dot == len(alt):
                if n not in g:
                    put(i, END, "acc")
                else:
                    for t in follow[n]:
                        put(i, t, f"r{prods.index((n, alt))}")
    return table, [cell for cell, acts in table.items() if len(acts) > 1]


def slr_parse(g, words) -> tuple[bool, list[tuple[str, str, str]]]:
    table, _ = slr_table(g)
    prods, stack, rest, trace = productions(augment(g)), [0], list(words) + [END], []
    while True:
        shown = (" ".join(map(str, stack)), " ".join(rest))
        act = table.get((stack[-1], rest[0]), ["error"])[0]
        if act in ("acc", "error"):
            trace.append((*shown, "accept" if act == "acc" else act))
            return act == "acc", trace
        if act[0] == "s":
            trace.append((*shown, f"shift {act[1:]}"))
            stack.append(int(act[1:]))
            rest = rest[1:]
        else:
            n, alt = prods[int(act[1:])]
            trace.append((*shown, f"reduce {rule(n, alt)}"))
            if alt:
                del stack[-len(alt):]
            stack.append(int(table[stack[-1], n][0]))
