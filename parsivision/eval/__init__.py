"""Evaluation metrics and harness for comparing OCR backends."""

from .metrics import cer, wer, levenshtein, aggregate
from .harness import EvalHarness, EvalItem, BackendReport

__all__ = [
    "cer",
    "wer",
    "levenshtein",
    "aggregate",
    "EvalHarness",
    "EvalItem",
    "BackendReport",
]
