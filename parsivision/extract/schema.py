"""Target schema for extracted invoice / e-invoice data.

Plain dataclasses (no pydantic dependency) keep the package light. The schema
matches the fields Iranian official invoices ("صورت‌حساب الکترونیکی") and
commercial invoices ("فاکتور فروش") share: parties, invoice id/date, line items,
and totals including VAT ("مالیات بر ارزش افزوده").
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import List, Optional


@dataclass
class Party:
    name: Optional[str] = None
    national_id: Optional[str] = None      # کد ملی / شناسه ملی
    economic_code: Optional[str] = None    # کد اقتصادی
    address: Optional[str] = None
    postal_code: Optional[str] = None      # کدپستی
    phone: Optional[str] = None


@dataclass
class LineItem:
    row: Optional[int] = None              # ردیف
    description: Optional[str] = None      # شرح کالا/خدمات
    quantity: Optional[float] = None       # تعداد
    unit_price: Optional[float] = None     # قیمت واحد
    amount: Optional[float] = None         # مبلغ


@dataclass
class Invoice:
    invoice_number: Optional[str] = None   # شماره فاکتور
    invoice_date: Optional[str] = None     # تاریخ
    seller: Party = field(default_factory=Party)
    buyer: Party = field(default_factory=Party)
    items: List[LineItem] = field(default_factory=list)
    subtotal: Optional[float] = None       # جمع
    discount: Optional[float] = None       # تخفیف
    tax: Optional[float] = None            # مالیات بر ارزش افزوده
    total: Optional[float] = None          # مبلغ کل قابل پرداخت
    currency: Optional[str] = None         # ریال / تومان
    confidence: float = 0.0                # heuristic fill-rate confidence

    def to_dict(self) -> dict:
        return asdict(self)
