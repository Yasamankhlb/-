# Dataset & Model Licensing Review

Purpose: flag commercial-use risk **before** any dataset/model is used in a
paid product. This is a practical engineering summary, **not legal advice** —
verify each source's current license/terms and get counsel before shipping.

The machine-readable version of this table lives in
`parsivision/datasets/loaders.py` (`DATASETS` registry) and is printable via
`parsivision datasets`.

## Datasets

| Dataset | Type | License / terms | Commercial? | Action before commercial use |
|---|---|---|---|---|
| Persian-OCR-Garshasp | printed lines (~2.6M) | per HF card | **restricted / verify** | Read the HF dataset card + source-text license (the underlying text corpora and fonts each carry terms). |
| Persian_Pixel | printed (343k) | **CC BY-ND 4.0** | **restricted** | ND = "no derivatives". A model trained on it may be argued a derivative; treat as unsafe for commercial training until clarified. Attribution required regardless. |
| IDPL-PFOD2 / IDPL-PFOD | printed lines | academic (paper) | **unknown** | Contact authors; cite the paper; confirm commercial permission. |
| Shotor | printed words (120k) | "free" (repo) | **unknown** | Check the fonts used (fontirani.ir / rastikerdar) — font EULAs can restrict redistribution of rendered images. |
| Arshasb | printed pages (7k free / 33k paid) | 7k free; 33k on request (not free) | **restricted** | Free 7k for eval/dev; license the 33k set commercially from the author. Verify the `Far_ketab` font terms. |
| Hoda | handwritten digits (~102k) | research-only; **commercial needs permission** | **no (without permission)** | Explicitly requires our permission for commercial use — request a commercial license. |
| Khayyam | handwritten words/letters | research/academic only; password-gated | **no** | Academic-only; not usable commercially. Useful only for internal research/benchmarking if permitted. |
| PHTD (cleaned, line-level) | handwritten lines (140 pages) | research (derived from PHTD) | **no** | Derived research dataset; use for transfer/eval only, cite original PHTD authors. |
| POH-Db | online handwriting (InkML) | **AGPL-3.0** (repo) | **copyleft caution** | AGPL affects code that incorporates it; data reuse terms unclear — verify. |
| SARD / QARI (Arabic) | synthetic Arabic | per HF cards (some CC-BY-SA source text) | **verify** | Useful for Arabic-script pretraining/transfer; check share-alike obligations. |

## Fonts (often overlooked)

Synthetic OCR data inherits the **font license**. Rendering text with a font and
distributing the images can be restricted by the font EULA.

- **Safe default:** OFL (SIL Open Font License) fonts — e.g. Google Noto Naskh /
  Kufi / Sans Arabic, Vazirmatn, Sahel, Amiri, Scheherazade. OFL permits
  embedding/derivative rendering; keep the license file with redistributions.
- **Verify:** commercial Persian foundries (many `fontirani.ir` fonts, `Far_*`
  families) may prohibit redistributing rendered output or bundling the font.
- This repo's generator defaults to **Noto (OFL)** and lets users add their own
  licensed fonts via `--font-dir`.

## Models

| Model / library | License | Commercial? |
|---|---|---|
| Hezar + `trocr-base-fa-v2`, `crnn-base-fa-v2` | Apache-2.0 | yes |
| Tesseract (+ fas/ara traineddata) | Apache-2.0 | yes |
| PaddleOCR | Apache-2.0 | yes (verify model weights) |
| Qwen2/Qwen3-VL fine-tunes (Khanandeh, mohajesmaeili) | inherit base (Qwen) + card | **verify** base license + fine-tune card |

## Recommendations

1. **Train the commercial model primarily on data we can license cleanly:**
   OFL-font synthetic data (Garshasp-style, generated in-house), Arshasb (paid
   commercial license), and our own collected/consented handwriting.
2. **Avoid ND-licensed data (Persian_Pixel) for training**; use only for
   non-derivative evaluation if attribution is honored.
3. **Do not use Hoda/Khayyam/PHTD in the commercial model** without explicit
   permission; keep them to internal research/benchmark use where allowed.
4. **Track provenance per training sample** (source + license) so the training
   set is auditable for enterprise/government procurement.
5. **Keep all font license files** with any released synthetic data.
