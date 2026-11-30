"""
How many screen cells a text takes.

Owner: Charllson

Modern terminals draw a combining tone mark on top of its letter (no cell of
its own). The classic Windows console gives each mark a cell. measure() asks
the console by printing one and looking where the cursor ends up, so borders,
tables and the ^ of error messages line up in both.
"""

from __future__ import annotations

import os
import re
import sys
import unicodedata

_mark_cells = 0
_ANSI = re.compile(r"\033\[[0-9;]*m")


def set_mark_cells(cells: int) -> None:
    global _mark_cells
    _mark_cells = cells


def mark_cells() -> int:
    return _mark_cells


def width(text: str) -> int:
    """Cells on screen: colour codes take none, tone marks what was measured."""
    return sum(_mark_cells if unicodedata.category(ch) == "Mn" else 1
               for ch in _ANSI.sub("", str(text)))


def pad(text: str, cells: int) -> str:
    return text + " " * max(0, cells - width(text))


def caret_offset(line: str, col: int) -> int:
    """Cells before the visible column col (1-based; tone marks not counted)."""
    seen = 0
    for i, ch in enumerate(line):
        if unicodedata.category(ch) != "Mn":
            seen += 1
            if seen == col:
                return width(line[:i])
    return width(line) + max(0, col - 1 - seen)


def measure() -> None:
    """Classic console: find out whether a tone mark takes a cell."""
    set_mark_cells(0)
    if os.name != "nt" or not sys.stdout.isatty():
        return
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetStdHandle.restype = wintypes.HANDLE
        k.GetConsoleScreenBufferInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        handle = wintypes.HANDLE(k.GetStdHandle(-11))
        info = (ctypes.c_short * 11)()          # CONSOLE_SCREEN_BUFFER_INFO: [2] = cursor X

        def column() -> int | None:
            sys.stdout.flush()
            return info[2] if k.GetConsoleScreenBufferInfo(handle, info) else None

        if column() != 0:
            return                              # not at the start of a line: leave it alone
        sys.stdout.write("ə̀")
        end = column()
        sys.stdout.write("\r  \r")
        sys.stdout.flush()
        if end is not None:
            set_mark_cells(max(0, min(1, end - 1)))
    except (OSError, AttributeError, ValueError, UnicodeError):
        pass
