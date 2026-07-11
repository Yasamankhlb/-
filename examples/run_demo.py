"""End-to-end demo: generate -> OCR -> evaluate -> extract.

Run from the repo root:  python examples/run_demo.py
"""

from __future__ import annotations

import os
import tempfile

from parsivision.synth import SynthGenerator, SynthConfig
from parsivision.ocr import get_backend, OcrPipeline
from parsivision.eval import EvalHarness
from parsivision.extract import extract_invoice
from parsivision.normalize import normalize


def main():
    work = tempfile.mkdtemp(prefix="parsivision_demo_")
    print(f"Working dir: {work}\n")

    # 1) Generate a small synthetic dataset.
    gen = SynthGenerator(SynthConfig(seed=42))
    manifest = gen.generate(work, count=20)
    print(f"[1] Generated 20 synthetic lines with {len(gen.fonts)} fonts.")

    backend = get_backend("tesseract", lang="fas")
    if not backend.is_available():
        print("Tesseract not available; install tesseract-ocr + fas to run OCR.")
        return

    # 2) OCR one image.
    pipe = OcrPipeline(backend)
    first_img = os.path.join(work, "images", "line_000000.png")
    print("\n[2] OCR of first line:")
    print("   ", normalize(pipe.run(first_img).text))

    # 3) Benchmark on the whole set.
    print("\n[3] Benchmark (Tesseract fas):")
    report = EvalHarness(manifest).run(backend)
    print(f"    n={report.n}  CER={report.cer:.3f}  WER={report.wer:.3f}")

    # 4) Structured extraction from a sample invoice text.
    sample = os.path.join(os.path.dirname(__file__), "sample_invoice.txt")
    if os.path.isfile(sample):
        with open(sample, encoding="utf-8") as fh:
            inv = extract_invoice(fh.read())
        print("\n[4] Extracted invoice:")
        print(f"    number={inv.invoice_number} date={inv.invoice_date} "
              f"total={inv.total} {inv.currency} items={len(inv.items)} "
              f"confidence={inv.confidence}")


if __name__ == "__main__":
    main()
