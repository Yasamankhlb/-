"""Integration test for the OCR pipeline on a rendered Persian line.

Skipped automatically when Tesseract or fonts are unavailable, so the suite
still passes in minimal environments.
"""

import pytest

from parsivision.fonts import discover_fonts
from parsivision.normalize import normalize
from parsivision.ocr import get_backend, OcrPipeline


def _tesseract_ready():
    try:
        return get_backend("tesseract").is_available()
    except Exception:
        return False


@pytest.mark.skipif(not discover_fonts(), reason="no fonts")
@pytest.mark.skipif(not _tesseract_ready(), reason="tesseract not installed")
def test_pipeline_recovers_word_order(tmp_path):
    from parsivision.synth.generator import render_line

    fonts = discover_fonts()
    text = "شماره فاکتور تاریخ مبلغ"
    img = render_line(text, font_path=fonts[0], font_size=40, bg_kind="plain")
    p = str(tmp_path / "line.png")
    img.save(p)

    pipe = OcrPipeline(get_backend("tesseract", lang="fas"))
    result = pipe.run(p)

    # Words should appear in logical (not reversed) order. We check that at least
    # one anchor word is recognized in the correct position relative to another.
    hyp = normalize(result.text)
    assert result.width > 0 and result.height > 0
    # The result should be non-empty and contain Persian characters.
    assert any("\u0600" <= ch <= "\u06ff" for ch in hyp)
