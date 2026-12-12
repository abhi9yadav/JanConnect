import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional

MULTIPLIERS: dict[str, Decimal] = {
    "cr": Decimal("10000000"),
    "crore": Decimal("10000000"),
    "crores": Decimal("10000000"),
    "करोड़": Decimal("10000000"),
    "lakh": Decimal("100000"),
    "lakhs": Decimal("100000"),
    "lac": Decimal("100000"),
    "lacs": Decimal("100000"),
    "लाख": Decimal("100000"),
    "thousand": Decimal("1000"),
    "हजार": Decimal("1000"),
}

AMOUNT_PATTERN = re.compile(
    r"(?:(?:rs\.?|inr|₹)\s*)?(\d[\d,]*(?:\.\d+)?)\s*"
    r"(crores?|cr|lakhs?|lacs?|लाख|करोड़|thousand|हजार)?\b",
    re.IGNORECASE,
)


@dataclass
class ParsedAmount:
    amount_inr: Optional[Decimal]
    raw_match: Optional[str] = None
    unit_detected: Optional[str] = None
    needs_review: bool = False


def _to_two_dp(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_inr_amount(text: str) -> ParsedAmount:
    """Parse an Indian currency phrase into exact Decimal INR; returns None if unavailable."""
    if not text or not text.strip():
        return ParsedAmount(amount_inr=None)

    matches = list(AMOUNT_PATTERN.finditer(text))
    candidates: list[ParsedAmount] = []

    for m in matches:
        raw_full = m.group(0).strip()
        num_str = m.group(1).replace(",", "")
        unit = (m.group(2) or "").lower()
        has_currency_cue = bool(
            re.search(r"(rs\.?|inr|₹|lakh|lac|crore|cr|लाख|करोड़)", raw_full, re.IGNORECASE)
        )
        if not has_currency_cue:
            continue
        try:
            base = Decimal(num_str)
        except InvalidOperation:
            continue
        mult = MULTIPLIERS.get(unit, Decimal("1"))
        candidates.append(
            ParsedAmount(
                amount_inr=_to_two_dp(base * mult),
                raw_match=raw_full,
                unit_detected=unit or "inr",
                needs_review=False,
            )
        )

    if not candidates:
        return ParsedAmount(amount_inr=None)

    distinct_vals = {c.amount_inr for c in candidates}
    if len(distinct_vals) > 1:
        # Conflicting amounts in the same snippet -> pick first but route to human review
        first = candidates[0]
        first.needs_review = True
        return first

    return candidates[0]


def extract_labeled_financials(text: str) -> dict[str, Optional[Decimal] | bool]:
    """
    Extract financial amounts strictly by context label so tender estimates are
    never conflated with sanctioned budget or actual expenditure.
    """
    result: dict[str, Optional[Decimal] | bool] = {
        "sanctioned_amount_inr": None,
        "tender_value_inr": None,
        "released_amount_inr": None,
        "expenditure_amount_inr": None,
        "financial_needs_review": False,
    }
    if not text:
        return result

    label_rules = [
        ("sanctioned_amount_inr", r"(?:sanction(?:ed)?|approved|स्वीकृत)\s*(?:amount|cost|budget|राशि)?"),
        ("tender_value_inr", r"(?:estimated\s*cost|tender\s*value|put\s*to\s*tender|अनुमानित\s*लागत|निविदा\s*राशि)"),
        ("released_amount_inr", r"(?:released|disbursed|अवमुक्त)\s*(?:amount|funds|राशि)?"),
        ("expenditure_amount_inr", r"(?:actual\s*expenditure|expenditure\s*incurred|total\s*spent|व्यय)"),
    ]

    for field_name, label_pat in label_rules:
        pattern = re.compile(label_pat, re.IGNORECASE)
        for m in pattern.finditer(text):
            tail = text[m.start() :]
            # Stop at newline or sentence-ending period (not 'Rs.' or decimal numbers)
            end_m = re.search(r"\n|(?<!\bRs)(?<!\bNo)(?<!\d)\.(?:\s|$)", tail)
            seg = tail[: end_m.start()] if end_m else tail[:120]
            parsed = parse_inr_amount(seg)
            if parsed.amount_inr is not None:
                existing = result[field_name]
                if existing is not None and existing != parsed.amount_inr:
                    result["financial_needs_review"] = True
                else:
                    result[field_name] = parsed.amount_inr
                if parsed.needs_review:
                    result["financial_needs_review"] = True

    return result
