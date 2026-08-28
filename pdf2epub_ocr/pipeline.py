"""
Main conversion pipeline (v16): page-range selection + parallel OCR workers.
"""

from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import config
from .compare import build_report, write_low_conf_csv
from .epub_builder import build_epub_from_content
from .models import PageOcr
from .ocr_engine import ocr_pages_parallel
from .pdf_utils import (
    extract_native_pages,
    extract_rich_pages,
    get_page_count,
    get_pdf_title,
    is_scanned,
    parse_page_spec,
)
from .spell import SpellCheckerService
from .text_clean import (
    build_paragraphs_from_words,
    build_structured_content,
    detect_headers_footers,
    native_text_to_paragraphs,
    text_quality_score,
)


def _spell_language_from_tesseract(tesseract_lang: str,
                                   override: Optional[str] = None) -> str:
    if override:
        return override
    first = (tesseract_lang or "eng").split("+")[0].strip().lower()
    if first in config.SPELLCHECK_LANGUAGE_MAP:
        return config.SPELLCHECK_LANGUAGE_MAP[first]
    short = first[:3]
    if short in config.SPELLCHECK_LANGUAGE_MAP:
        return config.SPELLCHECK_LANGUAGE_MAP[short]
    return config.SPELLCHECK_LANGUAGE


def _alpha(token: str) -> str:
    return "".join(ch for ch in token.lower() if ch.isalpha())


def flag_page_words(page: PageOcr,
                    min_confidence: float,
                    spell: Optional[SpellCheckerService],
                    auto_correct: bool = False,
                    accepted: Optional[set] = None) -> None:
    accepted = accepted or set()
    words = page.words

    for i, word in enumerate(words):
        if word.conf < min_confidence:
            word.flags.append("low_confidence")

        token = _alpha(word.text)
        if not token or len(token) < 3:
            continue

        if word.text.endswith("-") and i + 1 < len(words):
            joined = token + _alpha(words[i + 1].text)
            if spell and spell.known(joined):
                continue
        if i > 0 and words[i - 1].text.endswith("-"):
            joined = _alpha(words[i - 1].text) + token
            if spell and spell.known(joined):
                continue

        if token in accepted:
            continue

        if not spell or spell.known(token):
            continue

        word.flags.append("unknown_word")
        suggestions = spell.suggest(token)
        if not suggestions:
            continue

        word.corrected = suggestions[0]

        if auto_correct and word.conf < min_confidence:
            original = word.text
            replacement = suggestions[0]
            if original.isupper():
                replacement = replacement.upper()
            elif original[:1].isupper():
                replacement = replacement.capitalize()
            word.text = replacement
            word.flags.append("auto_corrected")


def _native_fallback_content(native_pages: List[str],
                             selected: Optional[List[int]]) -> List[dict]:
    content = []
    for pos, text in enumerate(native_pages):
        page_no = selected[pos] if selected else pos + 1
        for para in native_text_to_paragraphs(text):
            content.append({"type": "paragraph", "text": para, "page": page_no})
    return content


def convert_pdf_to_epub(
    input_pdf: Path,
    output_epub: Path,
    lang: str = config.DEFAULT_LANGUAGE,
    dpi: int = config.OCR_DPI,
    min_confidence: float = config.MIN_CONFIDENCE,
    pages: Optional[str] = None,
    source: str = "auto",
    spellcheck_enabled: bool = True,
    spellcheck_lang: Optional[str] = None,
    auto_correct: bool = False,
    ocr_report: str = config.OCR_REPORT,
    ocr_workers: int = getattr(config, "OCR_WORKERS", 4),
) -> Dict[str, Any]:
    input_pdf = Path(input_pdf).resolve()
    output_epub = Path(output_epub).resolve()

    if not input_pdf.exists():
        raise FileNotFoundError(f"Input PDF not found: {input_pdf}")

    report_dir = output_epub.parent / (output_epub.stem + ".report")
    report_dir.mkdir(parents=True, exist_ok=True)
    report_html = report_dir / "report.html"
    low_csv = report_dir / "low_confidence_words.csv"

    title = get_pdf_title(input_pdf)
    total_book_pages = get_page_count(input_pdf)

    selected = parse_page_spec(pages, total_book_pages)

    print(f"Input PDF: {input_pdf}")
    print(f"Output EPUB: {output_epub}")
    print(f"Title: {title}")
    print(f"Book pages: {total_book_pages}")
    if selected:
        print(f"Selected pages: {selected[0]}..{selected[-1]} "
              f"({len(selected)} pages)")
    else:
        print("Selected pages: all")

    # ------------------------------------------------------------------
    # Native text + scan detection (on the selection)
    # ------------------------------------------------------------------
    native_pages = extract_native_pages(input_pdf, page_numbers=selected)
    native_by_number = {
        (selected[pos] if selected else pos + 1): text
        for pos, text in enumerate(native_pages)
    }

    scanned = is_scanned(native_pages)
    print(f"Native text pages extracted: {len(native_pages)}")
    print(f"Scanned PDF detected: {scanned}")

    if source == "auto":
        chosen_source = "ocr" if scanned else "native"
    else:
        chosen_source = source
    print(f"EPUB text source: {chosen_source}")

    # ------------------------------------------------------------------
    # Decide which pages get OCR'd
    # ------------------------------------------------------------------
    if ocr_report == "off":
        ocr_selection = None
        run_ocr = False
    elif selected is not None:
        ocr_selection = selected
        run_ocr = True
    elif ocr_report == "full":
        ocr_selection = None
        run_ocr = True
    else:  # auto on whole book -> sample for speed
        sample_target = getattr(config, "OCR_SAMPLE_TARGET", 40)
        stride = max(1, total_book_pages // sample_target)
        ocr_selection = list(range(1, total_book_pages + 1, stride))
        run_ocr = True

    # ------------------------------------------------------------------
    # Spellchecker
    # ------------------------------------------------------------------
    spell_language = _spell_language_from_tesseract(lang, spellcheck_lang)
    spell = None
    if spellcheck_enabled:
        print(f"Spellcheck language: {spell_language}")
        spell = SpellCheckerService(language=spell_language)
        if not spell.enabled:
            print("Spellchecker failed to initialize. Continuing without it.")
            spell = None

    # ------------------------------------------------------------------
    # OCR pass (parallel workers)
    # ------------------------------------------------------------------
    ocr_pages: List[PageOcr] = []
    if run_ocr:
        target = ocr_selection if ocr_selection is not None \
            else list(range(1, total_book_pages + 1))
        print(f"Running OCR on {len(target)} page(s) "
              f"with {ocr_workers} worker(s)...")

        ocr_pages = ocr_pages_parallel(
            input_pdf,
            page_numbers=target,
            lang=lang,
            dpi=dpi,
            workers=ocr_workers,
            total=total_book_pages,
        )

        for page in ocr_pages:
            page.native_text = native_by_number.get(page.page_number, "")
            page.native_paragraphs = native_text_to_paragraphs(page.native_text)

        # two-stage flagging: accept repeated high-confidence tokens
        stats = defaultdict(lambda: [0, 0.0])
        for page in ocr_pages:
            for w in page.words:
                tok = _alpha(w.text)
                if len(tok) >= 3:
                    stats[tok][0] += 1
                    stats[tok][1] += w.conf
        accepted = {
            tok for tok, (c, s) in stats.items()
            if c >= config.PROPER_NOUN_MIN_OCCURRENCES
            and s / c >= config.PROPER_NOUN_MIN_CONF
        }
        print(f"Accepted {len(accepted)} repeated proper-noun/domain tokens.")

        for page in ocr_pages:
            flag_page_words(page, min_confidence, spell, auto_correct, accepted)
    else:
        print("OCR skipped (ocr_report=off).")

    # ------------------------------------------------------------------
    # Reports
    # ------------------------------------------------------------------
    if ocr_pages:
        print("Building comparison report...")
        build_report(
            pages=ocr_pages,
            output_path=report_html,
            source=chosen_source,
            min_confidence=min_confidence,
            scanned=scanned,
            title=title,
        )
        print("Writing low-confidence CSV...")
        write_low_conf_csv(
            pages=ocr_pages,
            output_path=low_csv,
            min_confidence=min_confidence,
        )
    else:
        print("No OCR report generated.")

    # ------------------------------------------------------------------
    # EPUB
    # ------------------------------------------------------------------
    print("Building EPUB...")

    if chosen_source == "native" and not scanned:
        rich_pages = extract_rich_pages(input_pdf, page_numbers=selected)

        # plate/garbage page filtering
        ocr_word_counts = {p.page_number: len(p.words) for p in ocr_pages}
        kept = []
        for page in rich_pages:
            native_words = len(page.raw_text.split())
            ocr_words = ocr_word_counts.get(page.page_number, -1)
            if text_quality_score(page) < config.GARBAGE_QUALITY_THRESHOLD:
                continue
            if ocr_words == 0 and native_words < config.ILLUSTRATION_MAX_NATIVE_WORDS:
                continue
            kept.append(page)
        rich_pages = kept

        min_rep = 5 if len(rich_pages) >= 15 else max(2, len(rich_pages) // 3)
        header_texts, footer_texts = detect_headers_footers(
            rich_pages, min_repeats=min_rep
        )
        print(f"Detected {len(header_texts)} repeated headers, "
              f"{len(footer_texts)} repeated footers.")

        content = build_structured_content(
            rich_pages,
            header_texts=header_texts,
            footer_texts=footer_texts,
        )

        if not content:
            print("Structured extraction empty; using native paragraphs.")
            content = _native_fallback_content(native_pages, selected)
    elif ocr_pages:
        content = []
        for page in ocr_pages:
            paragraphs = page.paragraphs or page.native_paragraphs
            for paragraph in paragraphs:
                content.append({
                    "type": "paragraph",
                    "text": paragraph,
                    "page": page.page_number,
                })
    else:
        content = _native_fallback_content(native_pages, selected)

    print(f"Structured content items: {len(content)}")

    build_epub_from_content(
        title=title,
        content=content,
        output_path=output_epub,
        language=spell_language or "en",
        insert_page_markers=config.INSERT_PAGE_MARKERS,
    )

    return {
        "epub": output_epub,
        "report": report_html if ocr_pages else None,
        "csv": low_csv if ocr_pages else None,
        "source": chosen_source,
    }