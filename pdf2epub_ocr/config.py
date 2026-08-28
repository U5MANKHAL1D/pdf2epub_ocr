"""
Single tuning surface for pdf2epub_ocr.
Edit ONLY this file to experiment with environments/outcomes.
Defaults reproduce current behavior exactly.
"""

# ---------------------------------------------------------------- language --
DEFAULT_LANGUAGE = "eng"          # Tesseract language for OCR pass
SPELLCHECK_LANGUAGE = "en"        # fallback spellcheck language

SPELLCHECK_LANGUAGE_MAP = {
    "eng": "en", "en": "en", "fra": "fr", "fr": "fr",
    "deu": "de", "de": "de", "spa": "es", "es": "es",
    "ita": "it", "it": "it", "por": "pt", "pt": "pt",
    "nld": "nl", "nl": "nl", "tur": "tr", "tr": "tr",
    "ron": "ro", "ro": "ro", "rus": "ru", "ru": "ru",
    "ukr": "uk", "uk": "uk", "pol": "pl", "pl": "pl",
    "ara": "ar", "ar": "ar", "hin": "hi", "hi": "hi",
}

# ------------------------------------------------------------------- OCR ----
OCR_DPI = 300                 # render DPI for OCR (200 = faster, 300 = better)
OCR_WORKERS = 4               # parallel OCR threads
OCR_REPORT = "auto"           # auto | full | off
OCR_SAMPLE_TARGET = 40        # pages sampled in "auto" mode for native books
MIN_CONFIDENCE = 70.0         # below this => low_confidence flag
TESSERACT_CMD = None          # e.g. r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSERACT_CONFIG = "--oem 3 --psm 3"
MAX_PAGES = None              # None = whole book

# ------------------------------------------------- spell-noise reduction ----
PROPER_NOUN_MIN_OCCURRENCES = 3   # repeated N× with high conf => accept
PROPER_NOUN_MIN_CONF = 90.0

# ------------------------------------------------------- page filtering ----
GARBAGE_QUALITY_THRESHOLD = 0.45  # below => plate/garbage page, excluded
ILLUSTRATION_MAX_NATIVE_WORDS = 60  # OCR-empty + native < this => plate

# ------------------------------------------------- layout reconstruction ----
RIGHT_MARGIN_TOLERANCE = 0.03   # fraction of column width = "reaches margin"
INDENT_TOLERANCE = 0.025        # fraction of column width = first-line indent
PARAGRAPH_GAP_RATIO = 1.6       # vertical gap = ratio × median line height
HEADING_SIZE_RATIO = 1.25       # font ≥ body×ratio => heading
SUBHEADING_SIZE_RATIO = 1.12    # font ≥ body×ratio + short => subheading
TOP_MARGIN_FRACTION = 0.06      # body-mode skip zone (top)
BOTTOM_MARGIN_FRACTION = 0.94   # body-mode skip zone (bottom)
STRAY_MAX_LEN = 8               # stray-fragment filter: max chars
STRAY_MAX_LETTERS = 2           # stray-fragment filter: max letters

# ------------------------------------------------------- block quotes ----
QUOTE_MIN_LINES = 3             # min inset lines to trust a quote column
QUOTE_MIN_LINE_CHARS = 30       # min chars for a line to be quote text

# ------------------------------------------------- headings merging ----
HEADING_MERGE_FONT_TOLERANCE = 1.2  # max font diff to merge heading lines
HEADING_MERGE_MAX_LEN = 130         # max merged heading length

# ------------------------------------------------- header/footer ----
HEADER_FOOTER_MARGIN_FRACTION = 0.10
HEADER_FOOTER_MIN_REPEATS = 5

# ------------------------------------------------- TOC-page detection ----
TOC_MIN_LINES = 6
TOC_CONTENTS_MIN_NUMERIC = 2    # "Contents" head + N numeric lines
TOC_CAPS_MIN_ENTRIES = 2        # all-caps chapter lines…
TOC_CAPS_MIN_NUMERIC = 3        # …plus numeric lines
TOC_ENTRY_MIN_ENTRIES = 3       # ENTRY_RE lines…
TOC_ENTRY_MIN_NUMERIC = 4       # …plus numeric lines

# ------------------------------------------------- front matter ----
FRONT_MATTER_MIN_BODY_WORDS = 40   # first paragraph ≥ this ends front matter
FRONT_MATTER_SHORT_LINE_WORDS = 12 # short front-matter lines => frontmatter

# ------------------------------------------------- EPUB output ----
INSERT_PAGE_MARKERS = False     # "— page N —" markers in EPUB
MAX_ITEMS_PER_CHAPTER = 250     # force-split EPUB chapters at this size

# ------------------------------------------------- report limits ----
DIFF_HTML_MAX_PAGES = 100
LOW_CONF_CSV_MAX_ROWS = 20000
LOW_CONF_HTML_MAX_ROWS = 5000