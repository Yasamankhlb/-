"""Prepare public Persian OCR datasets into the common ``labels.jsonl`` format.

The registry below records the datasets surveyed for the project, together with
their license/usage constraints (see ``docs/dataset_licensing_review.md`` for the
full analysis). The loaders convert the two most useful *printed* corpora into
the harness manifest format:

- ``load_hf_ocr_dataset``: any Hugging Face image->text dataset (Garshasp,
  Persian_Pixel, IDPL-PFOD2 mirrors) that exposes an image column and a text
  column.
- ``load_arshasb``: the page-level Arshasb layout, which ships full-text and
  per-line coordinate files alongside each page image.

Both require the source data to be present locally (or reachable by the
``datasets`` library); nothing here downloads gated/commercial data implicitly.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass
class DatasetMeta:
    name: str
    kind: str          # "printed" | "handwritten"
    level: str         # "digit" | "word" | "line" | "page"
    size: str
    license: str
    commercial_ok: str  # "yes" | "no" | "restricted" | "unknown"
    url: str
    notes: str = ""


# Curated registry from the project's landscape research.
DATASETS: Dict[str, DatasetMeta] = {
    "garshasp": DatasetMeta(
        name="Persian-OCR-Garshasp",
        kind="printed",
        level="line",
        size="~2.6M image-text pairs",
        license="see HF card (verify before commercial use)",
        commercial_ok="restricted",
        url="https://huggingface.co/datasets/AliShafiee2003/persian-ocr-garshasp-70c",
        notes="Largest public printed Persian OCR corpus; many degradation splits.",
    ),
    "persian_pixel": DatasetMeta(
        name="Persian_Pixel",
        kind="printed",
        level="line/paragraph/page",
        size="343,246 rows",
        license="CC BY-ND 4.0",
        commercial_ok="restricted",
        url="https://huggingface.co/datasets/Omarrran/Persian_Pixel",
        notes="ND = no derivatives; a fine-tuned model may be a derivative. Check.",
    ),
    "idpl_pfod2": DatasetMeta(
        name="IDPL-PFOD2",
        kind="printed",
        level="line",
        size="~2.0M images",
        license="academic (see paper)",
        commercial_ok="unknown",
        url="https://github.com/ftmasadi/IDPL-PFOD2",
        notes="Synthetic printed Farsi lines; hosted on Google Drive.",
    ),
    "idpl_pfod": DatasetMeta(
        name="IDPL-PFOD",
        kind="printed",
        level="line",
        size="30,138 images",
        license="academic (see repo)",
        commercial_ok="unknown",
        url="https://github.com/FtmsdtHosseini/IDPL-PFOD",
        notes="Predecessor of IDPL-PFOD2.",
    ),
    "shotor": DatasetMeta(
        name="Shotor",
        kind="printed",
        level="word",
        size="120,000 images",
        license="free (see repo)",
        commercial_ok="unknown",
        url="https://github.com/amirabbasasadi/Shotor",
        notes="Word-level; needs augmentation for robustness.",
    ),
    "arshasb": DatasetMeta(
        name="Arshasb",
        kind="printed",
        level="page",
        size="33,000 pages (7,000 free)",
        license="7k free / 33k on request (not free)",
        commercial_ok="restricted",
        url="https://github.com/persiandataset/Arshasb",
        notes="Per-word and per-line coordinates + full text per page.",
    ),
    "hoda": DatasetMeta(
        name="Hoda",
        kind="handwritten",
        level="digit",
        size="~102,353 samples",
        license="research-only; commercial needs permission",
        commercial_ok="no",
        url="http://farsiocr.ir/",
        notes="Digits only; the classic Persian handwriting benchmark.",
    ),
    "khayyam": DatasetMeta(
        name="Khayyam",
        kind="handwritten",
        level="word/letter/digit",
        size="44k words, 60k letters, 6k digits",
        license="research/academic only (password-gated)",
        commercial_ok="no",
        url="https://github.com/pouryajafarzadeh/Khayyam-Offline-Persian-Handwriting-Dataset",
        notes="Rare word-level handwriting; contact authors for file password.",
    ),
    "phtd": DatasetMeta(
        name="PHTD (line-level, cleaned)",
        kind="handwritten",
        level="line",
        size="140 pages / ~1,788 lines",
        license="research (derived from PHTD)",
        commercial_ok="no",
        url="https://huggingface.co/datasets/sana-ngu/PHTD",
        notes="Small; good for transfer/eval, not for training from scratch.",
    ),
}


def dataset_info(name: Optional[str] = None):
    """Return metadata for one dataset or the whole registry."""
    if name is None:
        return DATASETS
    key = name.lower()
    if key not in DATASETS:
        raise KeyError(f"Unknown dataset '{name}'. Known: {sorted(DATASETS)}")
    return DATASETS[key]


def to_manifest(pairs: Iterable[Tuple[str, str]], out_dir: str) -> str:
    """Write (image_relpath, text) pairs to ``labels.jsonl`` under ``out_dir``."""
    os.makedirs(out_dir, exist_ok=True)
    manifest_path = os.path.join(out_dir, "labels.jsonl")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        for image_rel, text in pairs:
            fh.write(json.dumps({"image": image_rel, "text": text}, ensure_ascii=False) + "\n")
    return manifest_path


def load_hf_ocr_dataset(
    repo_id: str,
    out_dir: str,
    split: str = "train",
    image_col: str = "image",
    text_col: str = "text",
    limit: Optional[int] = None,
    streaming: bool = True,
) -> str:
    """Materialize a Hugging Face image->text dataset into a harness manifest.

    Saves images under ``out_dir/images`` and writes ``labels.jsonl``. Requires
    the ``datasets`` (and ``Pillow``) libraries; raises a clear error otherwise.
    """
    try:
        from datasets import load_dataset
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(
            "The 'datasets' library is required for load_hf_ocr_dataset. "
            "Install it with `pip install datasets`."
        ) from exc

    img_dir = os.path.join(out_dir, "images")
    os.makedirs(img_dir, exist_ok=True)
    manifest_path = os.path.join(out_dir, "labels.jsonl")

    ds = load_dataset(repo_id, split=split, streaming=streaming)

    n = 0
    with open(manifest_path, "w", encoding="utf-8") as fh:
        for row in ds:
            image = row.get(image_col)
            text = row.get(text_col)
            if image is None or text is None:
                continue
            rel = os.path.join("images", f"item_{n:07d}.png")
            # HF image feature yields a PIL image; save it.
            image.save(os.path.join(out_dir, rel))
            fh.write(json.dumps({"image": rel, "text": text}, ensure_ascii=False) + "\n")
            n += 1
            if limit and n >= limit:
                break
    return manifest_path


def load_arshasb(root: str, out_dir: str, level: str = "page") -> str:
    """Convert an extracted Arshasb directory into a harness manifest.

    Arshasb stores each page in a subfolder ``NNNNN`` containing
    ``page_NNNNN.png`` and ``fulltext_NNNNN.txt``. We reference the page image
    and its full text (``level='page'``). Line-level extraction would use the
    ``line_NNNNN.xlsx`` coordinate file (left as a follow-up).
    """
    if level != "page":
        raise NotImplementedError("Only level='page' is implemented for Arshasb.")

    os.makedirs(out_dir, exist_ok=True)
    manifest_path = os.path.join(out_dir, "labels.jsonl")

    pairs: List[Tuple[str, str]] = []
    for entry in sorted(os.listdir(root)):
        sub = os.path.join(root, entry)
        if not os.path.isdir(sub):
            continue
        page_img = os.path.join(sub, f"page_{entry}.png")
        fulltext = os.path.join(sub, f"fulltext_{entry}.txt")
        if os.path.isfile(page_img) and os.path.isfile(fulltext):
            with open(fulltext, "r", encoding="utf-8") as fh:
                text = fh.read().strip()
            pairs.append((os.path.abspath(page_img), text))

    with open(manifest_path, "w", encoding="utf-8") as fh:
        for image, text in pairs:
            fh.write(json.dumps({"image": image, "text": text}, ensure_ascii=False) + "\n")
    return manifest_path
