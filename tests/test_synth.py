import json
import os

import pytest

from parsivision.fonts import discover_fonts
from parsivision.synth import SynthGenerator, SynthConfig
from parsivision.synth.corpus import Corpus


def test_corpus_phrase_is_nonempty():
    c = Corpus(seed=1)
    phrase = c.phrase(3, 6)
    assert len(phrase.split()) >= 3


def test_random_number_uses_persian_digits():
    c = Corpus(seed=2)
    num = c.random_number(5)
    assert all(ch in "۰۱۲۳۴۵۶۷۸۹" for ch in num)


@pytest.mark.skipif(not discover_fonts(), reason="no Arabic-script fonts installed")
def test_generate_creates_images_and_manifest(tmp_path):
    gen = SynthGenerator(SynthConfig(seed=3))
    manifest = gen.generate(str(tmp_path), 3)
    assert os.path.isfile(manifest)
    rows = [json.loads(l) for l in open(manifest, encoding="utf-8")]
    assert len(rows) == 3
    for r in rows:
        assert os.path.isfile(os.path.join(tmp_path, r["image"]))
        assert r["text"].strip()
