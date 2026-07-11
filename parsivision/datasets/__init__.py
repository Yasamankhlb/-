"""Loaders/prep helpers for public Persian OCR datasets."""

from .loaders import (
    DATASETS,
    dataset_info,
    load_arshasb,
    load_hf_ocr_dataset,
    to_manifest,
)

__all__ = [
    "DATASETS",
    "dataset_info",
    "load_arshasb",
    "load_hf_ocr_dataset",
    "to_manifest",
]
