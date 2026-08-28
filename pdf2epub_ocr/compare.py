import html
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import List, Tuple

from . import config
from .models import PageOcr

WORD_RE = re.compile(r"\w+", re.UNICODE)


def tokenize_words(text: str) -> List[str]:
    """
    Tokenize text into words only.

    Punctuation is ignored for word comparison.
    """
    return WORD_RE.findall(text or "")


def _escaped_join(words: List[str]) -> str:
    if not words:
        return ""

    return html.escape(" ".join(words), quote=False)


def compare_page(native_text: str, ocr_text: str) -> Tuple[float, int, str]:
    """
    Compare native PDF text vs OCR text word-by-word.

    Returns:
        similarity ratio,
        mismatch count,
        HTML diff snippet
    """
    native_words = tokenize_words(native_text)
    ocr_words = tokenize_words(ocr_text)

    if not native_words and not ocr_words:
        return 1.0, 0, "<p class='muted'>No text detected.</p>"

    if not native_words:
        return (
            0.0,
            len(ocr_words),
            f"<p><ins>{_escaped_join(ocr_words)}</ins></p>"
        )

    if not ocr_words:
        return (
            0.0,
            len(native_words),
            f"<p><del>{_escaped_join(native_words)}</del></p>"
        )

    matcher = SequenceMatcher(
        None,
        native_words,
        ocr_words,
        autojunk=False
    )

    opcodes = matcher.get_opcodes()

    mismatch_count = 0
    parts = []

    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            parts.append(_escaped_join(native_words[i1:i2]))

        elif tag == "replace":
            mismatch_count += max(i2 - i1, j2 - j1)
            parts.append(
                f"<del>{_escaped_join(native_words[i1:i2])}</del>"
                f"<ins>{_escaped_join(ocr_words[j1:j2])}</ins>"
            )

        elif tag == "delete":
            mismatch_count += i2 - i1
            parts.append(
                f"<del>{_escaped_join(native_words[i1:i2])}</del>"
            )

        elif tag == "insert":
            mismatch_count += j2 - j1
            parts.append(
                f"<ins>{_escaped_join(ocr_words[j1:j2])}</ins>"
            )

    diff_html = "<p>" + " ".join(part for part in parts if part) + "</p>"

    return matcher.ratio(), mismatch_count, diff_html


REPORT_CSS = """
body {
    font-family: Segoe UI, Arial, sans-serif;
    margin: 24px;
    background: #fafafa;
    color: #222;
}

h1, h2, h3 {
    color: #111;
}

table {
    border-collapse: collapse;
    width: 100%;
    background: white;
    margin-bottom: 24px;
}

th, td {
    border: 1px solid #ccc;
    padding: 6px 10px;
    text-align: left;
    vertical-align: top;
}

th {
    background: #f0f0f0;
}

del {
    color: #b00000;
    background: #ffe5e5;
    text-decoration: line-through;
}

ins {
    color: #007a00;
    background: #e5ffe5;
    text-decoration: none;
}

.muted {
    color: #666;
}

.good {
    color: #0a7a0a;
    font-weight: bold;
}

.medium {
    color: #b26b00;
    font-weight: bold;
}

.bad {
    color: #c00000;
    font-weight: bold;
}
"""


def build_report(
    pages: List[PageOcr],
    output_path: Path,
    source: str,
    min_confidence: float,
    scanned: bool,
    title: str,
) -> None:
    """
    Build HTML report containing:
      - summary
      - page comparison table
      - word diff for first DIFF_HTML_MAX_PAGES pages
      - suspicious/low-confidence words
    """
    summary_rows = []
    detail_sections = []
    low_words_rows = []

    low_word_limit = config.LOW_CONF_HTML_MAX_ROWS
    low_word_limit_reached = False

    for index, page in enumerate(pages):
        if page.native_text.strip():
            ratio, mismatch, diff_html = compare_page(
                page.native_text,
                page.ocr_text
            )
            ratio_text = f"{ratio:.2%}"
            mismatch_text = str(mismatch)
        else:
            ratio = None
            mismatch = None
            ratio_text = "N/A"
            mismatch_text = "N/A"
            diff_html = (
                "<p class='muted'>"
                "No embedded native text on this page. "
                "It appears to be scanned. OCR confidence and spellcheck "
                "are the main reliability signals."
                "</p>"
            )

        if ratio is None:
            ratio_class = ""
        elif ratio >= 0.95:
            ratio_class = "good"
        elif ratio >= 0.80:
            ratio_class = "medium"
        else:
            ratio_class = "bad"

        summary_rows.append(
            "<tr>"
            f"<td>{page.page_number}</td>"
            f"<td>{len(page.native_text.split())}</td>"
            f"<td>{len(page.ocr_text.split())}</td>"
            f"<td class='{ratio_class}'>{ratio_text}</td>"
            f"<td>{mismatch_text}</td>"
            "</tr>"
        )

        if index < config.DIFF_HTML_MAX_PAGES:
            detail_sections.append(
                f"<h2>Page {page.page_number}</h2>\n{diff_html}"
            )

        if not low_word_limit_reached:
            for word in page.words:
                if word.conf < min_confidence or "unknown_word" in word.flags:
                    low_words_rows.append(
                        "<tr>"
                        f"<td>{page.page_number}</td>"
                        f"<td>{html.escape(word.text)}</td>"
                        f"<td>{word.conf:.1f}</td>"
                        f"<td>{html.escape(', '.join(word.flags))}</td>"
                        f"<td>{html.escape(word.corrected or '')}</td>"
                        "</tr>"
                    )

                    if len(low_words_rows) >= low_word_limit:
                        low_word_limit_reached = True
                        break

    html_parts = []

    html_parts.append("<html>")
    html_parts.append("<head>")
    html_parts.append("<meta charset='utf-8'>")
    html_parts.append("<title>OCR Comparison Report</title>")
    html_parts.append(f"<style>{REPORT_CSS}</style>")
    html_parts.append("</head>")
    html_parts.append("<body>")

    html_parts.append("<h1>OCR Comparison Report</h1>")
    html_parts.append(f"<p><strong>Title:</strong> {html.escape(title)}</p>")
    html_parts.append(f"<p><strong>Pages processed:</strong> {len(pages)}</p>")
    html_parts.append(f"<p><strong>Text source used:</strong> {html.escape(source)}</p>")
    html_parts.append(
        f"<p><strong>Scanned PDF detected:</strong> {'yes' if scanned else 'no'}</p>"
    )
    html_parts.append(
        f"<p><strong>Minimum OCR confidence:</strong> {min_confidence}</p>"
    )

    html_parts.append("<h2>Page Summary</h2>")
    html_parts.append("<table>")
    html_parts.append(
        "<tr>"
        "<th>Page</th>"
        "<th>Native words</th>"
        "<th>OCR words</th>"
        "<th>Similarity</th>"
        "<th>Mismatch tokens</th>"
        "</tr>"
    )
    html_parts.extend(summary_rows)
    html_parts.append("</table>")

    html_parts.append("<h2>Suspicious Words</h2>")

    if low_words_rows:
        html_parts.append(
            f"<p class='muted'>Showing up to {low_word_limit} suspicious words.</p>"
        )
        html_parts.append("<table>")
        html_parts.append(
            "<tr>"
            "<th>Page</th>"
            "<th>Word</th>"
            "<th>Confidence</th>"
            "<th>Flags</th>"
            "<th>Suggestion</th>"
            "</tr>"
        )
        html_parts.extend(low_words_rows)
        html_parts.append("</table>")
    else:
        html_parts.append("<p>No suspicious words found.</p>")

    html_parts.append("<h2>Word Diff</h2>")
    html_parts.append(
        "<p class='muted'>"
        f"Full word diff shown for first {config.DIFF_HTML_MAX_PAGES} pages only."
        "</p>"
    )

    if detail_sections:
        html_parts.extend(detail_sections)
    else:
        html_parts.append("<p>No diff available.</p>")

    html_parts.append("</body>")
    html_parts.append("</html>")

    output_path.write_text(
        "\n".join(html_parts),
        encoding="utf-8"
    )


def write_low_conf_csv(
    pages: List[PageOcr],
    output_path: Path,
    min_confidence: float
) -> None:
    """
    Write suspicious words to CSV.
    """
    import csv

    row_count = 0

    with open(output_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)

        writer.writerow([
            "page",
            "word",
            "confidence",
            "flags",
            "suggestion",
        ])

        for page in pages:
            for word in page.words:
                if word.conf < min_confidence or "unknown_word" in word.flags:
                    writer.writerow([
                        page.page_number,
                        word.text,
                        f"{word.conf:.1f}",
                        ",".join(word.flags),
                        word.corrected or "",
                    ])

                    row_count += 1

                    if row_count >= config.LOW_CONF_CSV_MAX_ROWS:
                        return