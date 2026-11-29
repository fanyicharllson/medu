"""
Lexical specification of Medumba: the alphabet Σ and the regular expressions
of every token class. The lexer runs on the minimal DFAs built from them.

Owner: Charllson
Used by: lexer.py, tools/automata_report.py, the report (Part 2).

Alphabet Σ (General Alphabet of Cameroon Languages, as used for Medumba)
    V  vowels        a e i o u ə ɛ ʉ ɑ ɔ ɨ   (and capitals)
    N  nasals        m n ŋ
    G  glides        w y
    C  consonants    b c d f g h j k l p r s t v z ʼ ʃ ʒ q x   (ʼ = glottal stop)
    T  tone marks    ̀ low  ́ high  ̂ falling  ̌ rising  ̄ mid   (on a vowel or a nasal)
    D  digits        0-9
    P  punctuation   . ? ! , ; :
    H  hyphen        -
    S  space

Two levels, like most real lexers:
    1. The SCANNER cuts the line into tokens. It reads one class per character
       (L = any letter, with or without a tone mark).
    2. The SYLLABLE checker reads one class per letter AND per tone mark
       (nɛ̌n -> N V T N) and accepts only words made of Medumba syllables.
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache

from medu import automata

VOWELS = set("aeiouəɛʉɑɔɨ")
NASALS = set("mnŋ")
GLIDES = set("wy")
CONSONANTS = set("bcdfghjklprstvzʼʃʒqx")
TONES = {"̀": "low", "́": "high", "̂": "falling",
         "̌": "rising", "̄": "mid"}
PUNCTUATION = set(".?!,;:")
DIGITS = set("0123456789")

ALPHABET = {
    "V": "vowels: " + " ".join(sorted(VOWELS)),
    "N": "nasals: " + " ".join(sorted(NASALS)),
    "G": "glides: " + " ".join(sorted(GLIDES)),
    "C": "consonants: " + " ".join(sorted(CONSONANTS)),
    "T": "tone marks: à á â ǎ ā (low, high, falling, rising, mid)",
    "D": "digits: 0-9",
    "P": "punctuation: " + " ".join(sorted(PUNCTUATION)),
    "H": "hyphen: -",
    "S": "space",
}

# ---------------------------------------------------------------------------
# Regular expressions
# ---------------------------------------------------------------------------

# Scanner (one symbol per character: L letter, D digit, P punctuation, H hyphen, S space)
SCANNER = {
    "NUMBER": "{D}+",
    "WORD":   "{L}+ ( {H} {L}+ )*",
    "PUNCT":  "{P}",
    "SPACE":  "{S}+",
}

# A Medumba syllable is (C)(C)V(N) in the exam's notation. Written out:
#   onset   = a nasal before a consonant (mb, nts), one or two consonants
#             (gh, ts) or a nasal, then maybe one or two glides (w, yw)
#   nucleus = one vowel or two (long vowel / diphthong), each with or
#             without a tone mark, or a syllabic nasal with a tone (ŋ̂ "yes")
#   coda    = a nasal or a consonant (n, m, ŋ, ʼ, b, d, g ...)
ONSET = "( {N} | {N}{C} | {N}{C}{C} | {C} | {C}{C} )? ( {G} | {G}{G} )?"
NUCLEUS = "( {V}{T}? ({V}{T}?)? | {N}{T} )"
CODA = "( {N} | {C} )?"
SYLLABLE = f"{ONSET} {NUCLEUS} {CODA}"
WORD_SHAPE = f"( {SYLLABLE} )+"

# Grammar particles, letter by letter (the exam asks for regexes of the
# negation and question particles). Tone marks are written as in the dictionary.
PARTICLES = {
    "NEG": "kə̀ | kə̂ʼ | kɑ̂ | nga",
    "QST": "ki | gi | ndʉ̂gə",
}

# The token classes drawn in the report (NFA -> DFA -> minimal DFA)
REPORT_CLASSES = {
    "NUMBER": SCANNER["NUMBER"],
    "SYLLABLE": SYLLABLE,
    "NEG": PARTICLES["NEG"],
}


# ---------------------------------------------------------------------------
# Characters -> alphabet symbols
# ---------------------------------------------------------------------------

def _base(ch: str) -> tuple[str, list[str]]:
    """Letter without its tone marks + the list of tone marks."""
    parts = unicodedata.normalize("NFD", ch)
    return parts[0], [m for m in parts[1:] if unicodedata.category(m) == "Mn"]


def letter_class(ch: str) -> str | None:
    """V / N / G / C for one letter (any case, tones removed), else None."""
    base = _base(ch)[0].lower()
    for name, group in (("V", VOWELS), ("N", NASALS), ("G", GLIDES), ("C", CONSONANTS)):
        if base in group:
            return name
    return None


def scan_class(ch: str) -> str:
    """Scanner symbol of one character: L D P H S, or X (not in Σ)."""
    if ch.isspace():
        return "S"
    if ch in DIGITS:
        return "D"
    if ch in PUNCTUATION:
        return "P"
    if ch == "-":
        return "H"
    if unicodedata.category(ch) == "Mn":
        return "L"                                  # a lone tone mark
    if letter_class(ch) is not None:
        return "L"
    if unicodedata.category(ch).startswith("L"):
        return "L"                                  # other letters: loanwords, names
    return "X"


def syllable_symbols(word: str) -> list[str]:
    """nɛ̌n -> ['N', 'V', 'T', 'N']. Letters outside Σ become '?'."""
    out = []
    for ch in unicodedata.normalize("NFC", word):
        if ch in ("-",):
            continue
        base, marks = _base(ch)
        if unicodedata.category(base) == "Mn":     # a tone mark on its own
            out.append("T")
            continue
        out.append(letter_class(base) or "?")
        out += ["T"] * len(marks)
    return out


def has_tone(word: str) -> bool:
    return any(m in TONES for ch in word for m in unicodedata.normalize("NFD", ch))


def particle_symbols(word: str) -> list[str]:
    """Letters and tone marks one by one: kə̀ -> ['k', 'ə', '̀']."""
    return list(unicodedata.normalize("NFD", word))


# ---------------------------------------------------------------------------
# The automata (built once)
# ---------------------------------------------------------------------------

def _decompose(regex: str) -> str:
    """Particle regexes: write tone marks as separate symbols."""
    return unicodedata.normalize("NFD", regex)


@lru_cache(maxsize=None)
def scanner_dfa() -> automata.DFA:
    """All scanner classes in one minimal DFA (maximal munch picks the class)."""
    nfas = {name: automata.regex_to_nfa(rx) for name, rx in SCANNER.items()}
    nfa, tags = automata.union(nfas)
    return automata.minimise(automata.subset_construction(nfa, tags))


@lru_cache(maxsize=None)
def syllable_dfa() -> automata.DFA:
    return automata.regex_to_min_dfa(WORD_SHAPE, "WORD")


@lru_cache(maxsize=None)
def particle_dfa() -> automata.DFA:
    nfas = {name: automata.regex_to_nfa(_decompose(rx)) for name, rx in PARTICLES.items()}
    nfa, tags = automata.union(nfas)
    return automata.minimise(automata.subset_construction(nfa, tags))


def valid_shape(word: str) -> bool:
    """Is the word made of Medumba syllables? (names in capitals are not checked)"""
    return all(syllable_dfa().accepts(syllable_symbols(part))
               for part in word.split("-") if part)


def particle_class(word: str) -> str | None:
    """'NEG' / 'QST' when the word is a negation or question particle."""
    return particle_dfa().run(particle_symbols(word))[0]
