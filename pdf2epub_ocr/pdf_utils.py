"""
PDF extraction utilities (complete, self-contained).

Contains:
  - page selection parsing ("20", "20-40", "5,10,15")
  - native text extraction
  - rich (structured) extraction with font metrics (RichPage/TextLine/TextSpan)
  - page image rendering for OCR
"""

import io
from collections import Counter
from dataclasses import dataclass, field
from typing import Generator, List, Optional, Tuple

import pymupdf
from PIL import Image


# ---------------------------------------------------------------------------
# Page selection parsing
# ---------------------------------------------------------------------------

def parse_page_spec(spec, total_pages: Optional[int] = None) -> Optional[List[int]]:
    """
    Parse a page selection into a sorted list of 1-based page numbers.

    Accepts:
        None / ""          -> None (meaning: all pages)
        "20"               -> [20]
        "20-40"            -> [20..40]
        "5,10,15"          -> [5, 10, 15]
        "5,10-20,30"       -> [5, 10..20, 30]
        list/tuple of ints -> same list sorted
    """
    if spec is None:
        return None

    if isinstance(spec, (list, tuple)):
        nums = [int(p) for p in spec]
    else:
        s = str(spec).strip()
        if not s:
            return None
        nums = []
        for part in s.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a_str, _, b_str = part.partition("-")
                a = int(a_str.strip())
                b = int(b_str.strip())
                if a > b:
                    a, b = b, a
                nums.extend(range(a, b + 1))
            else:
                nums.append(int(part))

    nums = sorted({n for n in nums if n >= 1})
    if total_pages:
        nums = [n for n in nums if n <= total_pages]
    return nums or None


def get_page_count(pdf_path) -> int:
    doc = pymupdf.open(pdf_path)
    n = doc.page_count
    doc.close()
    return n


# ---------------------------------------------------------------------------
# Metadata / native text
# ---------------------------------------------------------------------------

def get_pdf_title(pdf_path) -> str:
    doc = pymupdf.open(pdf_path)
    title = doc.metadata.get("title", "")
    doc.close()
    title = (title or "").strip()
    if not title:
        title = str(pdf_path).rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    return title


def _selected_indices(doc, page_numbers: Optional[List[int]]) -> List[int]:
    if page_numbers is None:
        return list(range(doc.page_count))
    return [p - 1 for p in page_numbers if 0 <= p - 1 < doc.page_count]


def extract_native_pages(
    pdf_path,
    page_numbers: Optional[List[int]] = None,
) -> List[str]:
    doc = pymupdf.open(pdf_path)
    texts = []
    for i in _selected_indices(doc, page_numbers):
        texts.append(doc.load_page(i).get_text("text"))
    doc.close()
    return texts


def count_words(text: str) -> int:
    return len((text or "").split())


def is_scanned(native_pages: List[str], words_per_page_threshold: int = 20) -> bool:
    if not native_pages:
        return True
    total_words = sum(count_words(t) for t in native_pages)
    return (total_words / len(native_pages)) < words_per_page_threshold


# ---------------------------------------------------------------------------
# Rich (structured) extraction
# ---------------------------------------------------------------------------

@dataclass
class TextSpan:
    """One run of text with consistent font."""
    text: str
    font_name: str
    font_size: float
    flags: int          # bold, italic, etc.
    bbox: Tuple[float, float, float, float]
    color: int = 0


@dataclass
class TextLine:
    """One line of text made of spans."""
    spans: List[TextSpan] = field(default_factory=list)
    bbox: Tuple[float, float, float, float] = (0, 0, 0, 0)
    block_num: int = 0
    line_num: int = 0

    @property
    def text(self) -> str:
        return "".join(s.text for s in self.spans)

    @property
    def dominant_font_size(self) -> float:
        if not self.spans:
            return 0.0
        sizes = [s.font_size for s in self.spans if s.text.strip()]
        if not sizes:
            return 0.0
        return Counter(sizes).most_common(1)[0][0]

    @property
    def is_bold(self) -> bool:
        for s in self.spans:
            if s.text.strip() and (s.flags & 2 ** 4):  # bold flag
                return True
        return False


@dataclass
class TextBlock:
    """One block of text (usually a paragraph or heading)."""
    lines: List[TextLine] = field(default_factory=list)
    bbox: Tuple[float, float, float, float] = (0, 0, 0, 0)
    block_num: int = 0


@dataclass
class RichPage:
    """Structured extraction of one PDF page."""
    page_number: int
    width: float
    height: float
    blocks: List[TextBlock] = field(default_factory=list)
    body_font_size: float = 0.0

    @property
    def all_lines(self) -> List[TextLine]:
        result = []
        for block in self.blocks:
            result.extend(block.lines)
        return result

    @property
    def raw_text(self) -> str:
        return "\n".join(
            line.text for block in self.blocks for line in block.lines
        )


def extract_rich_page(page, page_number: int) -> RichPage:
    """Extract structured text (blocks/lines/spans + fonts) from one page."""
    data = page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)

    page_width = data.get("width", 0)
    page_height = data.get("height", 0)

    blocks: List[TextBlock] = []
    all_sizes: List[float] = []

    for b_idx, block in enumerate(data.get("blocks", [])):
        if block.get("type", 0) != 0:
            continue  # skip image blocks

        bbox = tuple(block.get("bbox", (0, 0, 0, 0)))
        text_lines: List[TextLine] = []

        for l_idx, line in enumerate(block.get("lines", [])):
            line_bbox = tuple(line.get("bbox", (0, 0, 0, 0)))
            spans: List[TextSpan] = []

            for span in line.get("spans", []):
                span_text = span.get("text", "")
                if not span_text:
                    continue
                font_size = round(span.get("size", 0), 2)
                all_sizes.append(font_size)
                spans.append(TextSpan(
                    text=span_text,
                    font_name=span.get("font", ""),
                    font_size=font_size,
                    flags=span.get("flags", 0),
                    bbox=tuple(span.get("bbox", (0, 0, 0, 0))),
                    color=span.get("color", 0),
                ))

            if spans:
                text_lines.append(TextLine(
                    spans=spans,
                    bbox=line_bbox,
                    block_num=b_idx,
                    line_num=l_idx,
                ))

        if text_lines:
            blocks.append(TextBlock(
                lines=text_lines, bbox=bbox, block_num=b_idx
            ))

    # Body font size = most common span size on the page.
    body_size = 0.0
    if all_sizes:
        size_counts = Counter(round(s, 1) for s in all_sizes if s > 4)
        if size_counts:
            body_size = size_counts.most_common(1)[0][0]

    return RichPage(
        page_number=page_number,
        width=page_width,
        height=page_height,
        blocks=blocks,
        body_font_size=body_size,
    )


def extract_rich_pages(
    pdf_path,
    page_numbers: Optional[List[int]] = None,
) -> List[RichPage]:
    doc = pymupdf.open(pdf_path)
    pages = []
    for i in _selected_indices(doc, page_numbers):
        pages.append(extract_rich_page(doc.load_page(i), page_number=i + 1))
    doc.close()
    return pages


# ---------------------------------------------------------------------------
# Image rendering for OCR
# ---------------------------------------------------------------------------

def iter_page_images(
    pdf_path,
    dpi: int = 300,
    page_numbers: Optional[List[int]] = None,
) -> Generator[Tuple[int, Image.Image], None, None]:
    """Yields (page_number_1based, PIL image) for the selected pages."""
    doc = pymupdf.open(pdf_path)
    zoom = dpi / 72.0
    matrix = pymupdf.Matrix(zoom, zoom)
    for i in _selected_indices(doc, page_numbers):
        pix = doc.load_page(i).get_pixmap(matrix=matrix, alpha=False)
        image = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
        yield (i + 1, image)
    doc.close()