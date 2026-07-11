"""Core data structures and the ``OcrBackend`` interface.

All backends (Tesseract today; Hezar, PaddleOCR, or a self-hosted VLM later)
return the same :class:`OcrResult`, so the pipeline, evaluation harness, and
structured-extraction layer are backend-agnostic. This is the seam that lets the
product start on a Tesseract baseline and swap in a fine-tuned model without
touching the rest of the stack.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Box:
    """An axis-aligned bounding box in pixel coordinates (top-left origin)."""

    x: int
    y: int
    w: int
    h: int

    @property
    def x2(self) -> int:
        return self.x + self.w

    @property
    def y2(self) -> int:
        return self.y + self.h

    def as_xyxy(self) -> List[int]:
        return [self.x, self.y, self.x2, self.y2]


@dataclass
class Line:
    """A recognized text line with its box and (optional) per-word boxes."""

    text: str
    box: Box
    confidence: float = -1.0
    words: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class OcrResult:
    """The output of a full-page recognition pass."""

    text: str
    lines: List[Line] = field(default_factory=list)
    width: int = 0
    height: int = 0
    backend: str = ""
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "backend": self.backend,
            "width": self.width,
            "height": self.height,
            "text": self.text,
            "lines": [
                {
                    "text": ln.text,
                    "confidence": ln.confidence,
                    "box": ln.box.as_xyxy(),
                    "words": ln.words,
                }
                for ln in self.lines
            ],
            "meta": self.meta,
        }


class OcrBackend:
    """Abstract OCR backend. Subclasses implement :meth:`recognize`."""

    name: str = "base"

    def is_available(self) -> bool:  # pragma: no cover - trivial
        """Return True if the backend's dependencies are installed/usable."""
        return True

    def recognize(self, image) -> OcrResult:  # noqa: ANN001 - image is PIL/np
        """Run OCR on a single image and return an :class:`OcrResult`.

        ``image`` may be a path (str), a PIL image, or a numpy array; concrete
        backends decide what they accept and should document it.
        """
        raise NotImplementedError
