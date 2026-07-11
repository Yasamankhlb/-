"""Command-line interface for ParsiVision.

Subcommands:
  gen       Generate a synthetic Persian OCR dataset (images + labels.jsonl).
  ocr       Run OCR on an image; print text or JSON (with per-line boxes).
  eval      Benchmark one or more backends on a labeled manifest (CER/WER).
  extract   Extract structured invoice JSON from an image or a text file.
  datasets  List the known Persian OCR datasets and their licenses.
"""

from __future__ import annotations

import argparse
import json
import os
import sys


def _cmd_gen(args):
    from .synth import SynthGenerator, SynthConfig
    from .synth.corpus import Corpus

    corpus = Corpus.from_file(args.corpus) if args.corpus else None
    cfg = SynthConfig(font_dir=args.font_dir, seed=args.seed)
    gen = SynthGenerator(cfg, corpus=corpus)
    manifest = gen.generate(args.out, args.count)
    print(f"Generated {args.count} images using {len(gen.fonts)} fonts.")
    print(f"Manifest: {manifest}")


def _cmd_ocr(args):
    from .ocr import get_backend, OcrPipeline

    backend = get_backend(args.backend, lang=args.lang) if args.backend == "tesseract" else get_backend(args.backend)
    if not backend.is_available():
        print(f"Backend '{args.backend}' is not available in this environment.", file=sys.stderr)
        sys.exit(2)
    pipe = OcrPipeline(backend, preprocess=args.preprocess)
    if args.json:
        print(pipe.run_to_json(args.image))
    else:
        print(pipe.run(args.image).text)


def _cmd_eval(args):
    from .ocr import get_backend
    from .eval import EvalHarness

    harness = EvalHarness(args.manifest)
    backends = []
    for name in args.backends:
        backends.append(get_backend(name, lang=args.lang) if name == "tesseract" else get_backend(name))
    reports = harness.compare(backends, limit=args.limit, preprocess=args.preprocess)

    print(f"\nEvaluated on {args.manifest} (limit={args.limit})\n")
    print(f"{'backend':<28}{'n':>6}{'CER':>9}{'WER':>9}{'sec/it':>9}")
    print("-" * 61)
    for r in reports:
        s = r.summary()
        print(f"{s['backend']:<28}{s['n']:>6}{s['cer']:>9.3f}{s['wer']:>9.3f}{s['sec_per_item']:>9.3f}")

    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump([r.summary() for r in reports], fh, ensure_ascii=False, indent=2)
        print(f"\nSummary written to {args.report}")


def _cmd_extract(args):
    from .extract import extract_invoice

    if args.text:
        with open(args.text, "r", encoding="utf-8") as fh:
            text = fh.read()
    else:
        from .ocr import get_backend, OcrPipeline

        backend = get_backend("tesseract", lang=args.lang)
        if not backend.is_available():
            print("Tesseract not available; pass --text to extract from a text file.", file=sys.stderr)
            sys.exit(2)
        text = OcrPipeline(backend, preprocess=args.preprocess).run(args.image).text

    invoice = extract_invoice(text)
    print(json.dumps(invoice.to_dict(), ensure_ascii=False, indent=2))


def _cmd_datasets(args):
    from .datasets import dataset_info

    info = dataset_info()
    print(f"{'key':<16}{'kind':<12}{'level':<20}{'commercial':<12}{'size'}")
    print("-" * 80)
    for key, meta in info.items():
        print(f"{key:<16}{meta.kind:<12}{meta.level:<20}{meta.commercial_ok:<12}{meta.size}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="parsivision", description="Persian OCR & document data extraction toolkit")
    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser("gen", help="generate synthetic Persian OCR data")
    g.add_argument("--out", required=True, help="output directory")
    g.add_argument("--count", type=int, default=100)
    g.add_argument("--font-dir", default=None, help="directory with Persian .ttf fonts")
    g.add_argument("--corpus", default=None, help="optional text corpus file")
    g.add_argument("--seed", type=int, default=0)
    g.set_defaults(func=_cmd_gen)

    o = sub.add_parser("ocr", help="run OCR on an image")
    o.add_argument("image")
    o.add_argument("--backend", default="tesseract")
    o.add_argument("--lang", default="fas")
    o.add_argument("--json", action="store_true", help="emit JSON with per-line boxes")
    o.add_argument("--preprocess", action="store_true", help="deskew+binarize first")
    o.set_defaults(func=_cmd_ocr)

    e = sub.add_parser("eval", help="benchmark backends on a manifest")
    e.add_argument("manifest")
    e.add_argument("--backends", nargs="+", default=["tesseract"])
    e.add_argument("--lang", default="fas")
    e.add_argument("--limit", type=int, default=None)
    e.add_argument("--preprocess", action="store_true")
    e.add_argument("--report", default=None, help="write JSON summary to this path")
    e.set_defaults(func=_cmd_eval)

    x = sub.add_parser("extract", help="extract structured invoice JSON")
    x.add_argument("image", nargs="?", help="invoice image (omit if using --text)")
    x.add_argument("--text", default=None, help="read OCR text from a file instead")
    x.add_argument("--lang", default="fas")
    x.add_argument("--preprocess", action="store_true")
    x.set_defaults(func=_cmd_extract)

    d = sub.add_parser("datasets", help="list known Persian OCR datasets")
    d.set_defaults(func=_cmd_datasets)

    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
