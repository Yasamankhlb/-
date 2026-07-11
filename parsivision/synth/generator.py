"""Synthetic Persian text-line image generator (pure PIL, offline).

This reproduces the recipe used by public Persian OCR datasets (Shotor,
IDPL-PFOD, Garshasp): render real Persian text with a variety of fonts and sizes
onto plain / noisy / textured backgrounds, then apply realistic degradations
(blur, rotation, additive noise). Correct Perso-Arabic shaping requires
``arabic_reshaper`` + ``python-bidi`` because PIL does not shape/join glyphs.

The output is a directory of PNG line images plus a ``labels.jsonl`` manifest
(``{"image": ..., "text": ...}`` per line) that the evaluation harness and model
trainers consume directly.
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from ..fonts import require_fonts
from .corpus import Corpus


def shape_rtl(text: str) -> str:
    """Reshape + reorder Persian text so PIL renders joined glyphs correctly."""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    except Exception:
        # Without shaping libs the glyphs won't join, but generation still works.
        return text


@dataclass
class SynthConfig:
    font_dir: Optional[str] = None
    font_sizes: Tuple[int, ...] = (28, 32, 36, 40, 44)
    image_height: int = 64
    padding: int = 12
    bg_kinds: Tuple[str, ...] = ("plain", "noise", "texture")
    bg_weights: Tuple[float, ...] = (0.5, 0.4, 0.1)
    degrade_prob: float = 0.35  # fraction of images that get blur/rotation/noise
    max_rotation: float = 2.0
    seed: int = 0
    min_words: int = 3
    max_words: int = 9


def _make_background(w: int, h: int, kind: str, rng: random.Random):
    from PIL import Image, ImageDraw

    if kind == "plain":
        shade = rng.randint(245, 255)
        return Image.new("RGB", (w, h), (shade, shade, shade))

    if kind == "noise":
        import numpy as np

        base = rng.randint(230, 252)
        arr = np.clip(
            np.random.normal(base, rng.uniform(3, 12), (h, w, 3)), 0, 255
        ).astype("uint8")
        return Image.fromarray(arr, "RGB")

    # texture: soft horizontal streaks (paper-like)
    img = Image.new("RGB", (w, h), (rng.randint(235, 250),) * 3)
    draw = ImageDraw.Draw(img)
    for _ in range(rng.randint(3, 8)):
        y = rng.randint(0, h)
        shade = rng.randint(210, 240)
        draw.line([(0, y), (w, y)], fill=(shade, shade, shade), width=rng.randint(1, 2))
    return img


def _degrade(img, rng: random.Random, cfg: SynthConfig):
    from PIL import Image, ImageFilter

    # small rotation
    angle = rng.uniform(-cfg.max_rotation, cfg.max_rotation)
    img = img.rotate(angle, resample=Image.BICUBIC, expand=False, fillcolor=(255, 255, 255))

    # blur
    if rng.random() < 0.6:
        img = img.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.4, 1.1)))

    # additive gaussian noise
    if rng.random() < 0.6:
        import numpy as np

        arr = np.array(img).astype("int16")
        arr += np.random.normal(0, rng.uniform(4, 14), arr.shape).astype("int16")
        img = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB")
    return img


def render_line(
    text: str,
    font_path: str,
    font_size: int = 36,
    height: int = 64,
    padding: int = 12,
    bg_kind: str = "plain",
    degrade: bool = False,
    rng: Optional[random.Random] = None,
):
    """Render a single Persian text line to a PIL image."""
    from PIL import Image, ImageDraw, ImageFont

    rng = rng or random.Random()
    cfg = SynthConfig()
    font = ImageFont.truetype(font_path, font_size)
    display = shape_rtl(text)

    # measure
    tmp = Image.new("RGB", (10, 10))
    draw = ImageDraw.Draw(tmp)
    bbox = draw.textbbox((0, 0), display, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    img_h = max(height, text_h + 2 * padding)
    img_w = text_w + 2 * padding

    bg = _make_background(img_w, img_h, bg_kind, rng)
    draw = ImageDraw.Draw(bg)
    ink = rng.randint(0, 60)
    # right-align because text is RTL; anchor at top-right of the drawing area
    x = img_w - padding - text_w - bbox[0]
    y = (img_h - text_h) // 2 - bbox[1]
    draw.text((x, y), display, font=font, fill=(ink, ink, ink))

    if degrade:
        bg = _degrade(bg, rng, cfg)
    return bg


class SynthGenerator:
    def __init__(self, config: Optional[SynthConfig] = None, corpus: Optional[Corpus] = None):
        self.cfg = config or SynthConfig()
        self.fonts = require_fonts(self.cfg.font_dir)
        self.rng = random.Random(self.cfg.seed)
        self.corpus = corpus or Corpus(seed=self.cfg.seed)

    def _weighted_bg(self) -> str:
        return self.rng.choices(self.cfg.bg_kinds, weights=self.cfg.bg_weights, k=1)[0]

    def generate(self, out_dir: str, count: int) -> str:
        """Generate ``count`` line images into ``out_dir``; return manifest path."""
        img_dir = os.path.join(out_dir, "images")
        os.makedirs(img_dir, exist_ok=True)
        manifest_path = os.path.join(out_dir, "labels.jsonl")

        with open(manifest_path, "w", encoding="utf-8") as mf:
            for i in range(count):
                text = self.corpus.phrase(self.cfg.min_words, self.cfg.max_words)
                font_path = self.rng.choice(self.fonts)
                font_size = self.rng.choice(self.cfg.font_sizes)
                bg_kind = self._weighted_bg()
                degrade = self.rng.random() < self.cfg.degrade_prob

                img = render_line(
                    text,
                    font_path=font_path,
                    font_size=font_size,
                    height=self.cfg.image_height,
                    padding=self.cfg.padding,
                    bg_kind=bg_kind,
                    degrade=degrade,
                    rng=self.rng,
                )
                rel = os.path.join("images", f"line_{i:06d}.png")
                img.save(os.path.join(out_dir, rel))
                mf.write(
                    json.dumps(
                        {
                            "image": rel,
                            "text": text,
                            "font": os.path.basename(font_path),
                            "font_size": font_size,
                            "bg": bg_kind,
                            "degraded": degrade,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        return manifest_path
