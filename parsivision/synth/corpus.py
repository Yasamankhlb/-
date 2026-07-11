"""Text corpus for synthetic generation.

For a real training run you would stream a large Persian corpus (MirasText,
Persian Wikipedia, Ganjoor, news). For an offline, dependency-free PoC we ship a
compact but linguistically varied seed vocabulary and compose phrases from it.
The caller can always pass ``--corpus mytext.txt`` to use their own text.
"""

from __future__ import annotations

import random
from typing import List, Optional

# A compact seed vocabulary: high-frequency words, plus finance/document terms
# that matter for the invoice/KYC use cases in the plan.
_SEED_WORDS: List[str] = [
    "سلام", "ایران", "تهران", "کتاب", "مدرسه", "دانشگاه", "خیابان", "شرکت",
    "مبلغ", "ریال", "تومان", "فاکتور", "شماره", "تاریخ", "نام", "خانوادگی",
    "مشتری", "فروشنده", "خریدار", "کالا", "خدمات", "قیمت", "تعداد", "واحد",
    "جمع", "کل", "مالیات", "ارزش", "افزوده", "تخفیف", "پرداخت", "حساب",
    "بانک", "ملی", "ملت", "صادرات", "سپه", "کارت", "شبا", "چک", "وجه",
    "قرارداد", "امضا", "مهر", "کد", "اقتصادی", "ثبت", "آدرس", "کدپستی",
    "تلفن", "همراه", "ایمیل", "توضیحات", "ردیف", "شرح", "بدهکار", "بستانکار",
    "دولت", "وزارت", "سازمان", "اداره", "استان", "شهرستان", "روستا", "کشور",
    "روز", "ماه", "سال", "هفته", "ساعت", "دقیقه", "امروز", "فردا", "دیروز",
    "بزرگ", "کوچک", "جدید", "قدیمی", "خوب", "بد", "زیبا", "مهم", "اصلی",
    "آب", "نان", "برنج", "میوه", "سبزی", "گوشت", "شیر", "چای", "قهوه",
    "خانه", "ماشین", "درخت", "گل", "کوه", "دریا", "رود", "آسمان", "زمین",
    "علم", "هنر", "موسیقی", "ورزش", "فوتبال", "سینما", "تئاتر", "نقاشی",
    "کامپیوتر", "اینترنت", "نرم‌افزار", "هوش", "مصنوعی", "داده", "پردازش",
    "این", "آن", "یک", "دو", "سه", "چند", "همه", "هیچ", "بسیار", "کمی",
    "با", "بی", "برای", "درباره", "روی", "زیر", "کنار", "بین", "پس", "پیش",
]

_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


class Corpus:
    def __init__(self, words: Optional[List[str]] = None, seed: int = 0):
        self.words = list(words) if words else list(_SEED_WORDS)
        self.rng = random.Random(seed)

    @classmethod
    def from_file(cls, path: str, seed: int = 0) -> "Corpus":
        """Load a whitespace/newline tokenized corpus file."""
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
        words = [w for w in text.split() if w]
        return cls(words=words or None, seed=seed)

    def random_number(self, max_digits: int = 7) -> str:
        n = self.rng.randint(1, max_digits)
        return "".join(self.rng.choice(_DIGITS) for _ in range(n))

    def phrase(self, min_words: int = 3, max_words: int = 9, digit_prob: float = 0.2) -> str:
        """Compose a random phrase; occasionally inject a Persian number token."""
        k = self.rng.randint(min_words, max_words)
        tokens: List[str] = []
        for _ in range(k):
            if self.rng.random() < digit_prob:
                tokens.append(self.random_number())
            else:
                tokens.append(self.rng.choice(self.words))
        return " ".join(tokens)
