"""ParsiVision: a Persian OCR and structured document-data extraction toolkit.

The package provides:
- ``parsivision.normalize``: Persian/Arabic text normalization utilities.
- ``parsivision.synth``: an offline synthetic Persian text-line image generator.
- ``parsivision.ocr``: a pluggable OCR pipeline (detection + recognition backends).
- ``parsivision.eval``: CER/WER evaluation harness for comparing backends.
- ``parsivision.extract``: rule-based structured data extraction (e.g. invoices).
- ``parsivision.datasets``: loaders/prep helpers for public Persian OCR datasets.

The design goal is that every stage runs offline with a real Tesseract baseline,
while heavier model backends (Hezar, PaddleOCR, VLMs) plug in through the same
``OcrBackend`` interface.
"""

__version__ = "0.1.0"

__all__ = ["__version__"]
