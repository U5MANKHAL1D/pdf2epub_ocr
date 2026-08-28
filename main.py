import argparse
from pathlib import Path

from pdf2epub_ocr import config
from pdf2epub_ocr.pdf_utils import parse_page_spec
from pdf2epub_ocr.pipeline import convert_pdf_to_epub


def main():
    parser = argparse.ArgumentParser(
        description="Convert PDF books to EPUB with OCR and word-level checking."
    )
    parser.add_argument("input_pdf")
    parser.add_argument("output_epub", nargs="?", default=None)
    parser.add_argument("--lang", default=config.DEFAULT_LANGUAGE)
    parser.add_argument("--dpi", type=int, default=config.OCR_DPI)
    parser.add_argument("--min-confidence", type=float,
                        default=config.MIN_CONFIDENCE)
    parser.add_argument(
        "--pages", default=None,
        help='Page selection: "20" | "20-40" | "5,10,15". Default: all pages.',
    )
    parser.add_argument("--source", choices=["auto", "native", "ocr"],
                        default="auto")
    parser.add_argument("--spellcheck-lang", default=None)
    parser.add_argument("--no-spellcheck", action="store_true")
    parser.add_argument("--auto-correct", action="store_true")
    parser.add_argument("--ocr-report", choices=["auto", "full", "off"],
                        default=config.OCR_REPORT)
    parser.add_argument("--ocr-workers", type=int,
                        default=getattr(config, "OCR_WORKERS", 4),
                        help="Parallel OCR threads (1-16).")
    args = parser.parse_args()

    input_pdf = Path(args.input_pdf).resolve()
    output_epub = (Path(args.output_epub).resolve()
                   if args.output_epub else input_pdf.with_suffix(".epub"))

    if not input_pdf.exists():
        raise SystemExit(f"Input PDF not found: {input_pdf}")

    try:
        parse_page_spec(args.pages)
    except ValueError as exc:
        raise SystemExit(f"Invalid --pages value: {exc}")

    result = convert_pdf_to_epub(
        input_pdf=input_pdf,
        output_epub=output_epub,
        lang=args.lang,
        dpi=args.dpi,
        min_confidence=args.min_confidence,
        pages=args.pages,
        source=args.source,
        spellcheck_enabled=not args.no_spellcheck,
        spellcheck_lang=args.spellcheck_lang,
        auto_correct=args.auto_correct,
        ocr_report=args.ocr_report,
        ocr_workers=args.ocr_workers,
    )

    print()
    print("Conversion finished.")
    print(f"EPUB: {result['epub']}")
    if result["report"]:
        print(f"Report: {result['report']}")
        print(f"Low-confidence CSV: {result['csv']}")
    print(f"Text source used: {result['source']}")


if __name__ == "__main__":
    main()