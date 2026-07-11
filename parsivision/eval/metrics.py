"""Character/word error-rate metrics (pure Python, no dependencies).

CER and WER are the standard OCR quality metrics. Both are edit distance divided
by reference length. We normalize with :mod:`parsivision.normalize` before
scoring so that Arabic/Persian glyph variants and digit sets do not count as
errors -- otherwise a "correct" transcription would be penalized just for using
Persian yeh vs. Arabic yeh.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Sequence

from ..normalize import normalize


def levenshtein(a: Sequence, b: Sequence) -> int:
    """Edit distance between two sequences (list of chars or tokens)."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la

    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        ai = a[i - 1]
        for j in range(1, lb + 1):
            cost = 0 if ai == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[lb]


def _prep(text: str, do_normalize: bool) -> str:
    return normalize(text) if do_normalize else text


def cer(reference: str, hypothesis: str, do_normalize: bool = True) -> float:
    """Character error rate: edit distance over characters / reference length."""
    ref = _prep(reference, do_normalize)
    hyp = _prep(hypothesis, do_normalize)
    if len(ref) == 0:
        return 0.0 if len(hyp) == 0 else 1.0
    return levenshtein(list(ref), list(hyp)) / len(ref)


def wer(reference: str, hypothesis: str, do_normalize: bool = True) -> float:
    """Word error rate: edit distance over whitespace tokens / reference words."""
    ref = _prep(reference, do_normalize).split()
    hyp = _prep(hypothesis, do_normalize).split()
    if len(ref) == 0:
        return 0.0 if len(hyp) == 0 else 1.0
    return levenshtein(ref, hyp) / len(ref)


@dataclass
class Aggregate:
    """Corpus-level aggregate error rates (micro-averaged)."""

    n: int
    cer: float
    wer: float
    ref_chars: int
    ref_words: int


def aggregate(pairs: Iterable[tuple], do_normalize: bool = True) -> Aggregate:
    """Micro-average CER/WER over (reference, hypothesis) pairs.

    Micro-averaging (summing edits and lengths across the corpus) is the standard
    reporting method and avoids over-weighting very short lines.
    """
    total_char_edits = 0
    total_chars = 0
    total_word_edits = 0
    total_words = 0
    n = 0
    for reference, hypothesis in pairs:
        n += 1
        ref_c = _prep(reference, do_normalize)
        hyp_c = _prep(hypothesis, do_normalize)
        total_char_edits += levenshtein(list(ref_c), list(hyp_c))
        total_chars += max(len(ref_c), 1) if ref_c else 0

        ref_w = ref_c.split()
        hyp_w = hyp_c.split()
        total_word_edits += levenshtein(ref_w, hyp_w)
        total_words += len(ref_w)

    return Aggregate(
        n=n,
        cer=total_char_edits / total_chars if total_chars else 0.0,
        wer=total_word_edits / total_words if total_words else 0.0,
        ref_chars=total_chars,
        ref_words=total_words,
    )
