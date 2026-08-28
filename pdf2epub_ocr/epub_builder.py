"""
EPUB generation with proper headings, paragraphs, block quotes,
and chapters. v7: block quotes rendered with inset margins like the
printed book.
"""

import html
import re
import uuid
from pathlib import Path
from typing import List

from ebooklib import epub

from . import config


DEFAULT_CSS = """
body {
    font-family: Georgia, 'Times New Roman', serif;
    line-height: 1.6;
    margin: 1.5em 1em;
    color: inherit;
}

h1 {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 1.6em;
    margin: 1.2em 0 0.8em 0;
    text-align: center;
    color: inherit;
}

h2 {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 1.35em;
    margin: 1.4em 0 0.6em 0;
    color: inherit;
}

h3 {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 1.12em;
    margin: 1em 0 0.5em 0;
    color: inherit;
}

p {
    margin: 0.55em 0;
    text-align: left;
    color: inherit;
}

/* v7: block quotations — inset on both sides like the original page */
p.quote {
    margin: 0.8em 2.25em;
    text-indent: 0;
    font-size: 0.95em;
    text-align: left;
    color: inherit;
}

p.frontmatter {
    text-align: center;
    color: inherit;
    margin: 0.35em 0;
}

.page-marker {
    font-size: 0.75em;
    color: inherit;
    opacity: 0.6;
    margin: 1.5em 0 0.5em 0;
    text-align: center;
}
"""


CHAPTER_START_RE = re.compile(
    r"^\s*(chapter|part|book|section|appendix)\s+[\dixvxlcdm]+\b"
    r"|^\s*(foreword|preface|introduction|conclusion|epilogue|prologue|"
    r"notes|bibliography|index|glossary|acknowledgments|acknowledgements)\b",
    re.IGNORECASE,
)


def _split_content_into_chapters(
    content: List[dict],
    max_items_per_chapter: int = None,
) -> List[List[dict]]:
    if max_items_per_chapter is None:
        max_items_per_chapter = config.MAX_ITEMS_PER_CHAPTER

    chapters: List[List[dict]] = []
    current: List[dict] = []

    for item in content:
        if (
            current
            and item["type"] == "heading"
            and CHAPTER_START_RE.match(item["text"])
        ):
            chapters.append(current)
            current = [item]
            continue

        current.append(item)

        if (
            len(current) >= max_items_per_chapter
            and item["type"] in ("heading", "subheading")
        ):
            chapters.append(current)
            current = []

    if current:
        chapters.append(current)

    return chapters


def _chapter_title(items: List[dict]) -> str:
    for item in items:
        if item["type"] in ("heading", "title"):
            text = item["text"].strip()
            if text:
                return text[:77] + "..." if len(text) > 80 else text
    first_page = items[0]["page"] if items else 0
    last_page = items[-1]["page"] if items else 0
    if first_page == last_page:
        return f"Page {first_page}"
    return f"Pages {first_page}-{last_page}"


def build_epub_from_content(
    title: str,
    content: List[dict],
    output_path: Path,
    language: str = "en",
    author: str = "",
    insert_page_markers: bool = False,
) -> None:
    book = epub.EpubBook()
    book.set_identifier(str(uuid.uuid4()))
    book.set_title(title)
    book.set_language(language)

    if author:
        book.add_author(author)

    css = epub.EpubItem(
        uid="style",
        file_name="style/default.css",
        media_type="text/css",
        content=DEFAULT_CSS.encode("utf-8"),
    )
    book.add_item(css)

    chapters_list = _split_content_into_chapters(content)
    epub_chapters = []

    for ch_idx, items in enumerate(chapters_list):
        if not items:
            continue

        ch_title = _chapter_title(items)

        parts = []
        last_page = None

        for item in items:
            if (
                insert_page_markers
                and last_page is not None
                and item["page"] != last_page
            ):
                parts.append(
                    f'<div class="page-marker">— {item["page"]} —</div>'
                )
            last_page = item["page"]

            text_escaped = html.escape(item["text"])

            if item["type"] == "heading":
                parts.append(f"<h2>{text_escaped}</h2>")
            elif item["type"] == "subheading":
                parts.append(f"<h3>{text_escaped}</h3>")
            elif item["type"] == "title":
                parts.append(f"<h1>{text_escaped}</h1>")
            elif item["type"] == "frontmatter":
                parts.append(f'<p class="frontmatter">{text_escaped}</p>')
            elif item["type"] == "quote":
                parts.append(f'<p class="quote">{text_escaped}</p>')
            else:
                parts.append(f"<p>{text_escaped}</p>")

        chapter = epub.EpubHtml(
            title=ch_title,
            file_name=f"chapter_{ch_idx + 1:04d}.xhtml",
            lang=language,
        )
        chapter.content = (
            "<html><body>\n" + "\n".join(parts) + "\n</body></html>"
        )
        chapter.add_item(css)

        book.add_item(chapter)
        epub_chapters.append(chapter)

    if not epub_chapters:
        raise RuntimeError("EPUB content is empty; nothing to write.")

    book.toc = epub_chapters
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav"] + epub_chapters

    epub.write_epub(str(output_path), book, {})


def build_epub(
    title: str,
    pages,
    output_path: Path,
    source: str = "ocr",
    language: str = "en",
    pages_per_chapter: int = None,
) -> None:
    if pages_per_chapter is None:
        pages_per_chapter = config.PAGES_PER_EPUB_CHAPTER

    content: List[dict] = []
    for page in pages:
        if source == "native":
            paragraphs = page.native_paragraphs or page.paragraphs
        else:
            paragraphs = page.paragraphs or page.native_paragraphs
        for paragraph in paragraphs:
            content.append({
                "type": "paragraph",
                "text": paragraph,
                "page": page.page_number,
            })

    build_epub_from_content(
        title=title,
        content=content,
        output_path=output_path,
        language=language,
    )