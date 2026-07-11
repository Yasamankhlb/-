# ParsiVision — Persian OCR & Document Data Extraction (PoC)

A proof-of-concept toolkit for **Persian (Farsi) OCR and structured data
extraction** from images and PDFs, implementing the startup plan in
[`docs/plan.md`](docs/plan.md). It is built around one idea: start on a
reproducible **Tesseract baseline**, prove the pipeline end-to-end, and keep the
seams clean so a **fine-tuned Persian model** (Hezar TrOCR/CRNN, PaddleOCR, or a
self-hosted VLM) can be swapped in without rewriting the stack.

The market research behind these choices (open models, datasets, competitors,
and the gaps this project targets) is summarized in
[`docs/landscape.md`](docs/landscape.md).

## Why this exists (the opportunity)

- "Image/PDF → plain text" for Persian is a crowded space (Alefba, iranOCR, ...).
- The **defensible gaps** are (1) **handwritten Persian** at line/page level, for
  which almost no commercially usable open dataset exists, and (2) **structured
  extraction** (invoice/e-invoice/KYC → JSON), not just raw text.
- Data sensitivity in BFSI/government drives demand for **self-hosted** models
  over foreign APIs.

## What's implemented

| Capability | Module | Status |
|---|---|---|
| Synthetic Persian line generator (fonts, backgrounds, degradation) | `parsivision.synth` | working, offline |
| Text normalization (yeh/kaf/digits/diacritics) | `parsivision.normalize` | working |
| OCR pipeline with pluggable backends | `parsivision.ocr` | Tesseract working; Hezar/Paddle stubs ready |
| RTL-correct line reconstruction (bidi) | `parsivision.ocr.tesseract_backend` | working |
| CER/WER evaluation harness | `parsivision.eval` | working |
| Structured invoice extraction → JSON | `parsivision.extract` | working (rule-based) |
| Public dataset registry + loaders | `parsivision.datasets` | working |
| Handwriting dataset build plan | `docs/handwriting_dataset_plan.md` | document |
| Dataset licensing review | `docs/dataset_licensing_review.md` | document |

## Install

```bash
# system dependency for the baseline backend
sudo apt-get install -y tesseract-ocr tesseract-ocr-fas tesseract-ocr-ara fonts-noto

pip install -e .          # core
pip install -e .[dev]     # + pytest
```

## Quickstart

```bash
# 1) generate a small synthetic Persian dataset
parsivision gen --out out/synth --count 200

# 2) OCR a single image (plain text, or JSON with per-line boxes)
parsivision ocr out/synth/images/line_000000.png --lang fas
parsivision ocr out/synth/images/line_000000.png --lang fas --json

# 3) benchmark the baseline (CER/WER, micro-averaged)
parsivision eval out/synth/labels.jsonl --backends tesseract --lang fas

# 4) extract structured invoice JSON (from an image or a text file)
parsivision extract --text examples/sample_invoice.txt

# 5) list known Persian OCR datasets + their license posture
parsivision datasets
```

See [`examples/run_demo.py`](examples/run_demo.py) for the same flow in Python.

## Architecture

```
image ──► [preprocess: deskew/binarize] ──► OcrBackend ──► OcrResult ──► extract ──► Invoice(JSON)
                                              │                │
                                    tesseract│hezar│paddle     └─► eval harness (CER/WER)
```

Every backend returns the same `OcrResult` (text + lines + boxes), so the
pipeline, evaluation, and extraction layers never depend on the concrete model.
This is the seam that lets the product move from a Tesseract baseline to a
fine-tuned Persian model. Details in [`docs/architecture.md`](docs/architecture.md).

## Baseline numbers

On degraded synthetic Persian lines, the Tesseract `fas` baseline lands around
**CER ~0.45 / WER ~0.70** — i.e. it misreads roughly half the characters. That is
the gap a fine-tuned model must close, and it is exactly why the plan treats
Tesseract as a starting line, not the product.

## Tests

```bash
pytest -q
```

Model-dependent tests skip automatically when Tesseract/fonts are absent.

## License

Apache-2.0 (code). Datasets referenced in `parsivision.datasets` have their own
licenses — review `docs/dataset_licensing_review.md` before any commercial use.
