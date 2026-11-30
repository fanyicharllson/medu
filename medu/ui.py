"""
Terminal look and feel: the Medu banner, colours and styled output.

Owner: Charllson (shared - every message the user sees goes through here).
Used by: cli.py (Adrien).

    from medu import ui
    ui.setup()                         # once, at start: UTF-8 + colours on Windows
    print(ui.banner("medumba"))        # big banner: interactive prompt, --version
    print(ui.header("medumba", "run")) # one line: medu run / translate
    print(ui.section("English version"))
    print(ui.result("Emperor"))
    print(ui.error(err, filename, clean_source))

Colours switch off automatically when output goes to a file, or when the
NO_COLOR environment variable is set. FORCE_COLOR=1 forces them on.
Preview everything with:  python -m medu.ui
"""

from __future__ import annotations

import os
import sys

from medu import textwidth
from medu import __authors__, __company__, __version__
from medu.errors import MeduError

# 256-colour palette, inspired by Ndop cloth: indigo and ochre
INDIGO = "38;5;69"
OCHRE = "38;5;172"
GREEN = "38;5;71"
RED = "38;5;203"
DIM = "2"
BOLD = "1"

LOGO = r"""
 __  __ _____ ____  _   _
|  \/  | ____|  _ \| | | |
| |\/| |  _| | | | | | | |
| |  | | |___| |_| | |_| |
|_|  |_|_____|____/ \___/
"""

LANGUAGE_NAMES = {"medumba": "Mə̀dʉ̂mbɑ̀", "bafut": "Bɨfɨɨ̀"}

_color: bool | None = None


def _enable_windows_ansi() -> None:
    """Old Windows consoles need this switch before they show colours."""
    if os.name != "nt":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # stdout
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def _git_bash_terminal() -> bool:
    """Git Bash (mintty) talks to Python through a pipe, so isatty() says no
    even though the window shows colours. Not when writing to a file."""
    if not os.environ.get("TERM", "").startswith("xterm"):
        return False
    try:
        import stat
        return not stat.S_ISREG(os.fstat(sys.stdout.fileno()).st_mode)
    except (OSError, ValueError, AttributeError):
        return False


def setup(color: bool | None = None) -> None:
    """Call once at start-up. color=None decides automatically."""
    global _color
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8-sig" if stream is sys.stdin else "utf-8")
        except (AttributeError, ValueError):
            pass
    if color is None:
        if os.environ.get("NO_COLOR"):
            color = False
        elif os.environ.get("FORCE_COLOR"):
            color = True
        else:
            color = sys.stdout.isatty() or _git_bash_terminal()
    if color:
        _enable_windows_ansi()
    _color = color


def use_color() -> bool:
    return bool(_color)


def paint(text: str, *codes: str) -> str:
    if not use_color() or not codes:
        return text
    return f"\033[{';'.join(codes)}m{text}\033[0m"


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------

def banner(language: str = "medumba", hint: bool = True) -> str:
    """Two lines above files and help (hide it with -q)."""
    name = LANGUAGE_NAMES.get(language, language.title())
    text = (paint("Medu", INDIGO, BOLD) + paint(f" v{__version__}", OCHRE, BOLD)
            + paint(f"  {name} → English", DIM) + "\n"
            + paint(f"{__company__} · {__authors__}", DIM) + "\n")
    user = user_name()
    if user and hint:
        text += paint(f"Welcome, {user}!", GREEN, BOLD) + "\n"
    if hint:
        text += paint("Type a sentence. Commands: help, cls, version, exit", DIM) + "\n"
    return text


REPO = "https://github.com/fanyicharllson/medu"

# Logo gradient, top to bottom: light indigo -> deep indigo
LOGO_SHADES = ["38;5;117", "38;5;111", "38;5;105", "38;5;99", "38;5;63"]
FRAME = "38;5;60"


def visible_len(text: str) -> int:
    """Width on screen: no colour codes; tone marks as measured (textwidth.py)."""
    return textwidth.width(text)


def columns() -> int:
    import shutil
    return shutil.get_terminal_size((80, 25)).columns


CARD = 66           # widest card, without its two borders
NARROWEST = 50      # below this: no borders, plain lines


def first_launch() -> bool:
    """True once per user: the big logo is shown the first time only."""
    seen = config_path().with_name("seen.txt")
    try:
        if seen.exists():
            return False
        seen.parent.mkdir(parents=True, exist_ok=True)
        seen.write_text(__version__, encoding="utf-8")
        return True
    except OSError:
        return False


def welcome(language: str = "medumba", words: int = 0, load_seconds: float = 0.0,
            big: bool = False, cols: int | None = None) -> str:
    """Start screen of the prompt: a small card that fits the window.
    big=True adds the logo (first launch, or medu --banner)."""
    cols = columns() if cols is None else cols
    width = min(CARD, cols - 3)              # 2 borders + 1 so the line never wraps
    framed = width >= NARROWEST
    name = LANGUAGE_NAMES.get(language, language.title())
    user = user_name()

    rows = []
    if big and framed:
        for shade, art in zip(LOGO_SHADES, LOGO.strip("\n").split("\n")):
            rows.append("   " + paint(art, shade, BOLD))
    first = " " + paint(f"{name} → English", BOLD) + paint(" · ", DIM) + paint("offline", GREEN)
    if user:
        hello = paint(f"Welcome{'' if big else ' back'}, {user}!", GREEN, BOLD)
        joined = first + paint(" · ", DIM) + hello
        if visible_len(joined) <= width:
            first = joined
        else:                                # a long name: its own line, cut if needed
            rows.append(" " + paint(f"Welcome, {user}!"[:max(10, width - 2)], GREEN, BOLD))
    rows.append(first)
    rows.append(" " + paint("Try  ", OCHRE, BOLD) + paint("mə nɛ̌n zi", OCHRE)
                + paint("  →  ", DIM) + paint("I am sleeping.", GREEN))
    rows.append(" " + "  ".join(paint(c, INDIGO, BOLD) + paint(f" {d}", DIM) for c, d in
                                (("help", "guide"), ("tree", "parse"), ("cls", "clear"),
                                 ("exit", "quit"))))
    rows.append(" " + paint(f"{__company__} · {__authors__}", DIM))

    title = f" Medu v{__version__} "
    if framed:
        lines = [paint("╭─", FRAME) + paint(title, OCHRE, BOLD)
                 + paint("─" * (width - 1 - len(title)) + "╮", FRAME)]
        lines += [paint("│", FRAME) + textwidth.pad(row, width) + paint("│", FRAME)
                  for row in rows]
        lines.append(paint("╰" + "─" * width + "╯", FRAME))
    else:
        lines = [paint(title.strip(), OCHRE, BOLD)] + rows
    status = (paint(" ● ", INDIGO) + paint(f"{words:,} words", DIM)
              + paint("  ● ", OCHRE) + paint(f"started in {ms(load_seconds)}", DIM))
    return "\n".join(lines) + "\n" + status + "\n"


def config_path():
    """%APPDATA%\\Medu\\config.json, written by the installer's 'About you' page."""
    from pathlib import Path
    base = os.environ.get("MEDU_CONFIG_DIR") or os.path.join(
        os.environ.get("APPDATA", os.path.expanduser("~")), "Medu")
    return Path(base) / "config.json"


def user_name() -> str:
    """The name given in the installer, or '' (works offline, nothing is sent)."""
    import json
    try:
        data = json.loads(config_path().read_text(encoding="utf-8-sig"))
        return str(data.get("name", "")).strip()[:40]
    except (OSError, ValueError, AttributeError):
        return ""


def version_text() -> str:
    """medu -v / medu --version"""
    return (paint("Medu", INDIGO, BOLD) + f" {__version__}\n"
            + paint(f"{__company__} · {__authors__}\n{REPO}", DIM))


def help_text(prompt_mode: bool = False) -> str:
    """medu --help, and 'help' inside the medu> prompt."""
    h = lambda s: paint(s, OCHRE, BOLD)      # noqa: E731  section titles
    c = lambda s: paint(s, INDIGO, BOLD)     # noqa: E731  commands
    lines = []
    if prompt_mode:
        lines += [h("Inside medu>"),
                  f"  {c('<a sentence>')}   translate it, e.g.  mə kə̀ jʉ",
                  f"  {c('tree')} <sentence>  annotated parse tree + word-by-word gloss",
                  f"  {c('tokens')} <sentence> token table (class, category, attributes)",
                  f"  {c('check')} <sentence>  accept or reject, with every mistake",
                  f"  {c('help')}           this help",
                  f"  {c('cls')} / {c('clear')}    clear the screen",
                  f"  {c('version')}        Medu version",
                  f"  {c('exit')}           leave Medu", ""]
    lines += [h("From a terminal")]
    for cmd, what in [("medu", "interactive prompt (medu>)"),
                      ("medu translate file.mdt", "translate Medumba sentences"),
                      ("medu run file.med", "run a Medu program (Medu 2.0)"),
                      ("medu check file", "only look for mistakes"),
                      ("medu upgrade", "install the newest version from GitHub"),
                      ("medu downgrade 1.0.0", "go back to an older version"),
                      ("medu -v, --version", "version"),
                      ("medu -h, --help", "this help"),
                      ("medu commands", "every command and what it does"),
                      ("-q", "hide the banner, e.g. medu -q translate file.mdt")]:
        lines.append(f"  {c(cmd.ljust(25))} {what}")
    lines += ["",
              h("Sentence pattern"),
              "  who + [kə̀ not | fə̀ past | àʼ will | nɛ̌n -ing | nùm always] + verb + [thing] + [ki ?]",
              "  mə zi = I slept · mə kə̀ jʉ = I did not eat · a yən mbʉ ki = Did he/she see the dog?", "",
              h("Words to start with"),
              "  mə I · a he/she · bo they · zi sleep · jʉ eat · nu drink · yən see · fɑ give",
              "  mbʉ dog · bùsi cat · ntsə water · mɛn child · mɛ̀nnzwi woman", "",
              h("No special letters on your keyboard?"),
              "  Type plain letters (me nen zi), or shortcuts: e* ə · e+ ɛ · u* ʉ · a* ɑ · o+ ɔ · n* ŋ", "",
              h("Help and contact"),
              f"  Guide and examples: {REPO}",
              f"  Report a problem:   {REPO}/issues",
              f"  {__company__} · {__authors__}"]
    return "\n".join(lines)


def clear_screen() -> None:
    """cls / clear inside the prompt."""
    if os.name == "nt" and not os.environ.get("TERM", "").startswith("xterm"):
        os.system("cls")
    else:
        print("\033[2J\033[3J\033[H", end="", flush=True)


def header(language: str, command: str) -> str:
    """One-line header for `medu run` / `medu translate`."""
    name = LANGUAGE_NAMES.get(language, language.title())
    return (paint("Medu", INDIGO, BOLD) + paint(f" v{__version__}", DIM)
            + paint(f" · {command} · {name}", DIM))


def section(title: str) -> str:
    """── English version ──────────"""
    return paint(f"── {title} " + "─" * max(4, 34 - len(title)), DIM)


def result(text: str) -> str:
    """The answer the user is waiting for: program output or English."""
    return paint(text, GREEN, BOLD)


def label(name: str) -> str:
    """Fixed-width tag in front of a line: 'Medumba ', 'English '."""
    return paint(f"{name:<8}", OCHRE, BOLD)


def note(text: str) -> str:
    """Extra information, e.g. "(read as: mə nɛ̌n zi)"."""
    return paint(f"  {text}", DIM)


def ms(seconds: float) -> str:
    """0.0042 -> '4.2 ms', 1.5 -> '1.50 s'."""
    return f"{seconds * 1000:.1f} ms" if seconds < 1 else f"{seconds:.2f} s"


def timing(text: str) -> str:
    """Spring Boot-style timing line:  ▸ Translated 13 sentences in 4.2 ms"""
    return paint("▸ ", GREEN) + paint(text, DIM)


def prompt() -> str:
    return paint("medu", INDIGO, BOLD) + paint("> ", OCHRE, BOLD)


def error(err: MeduError, filename: str = "<input>", source: str = "") -> str:
    """A MeduError, coloured when the terminal allows it."""
    return err.format(filename, source, color=use_color())


# ---------------------------------------------------------------------------
# Preview:  python -m medu.ui
# ---------------------------------------------------------------------------

def _preview() -> None:
    setup()
    print(banner("medumba"))
    print(prompt() + "me nen zi")
    print(result("I am sleeping."))
    print(note("(read as: mə nɛ̌n zi)"))
    print()
    print(header("medumba", "run") + "\n")
    print(section("English version"))
    print('lɛn = "Emperor"\nprint(lɛn)\n')
    print(section("Output"))
    print(result("Emperor") + "\n")
    err = MeduError("E101", "unknown word 'zii'", 1, 8,
                    hint="did you mean 'zi' (sleep)?")
    print(error(err, "story.mdt", "mə nɛ̌n zii."))


if __name__ == "__main__":
    _preview()
