"""Rule-based Persian invoice field extraction over OCR text.

This is the "structured extraction" differentiator from the plan: turn raw OCR
text into a typed :class:`Invoice`. It is deliberately rule-based (keyword anchors
+ regex + Persian number normalization) so it runs with zero model dependencies
and is auditable -- the right baseline before investing in a fine-tuned
key-value extraction model. The same schema can later be produced by a VLM.

Robustness notes:
- All text is digit-normalized to Western digits first (Persian OCR mixes digit
  sets), then thousands separators are stripped for numeric parsing.
- Label matching tolerates the Arabic/Persian yeh & kaf variants via
  :func:`parsivision.normalize.normalize`.
"""

from __future__ import annotations

import re
from typing import List, Optional

from ..normalize import normalize, to_western_digits
from .schema import Invoice, LineItem, Party

# Field label synonyms (normalized forms). normalize() folds ی/ي and ک/ك and
# turns ZWNJ into spaces, so we store labels in that same normalized space.
_LABELS = {
    "invoice_number": ["شماره فاکتور", "شماره صورتحساب", "شماره سند", "شماره"],
    "invoice_date": ["تاریخ صدور", "تاریخ فاکتور", "تاریخ"],
    "economic_code": ["کد اقتصادی", "شناسه اقتصادی"],
    "national_id": ["کد ملی", "شناسه ملی"],
    "postal_code": ["کدپستی", "کد پستی"],
    "phone": ["تلفن", "شماره تماس", "همراه"],
    "subtotal": ["جمع کل", "جمع", "جمع مبلغ"],
    "discount": ["تخفیف"],
    "tax": ["مالیات بر ارزش افزوده", "ارزش افزوده", "مالیات"],
    "total": ["مبلغ قابل پرداخت", "مبلغ کل", "قابل پرداخت", "جمع نهایی"],
}

_NUM_RE = re.compile(r"[-+]?\d[\d,\.]*")
_DATE_RE = re.compile(r"\d{4}[/\-.]\d{1,2}[/\-.]\d{1,2}")


def _digits_only(text: Optional[str]) -> Optional[str]:
    """Return the longest run of (Western-normalized) digits in ``text``."""
    if not text:
        return None
    runs = re.findall(r"\d+", to_western_digits(text))
    if not runs:
        return None
    return max(runs, key=len)


def _parse_number(text: str) -> Optional[float]:
    """Extract the first number from text, tolerating thousands separators."""
    t = to_western_digits(text)
    m = _NUM_RE.search(t)
    if not m:
        return None
    raw = m.group(0).replace(",", "")
    # A trailing dot with no decimals or multiple dots -> keep the integer part.
    if raw.count(".") > 1:
        raw = raw.replace(".", "")
    try:
        val = float(raw)
        return int(val) if val.is_integer() else val
    except ValueError:
        return None


def _value_after_label(norm_line: str, raw_line: str, labels: List[str]) -> Optional[str]:
    """If a normalized line starts with / contains a label, return the remainder."""
    for label in labels:
        idx = norm_line.find(label)
        if idx != -1:
            # Map back approximately: take the raw line's tail after the label
            # length; separators like ':' and '،' are stripped.
            tail = raw_line[idx + len(label):]
            tail = tail.lstrip(" :،-\t")
            return tail.strip()
    return None


def _detect_currency(norm_text: str) -> Optional[str]:
    if "تومان" in norm_text:
        return "تومان"
    if "ریال" in norm_text:
        return "ریال"
    return None


def extract_invoice(ocr_text: str) -> Invoice:
    """Extract an :class:`Invoice` from raw OCR text (multi-line)."""
    inv = Invoice()
    raw_lines = [ln for ln in ocr_text.splitlines() if ln.strip()]
    norm_lines = [normalize(ln) for ln in raw_lines]
    full_norm = normalize(ocr_text)

    inv.currency = _detect_currency(full_norm)

    filled = 0
    total_fields = 0

    def try_text_field(field_name: str, labels: List[str]) -> Optional[str]:
        nonlocal filled, total_fields
        total_fields += 1
        for nline, rline in zip(norm_lines, raw_lines):
            val = _value_after_label(nline, rline, labels)
            if val:
                filled += 1
                return val
        return None

    def try_num_field(labels: List[str]) -> Optional[float]:
        nonlocal filled, total_fields
        total_fields += 1
        for nline, rline in zip(norm_lines, raw_lines):
            val = _value_after_label(nline, rline, labels)
            if val is not None:
                num = _parse_number(val)
                if num is not None:
                    filled += 1
                    return num
        return None

    # Invoice number: prefer an explicit label, else first standalone number line.
    num_val = try_text_field("invoice_number", _LABELS["invoice_number"])
    if num_val:
        m = re.search(r"[\w\d\-]+", to_western_digits(num_val))
        inv.invoice_number = m.group(0) if m else num_val

    # Date
    date_val = try_text_field("invoice_date", _LABELS["invoice_date"])
    if date_val:
        m = _DATE_RE.search(to_western_digits(date_val))
        inv.invoice_date = m.group(0) if m else date_val.split()[0] if date_val.split() else None
    if not inv.invoice_date:
        m = _DATE_RE.search(to_western_digits(ocr_text))
        if m:
            inv.invoice_date = m.group(0)

    inv.seller.economic_code = _digits_only(try_text_field("economic_code", _LABELS["economic_code"]))
    inv.buyer.national_id = _digits_only(try_text_field("national_id", _LABELS["national_id"]))
    inv.buyer.postal_code = _digits_only(try_text_field("postal_code", _LABELS["postal_code"]))
    inv.buyer.phone = _digits_only(try_text_field("phone", _LABELS["phone"]))

    inv.subtotal = try_num_field(_LABELS["subtotal"])
    inv.discount = try_num_field(_LABELS["discount"])
    inv.tax = try_num_field(_LABELS["tax"])
    inv.total = try_num_field(_LABELS["total"])

    inv.items = _extract_line_items(raw_lines)

    inv.confidence = round(filled / total_fields, 3) if total_fields else 0.0
    return inv


def _extract_line_items(raw_lines: List[str]) -> List[LineItem]:
    """Heuristically pull table rows that look like: row, desc, qty, price, amount.

    A row is recognized when a line contains at least two numeric tokens and some
    non-numeric description text between/around them.
    """
    items: List[LineItem] = []
    for rline in raw_lines:
        western = to_western_digits(rline)
        nums = _NUM_RE.findall(western)
        if len(nums) < 2:
            continue
        # Skip total/label/metadata lines that also contain numbers.
        nnorm = normalize(rline)
        _skip = [
            "جمع", "مالیات", "قابل پرداخت", "تخفیف", "ارزش افزوده",
            "تاریخ", "شماره", "کد ملی", "کد اقتصادی", "شناسه", "کدپستی",
            "کد پستی", "تلفن", "همراه", "فروشنده", "خریدار",
        ]
        if any(k in nnorm for k in _skip):
            continue
        # Description = the line with numbers removed.
        desc = _NUM_RE.sub(" ", western).strip(" :،-\t")
        desc = re.sub(r"\s+", " ", desc).strip()
        if not desc:
            continue
        parsed = [float(n.replace(",", "")) for n in nums if n.replace(",", "").replace(".", "").isdigit()]
        item = LineItem(description=desc)
        # Best-effort mapping: first number = row or qty, last = amount.
        if len(parsed) >= 3:
            item.row = int(parsed[0])
            item.quantity = parsed[1]
            item.amount = parsed[-1]
            if len(parsed) >= 4:
                item.unit_price = parsed[-2]
        elif len(parsed) == 2:
            item.quantity = parsed[0]
            item.amount = parsed[1]
        items.append(item)
    return items
