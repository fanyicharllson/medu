"""
Write docs/exam/: the tables and diagrams of the report (Parts 2 and 4).

Everything is computed from the code (medu/lexspec.py, medu/automata.py,
medu/grammars.py), nothing is typed by hand, so the report matches Medu.

    python -m pip install matplotlib
    python tools/exam_theory.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch  # noqa: E402

from medu import analysis, automata, languages, lexspec, parser_text  # noqa: E402
from medu import grammars as gr  # noqa: E402

OUT = ROOT / "docs" / "exam"
IMG = OUT / "img"
TONE_NAMES = {mark: f"{name} tone" for mark, name in lexspec.TONES.items()}


def sym(s: str) -> str:
    return "ʼ (glottal)" if s == "ʼ" else TONE_NAMES.get(s, s)


# ---------------------------------------------------------------------------
# Drawing an automaton
# ---------------------------------------------------------------------------

def layout(states, edges, start) -> dict:
    """Left to right by distance from the start; each column spread vertically."""
    depth, todo = {start: 0}, [start]
    while todo:
        s = todo.pop(0)
        for a, _, b in edges:
            if a == s and b not in depth:
                depth[b] = depth[s] + 1
                todo.append(b)
    columns: dict[int, list] = {}
    for s in states:
        columns.setdefault(depth.get(s, 0), []).append(s)
    pos = {}
    for x, column in sorted(columns.items()):
        def key(s):
            ys = [pos[a][1] for a, _, b in edges if b == s and a in pos]
            return -(sum(ys) / len(ys)) if ys else 0
        column.sort(key=lambda s: (key(s), s))
        for i, s in enumerate(column):
            pos[s] = (x * 2.2, ((len(column) - 1) / 2 - i) * 1.7 + (0.25 if x % 2 else 0))
    return pos


def draw(name: str, states, edges, start, accept, title: str) -> str:
    pos = layout(states, edges, start)
    joined: dict[tuple, list] = {}
    for a, s, b in edges:
        joined.setdefault((a, b), []).append(sym(s))
    xs, ys = [p[0] for p in pos.values()], [p[1] for p in pos.values()]
    w, h = max(xs) - min(xs) + 3.4, max(ys) - min(ys) + 3.4
    scale = min(1.0, 16 / w)
    fig, ax = plt.subplots(figsize=(max(4, w * scale), max(2.2, h * scale)))
    r, size = 0.36, 10 * max(0.55, scale)
    for (a, b), labels in joined.items():
        text = ", ".join(labels)
        (x1, y1), (x2, y2) = pos[a], pos[b]
        if a == b:
            ax.add_patch(FancyArrowPatch((x1 - 0.2, y1 + 0.3), (x1 + 0.2, y1 + 0.3),
                                         connectionstyle="arc3,rad=-1.9", arrowstyle="-|>",
                                         mutation_scale=9, color="#555", lw=1))
            ax.text(x1, y1 + 0.86, text, ha="center", fontsize=size, color="#B45309")
            continue
        far, back = abs(x2 - x1) > 2.3, x2 <= x1
        bend = 0.32 if back else (-0.25 if far else (0.15 if (b, a) in joined else 0))
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), connectionstyle=f"arc3,rad={bend}",
                                     arrowstyle="-|>", mutation_scale=10, color="#555", lw=1,
                                     shrinkA=r * 72 * scale, shrinkB=r * 72 * scale))
        mx = (x1 + x2) / 2 + bend * (y2 - y1) / 2
        my = (y1 + y2) / 2 - bend * (x2 - x1) / 2
        ax.text(mx, my + 0.1, text, ha="center", va="bottom", fontsize=size, color="#B45309",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.6, "alpha": 0.85})
    for s, (x, y) in pos.items():
        ax.add_patch(Circle((x, y), r, facecolor="#EEF2FF", edgecolor="#312E81", lw=1.2, zorder=3))
        if s in accept:
            ax.add_patch(Circle((x, y), r - 0.07, fill=False, edgecolor="#312E81", lw=1.2, zorder=3))
        ax.text(x, y, str(s), ha="center", va="center", fontsize=size, zorder=4)
    sx, sy = pos[start]
    ax.add_patch(FancyArrowPatch((sx - 1.1, sy), (sx - r, sy), arrowstyle="-|>",
                                 mutation_scale=10, color="#555", lw=1))
    ax.set_title(title, fontsize=11)
    ax.set_xlim(min(xs) - 1.4, max(xs) + 1.2)
    ax.set_ylim(min(ys) - 1.5, max(ys) + 1.6)
    ax.set_aspect("equal")
    ax.axis("off")
    path = IMG / f"{name}.png"
    fig.savefig(path, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return f"img/{path.name}"


def nfa_edges(n):
    return [(a, s, b) for a, outs in n.moves.items() for s, b in outs]


def dfa_edges(d):
    return [(a, s, b) for a, outs in d.moves.items() for s, b in outs.items()]


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------

def md(head, rows) -> str:
    def cell(c):
        return str(c).replace("|", "\\|")
    return "\n".join(["| " + " | ".join(map(cell, head)) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(map(cell, r)) + " |" for r in rows]) + "\n"


def bnf(g) -> str:
    return "```\n" + "\n".join(
        f"<{n}> ::= " + " | ".join(" ".join(f"<{s}>" if s in g else s for s in alt) or "ε"
                                   for alt in alts) for n, alts in g.items()) + "\n```\n"


# ---------------------------------------------------------------------------
# Part 2: automata
# ---------------------------------------------------------------------------

CLASSES = [
    ("number", "NUMBER", lexspec.SCANNER["NUMBER"], lexspec.scan_class,
     ["12", "305", "3a"], "One symbol per character: D digit."),
    ("word", "WORD (scanner)", lexspec.SCANNER["WORD"], lexspec.scan_class,
     ["mbʉ", "ntsə", "jʉ-"], "One symbol per character: L letter (with or without tone), H hyphen."),
    ("neg", "NEG (negation particles)", lexspec._decompose(lexspec.PARTICLES["NEG"]), None,
     ["kə̀", "nga", "kə"], "One symbol per letter and per tone mark. `kə` is a dictionary word, "
                          "but without its tone it is not the negation."),
    ("qst", "QST (question particles)", lexspec._decompose(lexspec.PARTICLES["QST"]), None,
     ["ki", "ndʉ̂gə", "kə"], "One symbol per letter and per tone mark."),
    ("syllables", "Medumba word (syllables)", lexspec.WORD_SHAPE, "syllables",
     ["ntsə", "nɛ̌n", "pegement"], "The drawings of this class are crowded: use its tables. One symbol per letter and per tone mark: V vowel, N nasal, "
     "G glide, C consonant, T tone. `pegement` is in the dictionary (it looks like a loanword): "
     "the rule rejects it. The lexer still accepts it, because it looks words up first."),
]


def to_symbols(word, how):
    if how is None:
        return lexspec.particle_symbols(word)
    if how == "syllables":
        return lexspec.syllable_symbols(word)
    return [how(ch) for ch in word]


def automata_page() -> str:
    out = ["# Part 2: automata and lexical specification", "",
           "Generated by `tools/exam_theory.py` from the code. Do not edit by hand.", "",
           "## The input alphabet Σ", "",
           md(["class", "symbols"], [[f"**{k}**", v.split(": ", 1)[-1]]
                                     for k, v in lexspec.ALPHABET.items()]),
           "`L` in the scanner means any letter (V, N, G or C), with or without its tone mark.", "",
           "## Regular expressions", "",
           md(["token class", "regular expression"],
              [[k, f"`{v}`"] for k, v in lexspec.SCANNER.items()]
              + [["onset", f"`{lexspec.ONSET}`"], ["nucleus", f"`{lexspec.NUCLEUS}`"],
                 ["coda", f"`{lexspec.CODA}`"], ["syllable", "`onset nucleus coda`"],
                 ["Medumba word", "`( syllable )+`"]]
              + [[f"{k} particles", f"`{v}`"] for k, v in lexspec.PARTICLES.items()]),
           "The syllable rule was adjusted on Medu's own dictionary, so how many dictionary words "
           "it accepts is not an independent measure.", ""]
    for key, name, rx, how, words, note in CLASSES:
        nfa = automata.regex_to_nfa(rx)
        dfa = automata.subset_construction(nfa, {nfa.accept: key.upper()})
        steps: list = []
        small = automata.minimise(dfa, steps)
        out += [f"## {name}", "", note, "",
                f"**{nfa.count} NFA states → {len(dfa.states)} DFA states → "
                f"{len(small.states)} in the minimal DFA.**", "", "### NFA (Thompson)", ""]
        if nfa.count <= 40:
            out += [f"![NFA]({draw(key + '-nfa', nfa.states, nfa_edges(nfa), nfa.start, {nfa.accept}, f'{name}: NFA')})", ""]
        else:
            out += [f"The NFA has {nfa.count} states, too many for a readable drawing: "
                    "its table is the transition table below.", ""]
        head, rows = automata.nfa_table(nfa)
        out += [md([sym(c) for c in head], rows), "→ start, * accepting.", "",
                "### DFA (subset construction)", "",
                f"![DFA]({draw(key + '-dfa', dfa.states, dfa_edges(dfa), dfa.start, set(dfa.accept), f'{name}: DFA')})", ""]
        head, rows = automata.dfa_table(dfa)
        out += [md([sym(c) for c in head], rows), "### Minimal DFA (partition refinement)", ""]
        out += [f"{i + 1}. " + "  ".join("{" + ",".join(f"q{s}" for s in b) + "}" for b in blocks)
                for i, blocks in enumerate(steps)]
        out += ["", f"![minimal DFA]({draw(key + '-min', small.states, dfa_edges(small), small.start, set(small.accept), f'{name}: minimal DFA')})", ""]
        head, rows = automata.dfa_table(small)
        head = ["DFA states" if c == "NFA states" else sym(c) for c in head]
        out += [md(head, rows), "### Traces", ""]
        for w in words:
            verdict, trace = small.run(to_symbols(w, how))
            path = "q" + str(small.start)
            for _, s, nxt in trace:
                path += f" –{sym(s)}→ " + (f"q{nxt}" if nxt is not None else "**stuck**")
            why = "**accepted**" if verdict else (
                "**rejected**" + ("" if trace and trace[-1][2] is None else " (not an accepting state)"))
            out.append(f"- `{w}`: {path}: {why}")
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Part 4: grammar
# ---------------------------------------------------------------------------

SENTENCES = ["mə kə̀ nu ntsə.", "mə yən ndʉb mbʉ yɑm.", "mə jʉ caŋ mbɑ̀ a nu ntsə."]


def g2_tree(words, texts) -> str:
    """Parse tree of the final grammar, drawn as text."""
    table, _ = gr.ll1_table(gr.G2)
    i, lines = 0, []

    def build(s):
        nonlocal i
        if s not in gr.G2:
            node = (f"{s}  {texts[i]}", [])
            i += 1
            return node
        alt = table[s, words[i] if i < len(words) else gr.END][0]
        return f"<{s}>", [build(x) for x in alt] or [("ε", [])]

    def show(node, prefix=""):
        for k, child in enumerate(node[1]):
            last = k == len(node[1]) - 1
            lines.append(prefix + ("└── " if last else "├── ") + child[0])
            show(child, prefix + ("    " if last else "│   "))
    root = build(gr.start(gr.G2))
    lines.append(root[0])
    show(root)
    return "```\n" + "\n".join(lines) + "\n```\n"


def grammar_page() -> str:
    lang = languages.load("medumba")
    g = gr.G2
    first, follow = gr.first_sets(g), gr.follow_sets(g)
    table, conflicts = gr.ll1_table(g)
    table1, conflicts1 = gr.ll1_table(gr.G1)
    assert not conflicts
    terms = gr.terminals(g)
    order = lambda s: " ".join(t for t in terms + ["$", "ε"] if t in s)  # noqa: E731
    out = ["# Part 4: grammar and syntactic analysis", "",
           "Generated by `tools/exam_theory.py` from `medu/grammars.py`. Do not edit by hand.", "",
           "## 4.1 The grammar as first written (G0)", "", bnf(gr.G0),
           "Terminals are word categories: PRON (mə), NOUN (mbʉ), NAME (Ariane), VERB (jʉ), "
           "MARKER (kə̀ not, fə̀ past, àʼ future, nɛ̌n -ing, nùm always), ADJ, ADV, POSS (yɑm), "
           "NUM (tad), DEM (yə̂n), CONJ, QST (ki), END (. ? !).", "",
           "## 4.2 Preparing it for top-down parsing (G1)", "",
           "**Left recursion**, removed with A → A α | β becoming A → β A', A' → α A' | ε:", "",
           md(["before", "after"], [
               ["clauses → clauses CONJ clause \\| clause", "clauses → clause more; more → CONJ clause more \\| ε"],
               ["markers → markers MARKER \\| ε", "markers → MARKER markers \\| ε"],
               ["objects → objects np \\| ε", "objects → np objects \\| ε"],
               ["adverbs → adverbs ADV \\| ε", "adverbs → ADV adverbs \\| ε"],
               ["adjectives → adjectives ADJ \\| ε", "adjectives → ADJ adjectives \\| ε"]]).replace("\\\\|", "\\|"),
           "**Left factoring:** the two sentence rules share `clauses`, so "
           "`sentence → clauses END | clauses QST END` becomes "
           "`sentence → clause more question END`, `question → QST | ε`.", "", bnf(gr.G1),
           "## 4.3 Ambiguity, and the final grammar (G2)", "",
           "G1 is still **ambiguous**. `PRON VERB NOUN ADJ NOUN END` has "
           f"{gr.count_trees(gr.G1, 'PRON VERB NOUN ADJ NOUN END'.split())} parse trees, because an "
           "adjective can end one noun phrase or start the next:", "",
           "- (NOUN ADJ) (NOUN): the adjective describes the first noun",
           "- (NOUN) (ADJ NOUN): the adjective describes the second noun", "",
           "In the LL(1) table of G1 this is a conflict in "
           + ", ".join(f"M[{n}, {t}] = { {gr.rule(n, a) for a in table1[n, t]} }" for n, t in conflicts1)
           + ".", "",
           "In our fieldwork sentences adjectives usually come before the noun, so we choose the second "
           "reading: **an adjective belongs to the noun that follows, if there is one**. G2 "
           "writes that choice into the rules: after an object noun, `after` and `after-adj` read the "
           "adjectives first and only then see whether a noun follows.", "", bnf(g),
           "Checked by program (`tests/test_theory.py`): G0, G1 and G2 accept the same sentences up to "
           "5 symbols; every G2 sentence up to 5 symbols has exactly one tree; and for **every** "
           "combination of up to 4 categories followed by END, Medu's parser accepts exactly what G2 accepts. "
           "That test uses words with one category each; for words with several, the parser looks further "
           "ahead to choose the category.", "",
           "## 4.4 FIRST and FOLLOW", "",
           md(["nonterminal", "FIRST", "FOLLOW"], [[n, order(first[n]), order(follow[n])] for n in g]),
           "## 4.5 LL(1) table", "", "An empty cell is a syntax error. No cell has two rules, so G2 is LL(1).", ""]
    half = 7
    for part in (terms[:half], terms[half:]):
        out.append(md([""] + part, [[f"**{n}**"] + [
            " ".join(table[n, t][0]) or "ε" if (n, t) in table else "" for t in part] for n in g]))
    out += ["## 4.6 Leftmost derivations, parse trees and an LL(1) trace", "",
            "`medu tree` draws these same trees, without the ε branches and with attributes.", ""]
    for k, text in enumerate(SENTENCES):
        r = analysis.analyse(text, lang)[0]
        assert r.accepted, text
        leaves = r.tree.leaves()
        words, texts = [x.label for x in leaves], [x.token.text for x in leaves]
        out += [f"### `{text}` ({r.english.replace('*', '')})", "",
                "Categories: `" + " ".join(words) + "`", "", "```"]
        out += [("   " if i == 0 else "⇒  ") + line for i, line in enumerate(gr.leftmost(g, words))]
        out += ["```", "", g2_tree(words, texts)]
        if k == 0:
            ok, trace = gr.ll1_parse(g, words)
            out += ["LL(1) trace (top of the stack on the left):", "", md(["stack", "input", "action"], trace)]
    bad = "PRON MARKER END".split()
    out += ["### A rejected sentence: `mə kə̀.`", "", md(["stack", "input", "action"], gr.ll1_parse(g, bad)[1]),
            "The table has no rule here: after the marker a VERB (or another MARKER) is expected. "
            "Medu reports E201 at this place, then panic mode skips to the next END (. ? !).", ""]
    out += slr_section()
    return "\n".join(out)


def slr_section() -> list[str]:
    g = gr.NP
    states, goto = gr.lr0(g)
    table, conflicts = gr.slr_table(g)
    assert not conflicts
    prods = gr.productions(gr.augment(g))
    follow = gr.follow_sets(g)
    terms, nts = gr.terminals(g) + ["$"], list(g)

    def item(i):
        n, alt, d = i
        return f"{n} → {' '.join(alt[:d] + ('•',) + alt[d:])}"
    out = ["## 4.7 SLR(1) for the noun phrase", "",
           "A sub-grammar of the noun phrase (adjectives before the noun; adjectives after it and "
           "names are left out to keep the tables small):", "",
           md(["no.", "production"], [[i, gr.rule(*p)] for i, p in enumerate(prods)]),
           md(["nonterminal", "FOLLOW"], [[n, " ".join(t for t in terms if t in follow[n])] for n in g]),
           "### Canonical collection of LR(0) items", ""]
    for i, items in enumerate(states):
        moves = ", ".join(f"{s} → I{j}" for (a, s), j in goto.items() if a == i)
        out.append(f"**I{i}**" + (f" (goto: {moves})" if moves else "") + "\n\n```\n"
                   + "\n".join(sorted(map(item, items), key=lambda x: (x.startswith("np'") is False, x))) + "\n```\n")
    out += ["### SLR(1) table", "", "s3 = shift and go to state 3, r2 = reduce with production 2. No cell has two actions.", "",
            md(["state"] + terms + nts, [[i] + [(table.get((i, s)) or [""])[0] for s in terms + nts]
                                         for i in range(len(states))]),
            "### Trace: `ndʉb mbʉ yɑm` (ADJ NOUN POSS)", "",
            md(["stack", "input", "action"], gr.slr_parse(g, "ADJ NOUN POSS".split())[1]),
            "### Rejected: `mbʉ yə̂n tad` (NOUN DEM NUM)", "",
            md(["stack", "input", "action"], gr.slr_parse(g, "NOUN DEM NUM".split())[1]),
            "## 4.8 LL(1) and SLR(1) compared", "",
            md(["", "LL(1)", "SLR(1)"], [
                ["direction", "top-down, from the rule to the words", "bottom-up, from the words to the rule"],
                ["derivation", "leftmost", "rightmost, in reverse"],
                ["left recursion", "must be removed", "allowed"],
                ["left factoring", "needed", "not needed"],
                ["decision", "from the next word alone", "from the state and the next word, after reading the whole right side"],
                ["size here", f"noun phrase: {len(g)} rows", f"noun phrase: {len(states)} states"],
                ["by hand", "easy: one function per rule", "hard: the table is made by a program"],
                ["error messages", "natural: the rule being read says what was expected", "expected words are read off the row of the state"]]),
            "Medu's parser is recursive descent, the function form of top-down parsing. The SLR(1) parser "
            "above is for comparison only.", ""]
    return out


def main() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    (OUT / "automata.md").write_text(automata_page(), encoding="utf-8", newline="\n")
    (OUT / "grammar.md").write_text(grammar_page(), encoding="utf-8", newline="\n")
    (OUT / "README.md").write_text("""# Report material (generated)

| Page | Exam part | Presented by |
|---|---|---|
| [automata.md](automata.md) | Part 2: alphabet, regular expressions, NFA, DFA, minimal DFA, traces | Adrien |
| [grammar.md](grammar.md) | Part 4: BNF, transformations, FIRST/FOLLOW, LL(1), derivations, LR(0), SLR(1) | Charllson |

Made by `python tools/exam_theory.py` from Medu's own code. Run it again after a change.
The pages hold more than the 30-page report can: choose the tables you need.
Not here yet: the pumping lemma proof (Part 2 iii).
""", encoding="utf-8", newline="\n")
    print("docs/exam written:", len(list(IMG.glob("*.png"))), "diagrams")


if __name__ == "__main__":
    main()
