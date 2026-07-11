"""End-to-end OCR pipeline: image -> (preprocess) -> backend -> structured result.

The pipeline is intentionally thin. Its jobs are:

1. Optional preprocessing (deskew + binarize) to help weak recognizers.
2. Delegating recognition to a pluggable :class:`OcrBackend`.
3. Producing both a plain-text rendering and a JSON document with per-line boxes.

This mirrors the plan's "text detector -> recognizer" architecture: for
line-only recognizers (Hezar) a detector should run first, while full-page
backends (Tesseract, PaddleOCR) do their own layout analysis internally.
"""

from __future__ import annotations

import json
from typing import Any, Optional

from .base import OcrBackend, OcrResult
from ._imageio import load_pil

_BACKENDS = {}


def _register_default_backends():
    from .tesseract_backend import TesseractBackend
    from .hezar_backend import HezarBackend
    from .paddle_backend import PaddleBackend

    _BACKENDS.update(
        {
            "tesseract": TesseractBackend,
            "hezar": HezarBackend,
            "paddleocr": PaddleBackend,
        }
    )


def get_backend(name: str, **kwargs) -> OcrBackend:
    """Instantiate a backend by name (``tesseract``, ``hezar``, ``paddleocr``)."""
    if not _BACKENDS:
        _register_default_backends()
    if name not in _BACKENDS:
        raise KeyError(f"Unknown backend '{name}'. Available: {sorted(_BACKENDS)}")
    return _BACKENDS[name](**kwargs)


def available_backends() -> dict:
    """Map backend name -> whether its dependencies are installed."""
    if not _BACKENDS:
        _register_default_backends()
    out = {}
    for name, cls in _BACKENDS.items():
        try:
            out[name] = cls().is_available()
        except Exception:
            out[name] = False
    return out


def deskew_and_binarize(image: Any):
    """Best-effort preprocessing using OpenCV; returns a PIL image.

    Falls back to the input unchanged if OpenCV is unavailable.
    """
    img = load_pil(image)
    try:
        import cv2
        import numpy as np
    except Exception:
        return img

    arr = np.array(img.convert("L"))
    # Otsu binarization.
    _, bint = cv2.threshold(arr, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Estimate skew from the coordinates of dark pixels.
    coords = np.column_stack(np.where(bint < 128))
    if coords.size > 0:
        angle = cv2.minAreaRect(coords[:, ::-1].astype("float32"))[-1]
        if angle < -45:
            angle = 90 + angle
        if abs(angle) > 0.5:
            (h, w) = bint.shape
            m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
            bint = cv2.warpAffine(
                bint, m, (w, h), flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REPLICATE,
            )
    from PIL import Image

    return Image.fromarray(bint).convert("RGB")


class OcrPipeline:
    def __init__(self, backend: OcrBackend, preprocess: bool = False):
        self.backend = backend
        self.preprocess = preprocess

    def run(self, image: Any) -> OcrResult:
        img = load_pil(image)
        if self.preprocess:
            img = deskew_and_binarize(img)
        return self.backend.recognize(img)

    def run_to_json(self, image: Any, indent: int = 2) -> str:
        result = self.run(image)
        return json.dumps(result.to_dict(), ensure_ascii=False, indent=indent)
