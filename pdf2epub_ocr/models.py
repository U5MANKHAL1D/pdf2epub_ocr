from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class OcrWord:
    text: str
    left: int
    top: int
    width: int
    height: int
    conf: float
    block_num: int
    par_num: int
    line_num: int
    word_num: int
    page: int

    corrected: Optional[str] = None
    flags: List[str] = field(default_factory=list)


@dataclass
class PageOcr:
    page_number: int

    words: List[OcrWord] = field(default_factory=list)

    native_text: str = ""
    ocr_text: str = ""

    paragraphs: List[str] = field(default_factory=list)
    native_paragraphs: List[str] = field(default_factory=list)