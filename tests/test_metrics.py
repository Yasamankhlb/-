from parsivision.eval.metrics import cer, wer, levenshtein, aggregate


def test_levenshtein_basic():
    assert levenshtein(list("kitten"), list("sitting")) == 3
    assert levenshtein([], [1, 2]) == 2
    assert levenshtein("abc", "abc") == 0


def test_cer_perfect_and_empty():
    assert cer("سلام", "سلام") == 0.0
    assert cer("", "") == 0.0
    assert cer("", "x") == 1.0


def test_cer_counts_char_errors():
    # one substitution over 4 chars = 0.25
    assert abs(cer("کتاب", "کباب") - 0.25) < 1e-9


def test_wer_counts_word_errors():
    assert abs(wer("سلام دنیا خوب", "سلام دنیا بد") - (1 / 3)) < 1e-9


def test_normalization_makes_variants_equal():
    # Arabic vs Persian yeh should not count as an error.
    assert cer("علي", "علی") == 0.0


def test_aggregate_microaverage():
    pairs = [("abcd", "abcd"), ("abcd", "abxd")]
    agg = aggregate(pairs, do_normalize=False)
    assert agg.n == 2
    # 1 char edit over 8 reference chars
    assert abs(agg.cer - (1 / 8)) < 1e-9
