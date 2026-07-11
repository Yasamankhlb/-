"""Font discovery for the synthetic data generator.

We prefer real Persian fonts (Vazirmatn, Sahel, Nazanin, ...) when the caller
provides a directory, and otherwise fall back to the Noto Arabic-script fonts
that ship with most Linux images (Naskh, Kufi, Sans Arabic). Noto covers the
full Perso-Arabic block, so it renders Persian correctly even though it is not a
"native" Persian typeface.
"""

from __future__ import annotations

import glob
import os
from typing import List

# Common locations for Arabic-script fonts on Debian/Ubuntu images.
_SYSTEM_FONT_GLOBS = [
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-*.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-*.ttf",
    "/usr/share/fonts/truetype/noto/NotoKufiArabic-*.ttf",
    "/usr/share/fonts/**/*rabic*.ttf",
]


def discover_fonts(font_dir: str | None = None) -> List[str]:
    """Return a list of usable font file paths.

    Parameters
    ----------
    font_dir:
        Optional directory containing user-provided Persian ``.ttf``/``.otf``
        fonts. All fonts found there are used in addition to system fallbacks.
    """
    fonts: List[str] = []

    if font_dir and os.path.isdir(font_dir):
        for ext in ("*.ttf", "*.otf", "*.TTF", "*.OTF"):
            fonts.extend(glob.glob(os.path.join(font_dir, "**", ext), recursive=True))

    if not fonts:
        for pattern in _SYSTEM_FONT_GLOBS:
            fonts.extend(glob.glob(pattern, recursive=True))

    # De-duplicate while preserving order.
    seen = set()
    unique = []
    for f in fonts:
        if f not in seen and os.path.isfile(f):
            seen.add(f)
            unique.append(f)
    return unique


def require_fonts(font_dir: str | None = None) -> List[str]:
    """Like :func:`discover_fonts` but raises if nothing is found."""
    fonts = discover_fonts(font_dir)
    if not fonts:
        raise RuntimeError(
            "No Arabic-script fonts found. Install Noto fonts "
            "(e.g. `apt-get install fonts-noto`) or pass --font-dir with "
            "Persian .ttf files."
        )
    return fonts
