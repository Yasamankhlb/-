"""PaddleOCR backend (optional).

PaddleOCR provides its own detector + recognizer with Arabic-script support
(``lang='arabic'`` also covers Persian glyphs). It is a good candidate for the
"self-hosted, full-page" backend once GPU is available. Import is lazy.

Known caveat (documented in the research): PaddleOCR's LTR reversal handling can
mirror multi-digit numbers adjacent to Arabic text; normalize digits downstream
and prefer Western digits during evaluation.
"""

from __future__ import annotations

from typing import Any, List

from .base import Box, Line, OcrBackend, OcrResult
from ._imageio import load_pil


class PaddleBackend(OcrBackend):
    name = "paddleocr"

    def __init__(self, lang: str = "arabic"):
        self.lang = lang
        self._ocr = None

    def is_available(self) -> bool:
        try:
            import paddleocr  # noqa: F401
        except Exception:
            return False
        return True

    def _ensure(self):
        if self._ocr is None:
            from paddleocr import PaddleOCR

            self._ocr = PaddleOCR(use_angle_cls=True, lang=self.lang, show_log=False)
        return self._ocr

    def recognize(self, image: Any) -> OcrResult:
        import numpy as np

        ocr = self._ensure()
        img = load_pil(image)
        arr = np.array(img)
        result = ocr.ocr(arr, cls=True)

        lines: List[Line] = []
        # result is [[ [poly, (text, conf)], ... ]] for a single image
        page = result[0] if result else []
        for item in page or []:
            poly, (text, conf) = item[0], item[1]
            xs = [p[0] for p in poly]
            ys = [p[1] for p in poly]
            box = Box(int(min(xs)), int(min(ys)), int(max(xs) - min(xs)), int(max(ys) - min(ys)))
            lines.append(Line(text=text, box=box, confidence=float(conf)))

        lines.sort(key=lambda ln: ln.box.y)
        full_text = "\n".join(ln.text for ln in lines)
        return OcrResult(
            text=full_text,
            lines=lines,
            width=img.width,
            height=img.height,
            backend=f"{self.name}:{self.lang}",
        )
