"""Persian/Arabic text normalization.

Normalization matters a lot for Persian OCR evaluation and downstream matching:
the same logical text can be encoded with Arabic vs. Persian variants of the same
glyph (ك/ک, ي/ی), different digit sets (Western / Arabic-Indic / Persian), and
optional diacritics. Comparing raw strings without normalization inflates the
character error rate and breaks field extraction.

This module is dependency-free so it can be reused by the evaluation harness and
the structured-extraction layer without pulling in heavy packages.
"""

from __future__ import annotations

import re
import unicodedata

# Characters that differ between the Arabic and Persian encodings of the "same"
# letter. We fold Arabic forms into their canonical Persian counterparts.
_CHAR_MAP = {
    "\u064a": "\u06cc",  # Arabic yeh -> Persian yeh
    "\u0649": "\u06cc",  # Alef maksura -> Persian yeh
    "\u0643": "\u06a9",  # Arabic kaf -> Persian keheh
    "\u0629": "\u0647",  # Teh marbuta -> heh (common OCR fold)
    "\u06c0": "\u0647",  # Heh with hamza above -> heh
    "\u0640": "",         # Tatweel / kashida -> removed
    "\u200c": " ",        # ZWNJ -> space for comparison purposes
    "\u200f": "",         # RTL mark
    "\u200e": "",         # LTR mark
    "\u064b": "",         # fathatan
    "\u064c": "",         # dammatan
    "\u064d": "",         # kasratan
    "\u064e": "",         # fatha
    "\u064f": "",         # damma
    "\u0650": "",         # kasra
    "\u0651": "",         # shadda
    "\u0652": "",         # sukun
    "\u0670": "",         # superscript alef
    "\u0623": "\u0627",  # alef with hamza above -> alef
    "\u0625": "\u0627",  # alef with hamza below -> alef
    "\u0622": "\u0627",  # alef madda -> alef
    "\u0624": "\u0648",  # waw with hamza -> waw
    "\u0626": "\u06cc",  # yeh with hamza -> yeh
}

# Digit folding. Keys are Arabic-Indic (U+0660..) and Persian (U+06F0..) digits,
# values are the Western digits used as the canonical form.
_DIGIT_MAP = {}
for i in range(10):
    _DIGIT_MAP[chr(0x0660 + i)] = str(i)  # Arabic-Indic
    _DIGIT_MAP[chr(0x06F0 + i)] = str(i)  # Extended Arabic-Indic (Persian)

# Persian punctuation that is frequently mapped to ASCII equivalents by OCR.
_PUNCT_MAP = {
    "\u060c": ",",   # Arabic comma
    "\u061b": ";",   # Arabic semicolon
    "\u061f": "?",   # Arabic question mark
    "\u066a": "%",   # Arabic percent
    "\u066b": ".",   # Arabic decimal separator
    "\u066c": ",",   # Arabic thousands separator
    "\u00ab": '"',
    "\u00bb": '"',
}

_TRANSLATION = str.maketrans({**_CHAR_MAP, **_DIGIT_MAP, **_PUNCT_MAP})

_WS_RE = re.compile(r"\s+")


def to_western_digits(text: str) -> str:
    """Convert Persian/Arabic-Indic digits to Western (ASCII) digits."""
    return text.translate(str.maketrans(_DIGIT_MAP))


def to_persian_digits(text: str) -> str:
    """Convert Western digits to Persian digits (useful for rendering output)."""
    table = {str(i): chr(0x06F0 + i) for i in range(10)}
    return text.translate(str.maketrans(table))


def normalize(
    text: str,
    *,
    fold_digits: bool = True,
    fold_punct: bool = True,
    strip_diacritics: bool = True,
    collapse_whitespace: bool = True,
) -> str:
    """Return a canonical form of Persian text for comparison/matching.

    The defaults are tuned for OCR evaluation (aggressive folding). Set the flags
    to ``False`` when you need to preserve information (e.g. displaying results).
    """
    if not text:
        return ""

    text = unicodedata.normalize("NFC", text)

    table = {}
    table.update(_CHAR_MAP)  # letter folds + always-drop marks
    if strip_diacritics is False:
        # Keep diacritics: rebuild table without the harakat entries.
        harakat = {
            "\u064b", "\u064c", "\u064d", "\u064e", "\u064f",
            "\u0650", "\u0651", "\u0652", "\u0670",
        }
        table = {k: v for k, v in table.items() if k not in harakat}
    if fold_digits:
        table.update(_DIGIT_MAP)
    if fold_punct:
        table.update(_PUNCT_MAP)

    text = text.translate(str.maketrans(table))

    if collapse_whitespace:
        text = _WS_RE.sub(" ", text).strip()

    return text
