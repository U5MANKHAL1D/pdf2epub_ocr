"""
OCR engine (v3): word-level Tesseract OCR, sequential or parallel.
"""

import io
import os
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional, Sequence

import pymupdf
from PIL import Image
from pytesseract import Output

from . import config
from .models import OcrWord, PageOcr
from .text_clean import build_paragraphs_from_words, clean_word


def configure_tesseract() -> None:
    cmd = config.TESSERACT_CMD
    if not cmd:
        default_windows = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        if os.path.exists(default_windows):
            cmd = default_windows
    if not cmd:
        found = shutil.which("tesseract")
        if found:
            cmd = found
    if cmd:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = cmd


def _safe_int(value) -> int:
    try:
        return int(value)
    except Exception:
        return 0


def _safe_float(value) -> float:
    try:
        return float(value)
    except Exception:
        return 0.0


def ocr_page_image(image, page_number: int, lang: str = "eng",
                   tess_config: Optional[str] = None) -> PageOcr:
    import pytesseract
    configure_tesseract()
    cfg = tess_config or config.TESSERACT_CONFIG

    data = pytesseract.image_to_data(
        image, lang=lang, config=cfg, output_type=Output.DICT
    )

    words: List[OcrWord] = []
    for i in range(len(data.get("text", []))):
        if _safe_int(data["level"][i]) != 5:
            continue
        text = clean_word(data["text"][i])
        if not text:
            continue
        words.append(OcrWord(
            text=text,
            left=_safe_int(data["left"][i]),
            top=_safe_int(data["top"][i]),
            width=_safe_int(data["width"][i]),
            height=_safe_int(data["height"][i]),
            conf=max(0.0, _safe_float(data["conf"][i])),
            block_num=_safe_int(data["block_num"][i]),
            par_num=_safe_int(data["par_num"][i]),
            line_num=_safe_int(data["line_num"][i]),
            word_num=_safe_int(data["word_num"][i]),
            page=page_number,
        ))

    page = PageOcr(
        page_number=page_number,
        words=words,
        ocr_text=" ".join(w.text for w in words),
    )
    page.paragraphs = build_paragraphs_from_words(page.words)
    return page


def ocr_pages_parallel(
    pdf_path,
    page_numbers: Sequence[int],
    lang: str = "eng",
    dpi: int = 300,
    workers: int = 4,
    total: Optional[int] = None,
) -> List[PageOcr]:
    """
    Render + OCR the given 1-based page numbers in parallel threads.
    Each thread owns its own PyMuPDF document (thread-safe).
    Returns PageOcr list sorted by page number.
    """
    configure_tesseract()
    page_numbers = list(page_numbers)
    if not page_numbers:
        return []

    workers = max(1, int(workers))
    total = total or max(page_numbers)

    docs: List[pymupdf.Document] = []
    docs_lock = threading.Lock()
    local = threading.local()
    progress_lock = threading.Lock()
    done = [0]

    def get_doc() -> pymupdf.Document:
        d = getattr(local, "doc", None)
        if d is None:
            d = pymupdf.open(pdf_path)
            local.doc = d
            with docs_lock:
                docs.append(d)
        return d

    def render(page_no: int) -> Image.Image:
        doc = get_doc()
        page = doc.load_page(page_no - 1)
        zoom = dpi / 72.0
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")

    def work(page_no: int) -> PageOcr:
        image = render(page_no)
        result = ocr_page_image(image, page_no, lang)
        with progress_lock:
            done[0] += 1
            print(f"OCR page {page_no}/{total} "
                  f"({done[0]}/{len(page_numbers)} done)")
        return result

    try:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            results = list(ex.map(work, page_numbers))
    finally:
        with docs_lock:
            for d in docs:
                try:
                    d.close()
                except Exception:
                    pass

    results.sort(key=lambda p: p.page_number)
    return results