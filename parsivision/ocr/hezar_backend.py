"""Hezar OCR backend (optional, model-based).

`Hezar <https://github.com/hezarai/hezar>`_ is the main open-source Persian AI
library. Its ``trocr-base-fa-v2`` (CNN+Transformer, ~96% sequence accuracy on
synthetic print) and ``crnn-base-fa-v2`` models are strong printed-text
recognizers, but they operate on cropped text lines/words -- so this backend is
best used *after* a text detector, or on already-cropped line images.

We keep the import lazy so the package works on machines without torch/hezar.
"""

from __future__ import annotations

from typing import Any

from .base import Box, Line, OcrBackend, OcrResult
from ._imageio import load_pil


class HezarBackend(OcrBackend):
    name = "hezar"

    def __init__(self, model_id: str = "hezarai/trocr-base-fa-v2"):
        self.model_id = model_id
        self._model = None

    def is_available(self) -> bool:
        try:
            import hezar  # noqa: F401
        except Exception:
            return False
        return True

    def _ensure_model(self):
        if self._model is None:
            from hezar.models import Model

            self._model = Model.load(self.model_id)
        return self._model

    def recognize(self, image: Any) -> OcrResult:
        """Recognize a single (line/word) image. Returns one line.

        Hezar recognizers are not full-page: for documents, run a detector first
        and call this per line crop, then merge the results.
        """
        model = self._ensure_model()
        img = load_pil(image)
        preds = model.predict(img)
        # hezar returns a list of dicts or strings depending on version/model.
        if isinstance(preds, list):
            first = preds[0] if preds else ""
            text = first.get("text", "") if isinstance(first, dict) else str(first)
        elif isinstance(preds, dict):
            text = preds.get("text", "")
        else:
            text = str(preds)

        box = Box(0, 0, img.width, img.height)
        line = Line(text=text, box=box, confidence=-1.0)
        return OcrResult(
            text=text,
            lines=[line],
            width=img.width,
            height=img.height,
            backend=f"{self.name}:{self.model_id}",
        )
