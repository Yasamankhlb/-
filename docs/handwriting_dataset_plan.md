# Persian Handwriting Dataset — Build & Model Plan

This is the "moat" from the startup plan: a large, **commercially usable**,
**line/page-level** handwritten Persian corpus does not exist publicly, so
building one is both the hardest part and the strongest defensibility.

## 1. Why the gap exists

| Dataset | Level | Size | Commercial use |
|---|---|---|---|
| Hoda | digits | ~102k | research-only (permission for commercial) |
| Khayyam | word/letter/digit | 44k words | research/academic, password-gated |
| PHTD (cleaned) | line | 140 pages / ~1.8k lines | research |
| POH-Db | online (InkML) | small | AGPL-3.0 (source), online strokes |

Existing data is digit- or word-level, tiny at line level, and mostly
research-only. None supports training a production line/page recognizer for
commercial use.

## 2. Target dataset spec

- **Unit:** text lines and full pages (with per-line polygons + transcription).
- **Volume (v1):** 50k–100k labeled line images from 500+ writers; scale to
  300k+ over time.
- **Domains (priority order, driven by buyers):**
  1. Financial: cheques (مبلغ به حروف و عدد), deposit/withdrawal slips, forms.
  2. Government/admin: registration forms, applications, ledgers.
  3. Education/general: dictations, notes (for breadth/robustness).
- **Diversity:** age, gender, region, pen type, paper, scan vs. phone capture,
  clean/degraded.
- **Labels:** logical-order Unicode transcription (NFC), line polygons, writer
  id (for leakage-free splits), capture metadata.

## 3. Collection strategy

1. **Crowd collection app** (like FarsiHandwriting.ir): show prompts sampled
   from a balanced corpus (Bijankhan/Wikipedia) with normal word-count
   distribution and good tri-gram coverage; capture forms; consented for
   commercial use.
2. **Partnership data:** banks/insurers/registries have huge legacy handwritten
   archives. Offer a digitization pilot in exchange for a de-identified,
   licensable training slice (with DPA/consent).
3. **Field capture:** paid writers fill designed forms covering the target
   charset (letters, joined forms, Persian digits, math/finance symbols,
   punctuation) and finance phrases.

Always record explicit **commercial-use consent** and keep PII handling
compliant; de-identify before training.

## 4. Bridging scarcity while data is collected

- **Synthetic pretraining:** render handwriting-style fonts + elastic/affine
  distortions (extend `parsivision.synth`) to warm up the recognizer.
- **Cross-lingual transfer (proven in 2026 literature):** pretrain on larger
  Arabic-script handwriting (KHATT Arabic, Urdu NUST-UHWR/UNHD) then fine-tune
  on Persian; reported joint-training CER improvements on PHTD and Urdu.
- **Semi-supervised:** self-training/pseudo-labeling on unlabeled scanned
  archives, human-verify the high-confidence slice.

## 5. Modeling

- **Recognizer:** start with a CRNN+CTC (fast, cheap) baseline for line images;
  move to a TrOCR-style encoder-decoder or a compact VLM (Qwen-VL-2B / PaddleOCR-VL
  fine-tune) for higher accuracy and better layout handling.
- **Detector:** DBNet/PP-OCR detection to segment lines before recognition.
- **Line extraction from pages:** reuse the PHTD "cleaned line-level" recipe
  (mask → min bounding box → padded crop) and enforce **leakage-free,
  writer/page-disjoint** train/val/test splits.

## 6. Evaluation

- Metrics: CER/WER (micro-averaged) via `parsivision.eval`, normalized.
- Build an internal handwriting benchmark per domain (cheques, forms, notes).
- Track a public-comparison slice on PHTD test for external credibility.

## 7. Milestones (technical, not calendar)

1. Synthetic handwriting-style pretraining + CRNN baseline on PHTD (transfer).
2. Crowd/partnership pipeline live; first 10k consented labeled lines.
3. Fine-tune recognizer; hit a target CER on the internal cheque/form benchmark.
4. Scale to 50k–100k lines; add detector + page-level pipeline.
5. On-prem packaging for a design-partner bank/insurer.

## 8. Risks

- Consent/licensing for archive partnerships (mitigate with DPA + de-id).
- Label quality/consistency (double-labeling + adjudication on a sample).
- Writer imbalance / leakage (writer-disjoint splits, coverage tracking).
