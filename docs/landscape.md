# Persian OCR & Document-Data Extraction — Landscape

Summary of the research that motivates this project. Sources are the public
repos/model cards/benchmarks surveyed in mid-2026.

## 1. Open, fine-tunable models

| Model | Type | Notes |
|---|---|---|
| `hezarai/trocr-base-fa-v2` | CNN+Transformer | ~96% seq. acc. on synthetic print; line/word level. |
| `hezarai/crnn-base-fa-v2` | CNN+LSTM (CTC) | light, scanned docs; weak on digits. |
| `mohajesmaeili/Qwen3-VL-2B-Persian-Arabic-Ocr-v1.0` | VLM (2B) | 56k real + 100k synth lines; single-line only. |
| `oddadmix/Khanandeh-0.1-Persian-OCR-2B-Instruct` | VLM (2B) | Qwen2-VL fine-tune. |
| QARI-OCR / AIN-7B (Arabic) | VLM | transferable to Persian; QARI ~6% CER on printed Arabic. |
| GLM-OCR, PaddleOCR-VL, Deepseek-OCR, dots.ocr | compact doc VLMs | <1B, top OmniDocBench, self-hostable on one GPU. |

Hezar (`github.com/hezarai/hezar`, Apache-2.0) is the main Persian AI library and
the natural starting point for a printed-text recognizer.

## 2. Datasets

**Printed (usable for training):**
- Persian-OCR-Garshasp (~2.6M pairs) — largest public printed corpus.
- IDPL-PFOD2 (~2M lines), IDPL-PFOD (30k), Shotor (120k words).
- Arshasb (33k pages; 7k free) — word/line coordinates + full text.
- Persian_Pixel (343k) — line/paragraph/page, but CC BY-ND.

**Handwritten (the gap):**
- Hoda (~102k) — digits only, research-only.
- Khayyam (44k words/60k letters) — password-gated, research-only.
- PHTD line-level (140 pages) — tiny; good for transfer/eval only.
- POH-Db — online handwriting (InkML).

There is **no large, commercially usable, line/page-level handwritten Persian
dataset**. That is the core opportunity (see `handwriting_dataset_plan.md`).

## 3. Generic engines
- Tesseract `fas`: official but weak; `ara` sometimes better for Persian.
- EasyOCR / PaddleOCR: Arabic-script family; digit/RTL decode caveats.
- Benchmarks (KITAB-Bench, GlotOCR): classical engines misread ~half of
  Arabic-script chars; VLMs beat them by ~60% relative on CER.

## 4. Competitors
- Domestic: Alefba/Roshan (mature API, JSON+coords, tables, searchable PDF),
  iranOCR, Matnyaar, persianocr.com.
- Foreign: Mistral OCR (via AvalAI), Gemini/GPT VLMs, Google Docs/Lens.

## 5. Market
Iran IDP / document-management / e-invoicing all growing; e-invoicing ~USD 60M
(2025) → ~USD 230M (2034), ~15% CAGR. BFSI is the largest IDP consumer (~33%).
Data-sovereignty concerns favor on-prem/self-hosted solutions.

## 6. Where this project plays
1. Structured extraction (invoice/e-invoice/KYC → JSON), not just raw text.
2. Handwritten Persian (build the missing dataset + model).
3. Self-hosted compact models for regulated buyers.
