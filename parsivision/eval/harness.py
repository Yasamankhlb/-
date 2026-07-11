"""Evaluation harness: run one or more backends over a labeled dataset.

Consumes a ``labels.jsonl`` manifest (as produced by the synthetic generator or
the dataset loaders) where each row is ``{"image": <relpath>, "text": <gt>}``.
Produces per-backend micro-averaged CER/WER plus optional per-item detail, so
the Tesseract baseline can be compared apples-to-apples against Hezar/Paddle/VLM
backends as they come online.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ..ocr.base import OcrBackend
from .metrics import aggregate, cer, wer


@dataclass
class EvalItem:
    image: str
    reference: str
    hypothesis: str
    cer: float
    wer: float


@dataclass
class BackendReport:
    backend: str
    n: int
    cer: float
    wer: float
    seconds: float
    items: List[EvalItem] = field(default_factory=list)

    def summary(self) -> Dict:
        return {
            "backend": self.backend,
            "n": self.n,
            "cer": round(self.cer, 4),
            "wer": round(self.wer, 4),
            "seconds": round(self.seconds, 2),
            "sec_per_item": round(self.seconds / self.n, 3) if self.n else 0.0,
        }


def load_manifest(manifest_path: str, limit: Optional[int] = None) -> List[dict]:
    rows = []
    with open(manifest_path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


class EvalHarness:
    def __init__(self, manifest_path: str, base_dir: Optional[str] = None):
        self.manifest_path = manifest_path
        self.base_dir = base_dir or os.path.dirname(os.path.abspath(manifest_path))

    def run(
        self,
        backend: OcrBackend,
        limit: Optional[int] = None,
        keep_items: bool = True,
        preprocess: bool = False,
    ) -> BackendReport:
        from ..ocr.pipeline import OcrPipeline

        rows = load_manifest(self.manifest_path, limit=limit)
        pipe = OcrPipeline(backend, preprocess=preprocess)

        items: List[EvalItem] = []
        pairs = []
        start = time.time()
        for row in rows:
            img_path = os.path.join(self.base_dir, row["image"])
            ref = row["text"]
            try:
                result = pipe.run(img_path)
                hyp = result.text
            except Exception as exc:  # a backend failure shouldn't abort the run
                hyp = ""
                if keep_items:
                    items.append(EvalItem(row["image"], ref, f"<error: {exc}>", 1.0, 1.0))
                pairs.append((ref, hyp))
                continue
            pairs.append((ref, hyp))
            if keep_items:
                items.append(
                    EvalItem(row["image"], ref, hyp, cer(ref, hyp), wer(ref, hyp))
                )
        elapsed = time.time() - start

        agg = aggregate(pairs)
        return BackendReport(
            backend=getattr(backend, "name", "unknown"),
            n=agg.n,
            cer=agg.cer,
            wer=agg.wer,
            seconds=elapsed,
            items=items,
        )

    def compare(
        self,
        backends: List[OcrBackend],
        limit: Optional[int] = None,
        preprocess: bool = False,
    ) -> List[BackendReport]:
        reports = []
        for be in backends:
            if not be.is_available():
                reports.append(
                    BackendReport(backend=f"{be.name} (unavailable)", n=0, cer=1.0, wer=1.0, seconds=0.0)
                )
                continue
            reports.append(self.run(be, limit=limit, preprocess=preprocess))
        return reports
