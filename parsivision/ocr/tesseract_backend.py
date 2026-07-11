"""Tesseract OCR backend (the always-available baseline).

Tesseract's ``fas`` model is weak on real Persian, but it is a legitimate,
reproducible baseline that the evaluation harness can always run. In practice
``ara`` sometimes beats ``fas`` on Persian, so we default to ``fas+ara`` and let
the caller override. See ``docs/dataset_licensing_review.md`` and the plan for
why this is only a starting point, not the product.
"""

from __future__ import annotations

import shutil
from typing import Any, Dict, List

from .base import Box, Line, OcrBackend, OcrResult
from ._imageio import load_pil


class TesseractBackend(OcrBackend):
    name = "tesseract"

    def __init__(self, lang: str = "fas+ara", psm: int = 6, oem: int = 1, rtl: bool = True):
        # psm 6 = assume a single uniform block of text (good default for
        # Arabic-script documents); oem 1 = LSTM engine only.
        # rtl=True reorders each recognized line from visual to logical order
        # via the bidi algorithm (Tesseract emits RTL lines in visual order).
        self.lang = lang
        self.psm = psm
        self.oem = oem
        self.rtl = rtl

    def is_available(self) -> bool:
        if shutil.which("tesseract") is None:
            return False
        try:
            import pytesseract  # noqa: F401
        except Exception:
            return False
        return True

    def recognize(self, image: Any) -> OcrResult:
        import pytesseract
        from pytesseract import Output

        img = load_pil(image)
        config = f"--oem {self.oem} --psm {self.psm}"
        data = pytesseract.image_to_data(
            img, lang=self.lang, config=config, output_type=Output.DICT
        )

        lines = self._group_into_lines(data, rtl=self.rtl)
        full_text = "\n".join(ln.text for ln in lines if ln.text.strip())

        return OcrResult(
            text=full_text,
            lines=lines,
            width=img.width,
            height=img.height,
            backend=f"{self.name}:{self.lang}",
            meta={"psm": self.psm, "oem": self.oem},
        )

    @staticmethod
    def _reorder_rtl(text: str) -> str:
        """Convert a visually-ordered RTL line to logical order."""
        if not text:
            return text
        try:
            from bidi.algorithm import get_display

            return get_display(text)
        except Exception:
            return text

    @classmethod
    def _group_into_lines(cls, data: Dict[str, list], rtl: bool = True) -> List[Line]:
        """Group Tesseract word-level output into lines using its layout keys."""
        n = len(data["text"])
        buckets: Dict[tuple, List[int]] = {}
        order: List[tuple] = []
        for i in range(n):
            word = (data["text"][i] or "").strip()
            if not word:
                continue
            key = (
                data["block_num"][i],
                data["par_num"][i],
                data["line_num"][i],
            )
            if key not in buckets:
                buckets[key] = []
                order.append(key)
            buckets[key].append(i)

        lines: List[Line] = []
        for key in order:
            idxs = buckets[key]
            words_meta = []
            confs = []
            xs, ys, x2s, y2s = [], [], [], []
            for i in idxs:
                w = data["text"][i].strip()
                x, y, ww, hh = (
                    data["left"][i],
                    data["top"][i],
                    data["width"][i],
                    data["height"][i],
                )
                conf = float(data["conf"][i])
                confs.append(conf)
                xs.append(x)
                ys.append(y)
                x2s.append(x + ww)
                y2s.append(y + hh)
                words_meta.append({"text": w, "box": [x, y, x + ww, y + hh], "conf": conf})
            # Reconstruct the line as Tesseract's image_to_string would (words
            # ordered right-to-left, i.e. descending x), then apply the bidi
            # algorithm once to convert the visual string to logical order.
            words_meta.sort(key=lambda m: m["box"][0], reverse=True)
            visual_text = " ".join(m["text"] for m in words_meta)
            text = cls._reorder_rtl(visual_text) if rtl else visual_text
            box = Box(min(xs), min(ys), max(x2s) - min(xs), max(y2s) - min(ys))
            avg_conf = sum(confs) / len(confs) if confs else -1.0
            lines.append(Line(text=text, box=box, confidence=avg_conf, words=words_meta))
        return lines
