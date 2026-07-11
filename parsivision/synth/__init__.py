"""Offline synthetic Persian text-line image generation."""

from .generator import SynthConfig, SynthGenerator, render_line
from .corpus import Corpus

__all__ = ["SynthConfig", "SynthGenerator", "render_line", "Corpus"]
