"""OCR Agent – convert PDF/image medical reports into plain text."""

from __future__ import annotations

import logging
from pathlib import Path

import fitz  # PyMuPDF

from app.config import settings

logger = logging.getLogger(__name__)

_ocr_engine = None


def _get_ocr():
    """Lazy-load PaddleOCR to avoid slow startup when unused."""
    global _ocr_engine
    if _ocr_engine is None:
        try:
            from paddleocr import PaddleOCR

            _ocr_engine = PaddleOCR(
                use_angle_cls=True,
                lang=settings.OCR_LANG,
                show_log=False,
            )
        except Exception as exc:  # pragma: no cover
            logger.warning("PaddleOCR unavailable (%s); using PDF text layer only", exc)
            _ocr_engine = False
    return _ocr_engine


def _pdf_to_images(pdf_path: Path) -> list[bytes]:
    """Render each PDF page as a PNG byte buffer."""
    images: list[bytes] = []
    doc = fitz.open(pdf_path)
    try:
        for page in doc:
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            images.append(pix.tobytes("png"))
    finally:
        doc.close()
    return images


def _extract_embedded_text(pdf_path: Path) -> str:
    """Pull selectable text from PDF if present (fast path)."""
    doc = fitz.open(pdf_path)
    try:
        parts = [page.get_text("text") for page in doc]
    finally:
        doc.close()
    return "\n".join(p.strip() for p in parts if p and p.strip())


def _ocr_image_bytes(image_bytes: bytes) -> str:
    import numpy as np
    import cv2

    engine = _get_ocr()
    if not engine:
        return ""

    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return ""

    result = engine.ocr(img, cls=True)
    lines: list[str] = []
    if not result:
        return ""
    for block in result:
        if not block:
            continue
        for line in block:
            if line and len(line) >= 2 and line[1]:
                lines.append(str(line[1][0]))
    return "\n".join(lines)


def run_ocr(file_path: str | Path) -> str:
    """
    Convert a medical report (PDF or image) into plain text.

    Prefers embedded PDF text; falls back to PaddleOCR for scans/images.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Report file not found: {path}")

    suffix = path.suffix.lower()
    text = ""

    if suffix == ".txt":
        text = path.read_text(encoding="utf-8", errors="ignore")
    elif suffix == ".pdf":
        text = _extract_embedded_text(path)
        if len(text.strip()) < 40:
            logger.info("Sparse PDF text; running OCR on rendered pages")
            page_texts = []
            for img_bytes in _pdf_to_images(path):
                page_texts.append(_ocr_image_bytes(img_bytes))
            text = "\n".join(t for t in page_texts if t)
    elif suffix in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}:
        text = _ocr_image_bytes(path.read_bytes())
    else:
        raise ValueError(f"Unsupported file type: {suffix}")

    return text.strip()
