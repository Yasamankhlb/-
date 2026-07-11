from parsivision.extract import extract_invoice, Invoice


SAMPLE = """فاکتور فروش
شماره فاکتور: ۱۴۰۳۱۲۳
تاریخ: ۱۴۰۳/۰۸/۱۵
کد اقتصادی: ۴۱۱۲۳۴۵۶۷۸۹۰
کد ملی: ۰۰۱۲۳۴۵۶۷۸
کدپستی: ۱۹۸۷۶۵۴۳۲۱
۱ لپ تاپ ۲ ۵۰۰۰۰۰۰۰ ۱۰۰۰۰۰۰۰۰
۲ ماوس ۵ ۲۰۰۰۰۰ ۱۰۰۰۰۰۰
جمع کل: ۱۰۱۰۰۰۰۰۰
تخفیف: ۱۰۰۰۰۰۰
مالیات بر ارزش افزوده: ۹۰۰۰۰۰۰
مبلغ قابل پرداخت: ۱۰۹۰۰۰۰۰۰ ریال
"""


def test_extract_header_fields():
    inv = extract_invoice(SAMPLE)
    assert isinstance(inv, Invoice)
    assert inv.invoice_number == "1403123"
    assert inv.invoice_date == "1403/08/15"
    assert inv.seller.economic_code == "411234567890"
    assert inv.buyer.national_id == "0012345678"
    assert inv.buyer.postal_code == "1987654321"
    assert inv.currency == "ریال"


def test_extract_totals():
    inv = extract_invoice(SAMPLE)
    assert inv.subtotal == 101000000
    assert inv.discount == 1000000
    assert inv.tax == 9000000
    assert inv.total == 109000000


def test_extract_line_items_excludes_metadata():
    inv = extract_invoice(SAMPLE)
    descs = [i.description for i in inv.items]
    assert "لپ تاپ" in descs
    assert "ماوس" in descs
    # The date/code lines must not be treated as line items.
    assert all("تاریخ" not in (d or "") for d in descs)
    assert len(inv.items) == 2


def test_confidence_between_zero_and_one():
    inv = extract_invoice(SAMPLE)
    assert 0.0 <= inv.confidence <= 1.0
