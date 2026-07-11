from parsivision.normalize import normalize, to_western_digits, to_persian_digits


def test_yeh_kaf_folding():
    # Arabic yeh/kaf should fold to Persian forms so they compare equal.
    arabic = "كتاب علي"       # Arabic kaf + Arabic yeh
    persian = "کتاب علی"      # Persian keheh + Persian yeh
    assert normalize(arabic) == normalize(persian)


def test_digit_folding():
    assert normalize("۱۲۳") == normalize("123") == "123"
    assert to_western_digits("۴۵۶") == "456"
    assert to_persian_digits("789") == "۷۸۹"


def test_diacritics_stripped_by_default():
    assert normalize("مَدرَسه") == normalize("مدرسه")


def test_whitespace_collapse():
    assert normalize("  سلام    دنیا ") == "سلام دنیا"


def test_zwnj_becomes_space():
    assert normalize("می\u200cرود") == "می رود"
