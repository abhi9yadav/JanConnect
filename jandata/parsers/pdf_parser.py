from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


class PDFParseError(ValueError):
    """Raised when a PDF payload is corrupt or unreadable."""


class OCRAdapter(ABC):
    """Pluggable OCR interface for scanned government PDFs."""

    name: str = "null_ocr"

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the OCR backend is ready to process images."""

    @abstractmethod
    def extract_text(self, image_bytes: bytes, languages: str = "hin+eng") -> str:
        """Extract UTF-8 text from an image page."""


class NullOCRAdapter(OCRAdapter):
    """Default no-op OCR adapter when Tesseract/Cloud OCR is not configured."""

    name = "null_ocr"

    def is_available(self) -> bool:
        return False

    def extract_text(self, image_bytes: bytes, languages: str = "hin+eng") -> str:
        return ""


@dataclass
class PDFPageText:
    page_number: int
    text: str
    used_ocr: bool = False


@dataclass
class PDFParseResult:
    page_count: int
    pages: list[PDFPageText] = field(default_factory=list)
    full_text: str = ""
    is_scanned: bool = False
    ocr_pending: bool = False
    parser_name: str = "pymupdf"
    parser_version: str = "1.0"


def extract_pdf_text(
    pdf_bytes: bytes,
    ocr_adapter: Optional[OCRAdapter] = None,
    min_text_chars_per_page: int = 25,
) -> PDFParseResult:
    """
    Extract page-numbered text from a PDF using PyMuPDF, invoking OCR only on
    image-only/scanned pages when an available OCRAdapter is supplied.
    """
    if not pdf_bytes:
        raise PDFParseError("Empty PDF bytes")

    try:
        import pymupdf
    except ImportError as exc:
        raise PDFParseError("PyMuPDF (pymupdf) is not installed") from exc

    adapter = ocr_adapter or NullOCRAdapter()

    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFParseError(f"Failed to open PDF: {exc}") from exc

    pages: list[PDFPageText] = []
    scanned_pages = 0
    ocr_pending = False

    try:
        for idx in range(len(doc)):
            page = doc[idx]
            text = (page.get_text("text") or "").strip()
            used_ocr = False

            if len(text) < min_text_chars_per_page:
                scanned_pages += 1
                if adapter.is_available():
                    pix = page.get_pixmap(dpi=200)
                    ocr_text = (adapter.extract_text(pix.tobytes("png")) or "").strip()
                    if ocr_text:
                        text = ocr_text
                        used_ocr = True
                else:
                    ocr_pending = True

            pages.append(PDFPageText(page_number=idx + 1, text=text, used_ocr=used_ocr))
    finally:
        doc.close()

    full_text = "\n\n".join(f"[Page {p.page_number}]\n{p.text}" for p in pages if p.text)
    is_scanned = len(pages) > 0 and scanned_pages == len(pages)

    return PDFParseResult(
        page_count=len(pages),
        pages=pages,
        full_text=full_text,
        is_scanned=is_scanned,
        ocr_pending=ocr_pending,
    )
