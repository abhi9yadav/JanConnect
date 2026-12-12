import re
from datetime import datetime
from typing import Optional

CATEGORY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("ROADS", ("road", "marg", "highway", "bridge", "flyover", "culvert", "सड़क", "मार्ग", "पुल")),
    ("WATER", ("water", "jal", "pipeline", "borewell", "submersible", "handpump", "पेयजल", "जलापूर्ति", "समरसेबल")),
    ("EDUCATION", ("school", "college", "kgbv", "ecce", "shiksha", "library", "विद्यालय", "स्कूल", "शिक्षा")),
    ("HEALTHCARE", ("hospital", "medical", "nhm", "phc", "chc", "health", "clinic", "स्वास्थ्य", "चिकित्सा")),
    ("SANITATION", ("drain", "sewer", "nala", "sanitation", "swachh", "waste", "housekeeping", "नाला", "स्वच्छ")),
    ("ELECTRICITY", ("electric", "power", "solar", "transformer", "street light", "विद्युत", "सोलर", "बिजली")),
    ("HOUSING", ("awas", "housing", "flat", "awasiya", "आवास", "फ्लैट")),
    ("PUBLIC_TRANSPORTATION", ("bus", "transport", "station", "metro", "परिवहन", "बस")),
    ("PARKS", ("park", "garden", "playground", "उद्यान", "पार्क")),
    ("RURAL_DEVELOPMENT", ("panchayat", "gram", "mgnrega", "rural", "ग्राम", "पंचायत")),
]


def normalize_financial_year(text: str) -> Optional[str]:
    """Normalize FY expressions like '2025-26', '2025-2026', or 'FY 25-26' to 'YYYY-YY'."""
    if not text:
        return None
    m = re.search(r"\b(20\d{2})\s*[-/–]\s*(?:20)?(\d{2})\b", text)
    if m:
        y1 = int(m.group(1))
        y2 = int(m.group(2))
        if (y1 + 1) % 100 == y2:
            return f"{y1}-{y2:02d}"
    m2 = re.search(r"\bFY\s*(\d{2})\s*[-/–]\s*(\d{2})\b", text, re.IGNORECASE)
    if m2:
        y1 = 2000 + int(m2.group(1))
        y2 = int(m2.group(2))
        if (y1 + 1) % 100 == y2:
            return f"{y1}-{y2:02d}"
    return None


def normalize_date_flexible(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = re.sub(r"\s+", " ", raw).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def classify_project_category(text: str) -> str:
    lower = (text or "").lower()
    for category, kws in CATEGORY_KEYWORDS:
        if any(kw in lower for kw in kws):
            return category
    return "OTHER_INFRASTRUCTURE"


def normalize_department(raw: Optional[str], default_dept: Optional[str] = None) -> Optional[str]:
    cleaned = re.sub(r"\s+", " ", raw or "").strip()
    if cleaned:
        return cleaned
    return default_dept


def infer_project_status_strict(text: str, is_tender: bool = False) -> str:
    """
    Determine official project status strictly from explicit evidence.
    Never infer COMPLETED from a tender notice.
    """
    lower = (text or "").lower()
    if any(k in lower for k in ("cancelled", "withdrawn", "निरस्त")):
        return "CANCELLED"
    if is_tender or any(k in lower for k in ("nit ", "e-tender", "tender notice", "inviting tenders", "निविदा")):
        return "TENDER_ANNOUNCED"
    if any(k in lower for k in ("contract awarded", "work order issued", "letter of acceptance")):
        return "TENDER_AWARDED"
    if any(k in lower for k in ("in progress", "ongoing work", "work started")):
        return "IN_PROGRESS"
    if not is_tender and any(k in lower for k in ("completion certificate", "work completed", "inaugurated after completion")):
        return "COMPLETED"
    if any(k in lower for k in ("approved", "sanctioned", "प्रशासनिक स्वीकृति")):
        return "APPROVED"
    return "UNKNOWN"
