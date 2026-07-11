# Architecture

## Data flow

```
                   ┌───────────────────────────────────────────┐
 image / PDF ─────►│ preprocess (optional): deskew + binarize    │
                   └───────────────────────────────────────────┘
                                   │
                                   ▼
                   ┌───────────────────────────────────────────┐
                   │ OcrBackend.recognize() -> OcrResult         │
                   │   tesseract | hezar | paddleocr | vlm(future)│
                   └───────────────────────────────────────────┘
                                   │  OcrResult(text, lines[Box], meta)
                     ┌─────────────┴──────────────┐
                     ▼                            ▼
        ┌────────────────────────┐   ┌───────────────────────────┐
        │ eval harness (CER/WER)  │   │ extract -> Invoice (JSON)  │
        └────────────────────────┘   └───────────────────────────┘
```

## Key design decisions

**1. One result type, many backends.** Every backend returns `OcrResult`
(`parsivision/ocr/base.py`): full text, a list of `Line`s each with a `Box` and
optional per-word boxes, plus metadata. The pipeline, evaluation harness, and
extraction layer only know about `OcrResult`, so swapping Tesseract for a
fine-tuned Hezar/Paddle/VLM model is a one-line change.

**2. RTL correctness lives in the backend.** Tesseract emits RTL lines in visual
order. `TesseractBackend` reconstructs each line right-to-left (descending x)
then applies the bidi algorithm (`python-bidi`) once to recover logical order.
This is why recognized word/character order matches the ground truth and the CER
reflects real recognition quality rather than ordering artifacts.

**3. Normalization is shared and aggressive for evaluation.**
`parsivision/normalize.py` folds Arabic↔Persian glyph variants (ي/ی, ك/ک), digit
sets (۰-۹ / ٠-٩ / 0-9), diacritics, and ZWNJ. Both CER/WER scoring and invoice
field matching use it, so a "correct" transcription is not penalized for using a
different-but-equivalent encoding.

**4. Line vs. full-page recognizers.** Full-page backends (Tesseract, PaddleOCR)
do their own layout analysis. Line/word recognizers (Hezar TrOCR/CRNN) need a
detector first; the pipeline is structured so a detector stage can feed line
crops to those backends.

**5. Rule-based extraction before ML extraction.** `parsivision/extract` uses
label anchors + regex + number normalization to produce a typed `Invoice`. It is
auditable, dependency-free, and a strong baseline; the same schema can later be
emitted by a fine-tuned key-value model or a VLM prompt.

## Module map

| Module | Responsibility |
|---|---|
| `parsivision/normalize.py` | Persian/Arabic text normalization |
| `parsivision/fonts.py` | font discovery (user dir or Noto fallback) |
| `parsivision/synth/` | offline synthetic line generator + corpus |
| `parsivision/ocr/` | backends + pipeline + image IO |
| `parsivision/eval/` | CER/WER metrics + comparison harness |
| `parsivision/extract/` | invoice schema + rule-based extractor |
| `parsivision/datasets/` | dataset registry + HF/Arshasb loaders |
| `parsivision/cli.py` | `gen` / `ocr` / `eval` / `extract` / `datasets` |
```
