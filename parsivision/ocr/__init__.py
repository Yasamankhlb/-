"""Pluggable OCR backends and the end-to-end recognition pipeline."""

from .base import Box, Line, OcrBackend, OcrResult
from .pipeline import OcrPipeline, get_backend

__all__ = [
    "Box",
    "Line",
    "OcrResult",
    "OcrBackend",
    "OcrPipeline",
    "get_backend",
]
