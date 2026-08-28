"""
text_clean.py  (v19) - layout/statistics heuristics for book reconstruction.
Universal rules only; nothing book-specific.
v19: jitter-proof paragraph decisions:
  * a new paragraph starts ONLY on strong evidence:
    - previous line ends with . ! ?  AND (real first-line indent OR gap OR prev line short)
    - real indent + vertical gap
    - list marker, heading, body<->quote transition, or vertical gap in quotes/front matter
  * ragged mid-paragraph fragments ALWAYS join (fixes From/these writings/...)
  * short quote tails ALWAYS merge back into the quote (fixes great commanders." / explore.)
"""
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import List, Optional
from . import config
from .pdf_utils import RichPage, TextLine

TEXT_CLEAN_VERSION = "19"

# Real first-line indent must be clearly larger than margin jitter.
INDENT_SPLIT_FRACTION = 0.045

PAGE_NUMBER_RE = re.compile(r"^\s*(page|pg\.?|p\.?)?\s*[ivxlcdm\d]{1,8}\s*$", re.IGNORECASE)
CHAPTER_RE = re.compile(r"^\s*(chapter|part|book|section|appendix)\s+[\dixvxlcdm]+\b", re.IGNORECASE)
ALL_CAPS_HEADING_RE = re.compile(r"^[A-Z][A-Z\s\-']{5,}$")
ENTRY_RE = re.compile(
    r"^\s*(chapter|part|book|section|appendix|foreword|preface|introduction|conclusion|"
    r"epilogue|prologue|notes|bibliography|index|glossary|acknowledgments|acknowledgements)\b",
    re.IGNORECASE)
NUMBER_TOKEN_RE = re.compile(r"^\d{1,4}$")
ROMAN_TOKEN_RE = re.compile(r"^[ivxlcdm]{2,6}$", re.IGNORECASE)
# digits or multi-letter romans only; a single letter+dot (an initial like "W.")
# must NEVER be treated as a list marker.
LIST_MARKER_RE = re.compile(r"^\s*[\(\[]?\s*(?:\d{1,3}|[ivxlcdm]{2,4})\s*[\.\)\:]\s")
MARKER_ONLY_RE = re.compile(r"^\s*\d{1,3}\s*[\.\)\:]?\s*$")
ARCHIVE_STAMP_RE = re.compile(
    r"(digitized by the internet archive|archive\.org/details|kahle\s*/?\s*austin "
    r"foundation|downloaded from|obtained from)", re.IGNORECASE)
FOOTNOTE_STRIP_RE = re.compile(r'([.,"’”])\d{1,2}$')
TERMINAL_CHARS = (".", "!", "?")

def _ends_terminal(t): return t.rstrip().endswith(TERMINAL_CHARS)

def normalize_unicode(text):
    if not text: return ""
    for a, b in [("\u00ad",""),("\ufb00","ff"),("\ufb01","fi"),("\ufb02","fl"),("\ufb03","ffi"),("\ufb04","ffl")]:
        text = text.replace(a, b)
    text = re.sub(r'["“”]{2,}', '"', text)
    text = re.sub(r"'{2,}", '"', text)
    text = re.sub(r"[‘’]{2,}", "’", text)
    text = re.sub(r'"\s+"(?=\w)', '"', text)
    text = re.sub(r"(^|[\s(])'(?=[A-Z][a-z])", r'\1"', text)
    return text

def clean_word(t): return normalize_unicode(t or "").strip()
def clean_paragraph(t): return re.sub(r"\s+", " ", normalize_unicode(t or "")).strip()

def is_page_number(t):
    t = (t or "").strip()
    return bool(t) and bool(PAGE_NUMBER_RE.fullmatch(t))

@dataclass
class LineInfo:
    text: str
    x0: float; y0: float; x1: float; y1: float
    font_size: float
    bold: bool
    page: int
    full_width: bool = False
    indented: bool = False
    para_indent: bool = False
    centered: bool = False
    short_line: bool = False
    narrow: bool = False
    kind: str = "body"

def _percentile(values, pct):
    if not values: return 0.0
    v = sorted(values); k = (len(v)-1)*pct; f = int(k); c = min(f+1, len(v)-1)
    return v[f] if f == c else v[f] + (v[c]-v[f])*(k-f)

def _is_caps_line(t):
    return len(t) < 70 and any(ch.isalpha() for ch in t) and t == t.upper()

def _classify_line(li, body_size):
    t = li.text.strip()
    if not t or is_page_number(t): return "skip"
    if body_size and li.font_size >= body_size*config.HEADING_SIZE_RATIO: return "heading"
    if CHAPTER_RE.match(t) and len(t) < 80: return "heading"
    if li.centered and ALL_CAPS_HEADING_RE.match(t) and len(t) < 80: return "heading"
    if (body_size and li.font_size >= body_size*config.SUBHEADING_SIZE_RATIO
            and li.short_line and (li.bold or li.centered)): return "subheading"
    if (li.bold and li.short_line and len(t) < 70 and body_size
            and li.font_size >= body_size*1.02 and not _ends_terminal(t)): return "subheading"
    return "body"

def _classify_front(li, body_size):
    t = li.text.strip()
    if not t: return "skip"
    if body_size and li.font_size >= body_size*config.HEADING_SIZE_RATIO: return "heading"
    if li.centered and ALL_CAPS_HEADING_RE.match(t) and len(t) < 80: return "heading"
    return "body"

def analyze_page(page, header_texts, footer_texts, front_mode=False):
    raw = sorted(page.all_lines, key=lambda l: (l.block_num, l.line_num))
    infos = [LineInfo(l.text.strip(), l.bbox[0], l.bbox[1], l.bbox[2], l.bbox[3],
                      l.dominant_font_size, l.is_bold, page.page_number)
             for l in raw if l.text.strip()]
    if not infos: return []
    col_left = _percentile([l.x0 for l in infos], 0.10)
    col_right = _percentile([l.x1 for l in infos], 0.90)
    col_width = max(col_right - col_left, 1.0)
    narrow_cand = [l for l in infos
                   if l.x0 >= col_left + config.INDENT_TOLERANCE*col_width
                   and l.x1 <= col_right - config.RIGHT_MARGIN_TOLERANCE*col_width
                   and len(l.text) >= config.QUOTE_MIN_LINE_CHARS]
    has_quote = len(narrow_cand) >= config.QUOTE_MIN_LINES
    q_left = _percentile([l.x0 for l in narrow_cand], 0.10) if has_quote else col_left
    q_right = _percentile([l.x1 for l in narrow_cand], 0.90) if has_quote else col_right
    top_limit = page.height * config.TOP_MARGIN_FRACTION
    bottom_limit = page.height * config.BOTTOM_MARGIN_FRACTION
    body_size = page.body_font_size
    for li in infos:
        li.text = FOOTNOTE_STRIP_RE.sub(r"\1", li.text).strip()
        norm = re.sub(r"\s+", " ", li.text).strip().lower()
        no_digits = re.sub(r"\d+", "", norm).strip()
        li.narrow = (has_quote
                     and li.x0 >= q_left - 0.02*col_width
                     and li.x1 <= col_right - config.RIGHT_MARGIN_TOLERANCE*col_width
                     and len(li.text) >= config.QUOTE_MIN_LINE_CHARS)
        right_ref = q_right if li.narrow else col_right
        left_ref = q_left if li.narrow else col_left
        li.full_width = li.x1 >= right_ref - config.RIGHT_MARGIN_TOLERANCE*col_width
        li.centered = (not li.narrow
                       and abs((li.x0-col_left)-(col_right-li.x1)) <= 0.06*col_width
                       and (li.x1-li.x0) < 0.92*col_width)
        li.indented = (li.x0 >= left_ref + config.INDENT_TOLERANCE*col_width
                       and not li.centered)
        # strong, jitter-proof indent used for paragraph splits
        li.para_indent = (li.x0 >= left_ref + INDENT_SPLIT_FRACTION*col_width
                          and not li.centered)
        li.short_line = not li.full_width
        if norm in header_texts or norm in footer_texts: li.kind = "skip"; continue
        if no_digits and (no_digits in header_texts or no_digits in footer_texts):
            li.kind = "skip"; continue
        if is_page_number(li.text): li.kind = "skip"; continue
        if ARCHIVE_STAMP_RE.search(li.text): li.kind = "skip"; continue
        letters = re.sub(r"[^A-Za-z]", "", li.text)
        if (len(li.text) <= config.STRAY_MAX_LEN and len(letters) <= config.STRAY_MAX_LETTERS
                and not MARKER_ONLY_RE.match(li.text)): li.kind = "skip"; continue
        if not front_mode:
            if li.y0 < top_limit and len(li.text) < 60: li.kind = "skip"; continue
            if li.y1 > bottom_limit and len(li.text) < 60: li.kind = "skip"; continue
        li.kind = _classify_front(li, body_size) if front_mode else _classify_line(li, body_size)
    # merge standalone markers ("2.") into the following line
    for i, li in enumerate(infos):
        if li.kind == "skip" or not MARKER_ONLY_RE.match(li.text): continue
        for j in range(i+1, len(infos)):
            nxt = infos[j]
            if nxt.kind == "skip" or not nxt.text.strip(): continue
            m = li.text.strip(); t = nxt.text
            if m.endswith(".") and t.startswith("."): t = t[1:].lstrip()
            nxt.text = (m + " " + t).strip()
            break
        li.text = ""; li.kind = "skip"
    return [li for li in infos if li.text.strip()]

def text_quality_score(page):
    tokens = []
    for line in page.all_lines: tokens.extend(line.text.split())
    if not tokens: return 0.0
    good = sum(1 for t in tokens if len(re.sub(r"[^A-Za-z']", "", t)) >= 3)
    return good / len(tokens)

def page_is_prose(page, min_words=150, min_long_lines=5):
    words = 0; long_lines = 0
    for l in page.all_lines:
        n = len(l.text.strip().split()); words += n
        if n >= 12: long_lines += 1
    return words >= min_words and long_lines >= min_long_lines

def page_is_toc(page):
    lines = [l for l in page.all_lines if l.text.strip()]
    if len(lines) < config.TOC_MIN_LINES: return False
    number_tokens = caps_entries = entry_lines = 0
    contents_head = False
    top_limit = page.height * config.HEADER_FOOTER_MARGIN_FRACTION
    for line in lines:
        t = line.text.strip()
        if line.bbox[1] < top_limit and "contents" in t.lower(): contents_head = True
        for tok in t.split():
            tok = tok.strip(".,;:()[]'\"")
            if NUMBER_TOKEN_RE.match(tok) or ROMAN_TOKEN_RE.match(tok): number_tokens += 1
        if ENTRY_RE.match(t): entry_lines += 1
        if _is_caps_line(t): caps_entries += 1
        last = t.split()[-1].strip(".,;:()[]'\"") if t.split() else ""
        if NUMBER_TOKEN_RE.match(last) or ROMAN_TOKEN_RE.match(last): number_tokens += 1
    if contents_head and number_tokens >= config.TOC_CONTENTS_MIN_NUMERIC: return True
    if caps_entries >= config.TOC_CAPS_MIN_ENTRIES and number_tokens >= config.TOC_CAPS_MIN_NUMERIC: return True
    if entry_lines >= config.TOC_ENTRY_MIN_ENTRIES and number_tokens >= config.TOC_ENTRY_MIN_NUMERIC: return True
    return False

def _join_line_texts(texts):
    out = ""
    for t in texts:
        t = t.strip()
        if not t: continue
        if not out: out = t; continue
        if out.endswith("-") and t and t[0].islower(): out = out[:-1] + t
        else: out += " " + t
    return out

def join_lines_dehyphenate(lines): return _join_line_texts(lines)

def _merge_heading_into(prev_item, text, font):
    prev_item["text"] = (prev_item["text"] + " " + clean_paragraph(text)).strip()
    prev_item["font_size"] = max(prev_item.get("font_size", 0.0), font)

def _can_merge_heading(prev_item, li):
    if not prev_item or prev_item["type"] not in ("heading", "subheading"): return False
    if prev_item["page"] != li.page: return False
    if abs(prev_item.get("font_size", 0.0) - li.font_size) > config.HEADING_MERGE_FONT_TOLERANCE: return False
    if _ends_terminal(prev_item["text"]): return False
    if len(prev_item["text"]) + len(li.text) > config.HEADING_MERGE_MAX_LEN: return False
    return True

def build_structured_content(pages, header_texts=None, footer_texts=None,
                             front_mode=False, skip_pages=None):
    header_texts = header_texts or set()
    footer_texts = footer_texts or set()
    skip_pages = skip_pages or set()
    content = []
    open_lines = []
    def flush():
        nonlocal open_lines
        if not open_lines: return
        text = clean_paragraph(_join_line_texts([l.text for l in open_lines]))
        first_page = open_lines[0].page
        kind = "quote" if all(l.narrow for l in open_lines) else "paragraph"
        open_lines = []
        if text and not is_page_number(text):
            content.append({"type": kind, "text": text, "page": first_page})
    def last_item(): return content[-1] if content else None
    for page in pages:
        if page.page_number in skip_pages: continue
        if page_is_toc(page): continue
        if not front_mode and text_quality_score(page) < config.GARBAGE_QUALITY_THRESHOLD: continue
        if front_mode and sum(len(l.text.split()) for l in page.all_lines) < 12: continue
        lines = analyze_page(page, header_texts, footer_texts, front_mode)
        heights = [l.y1 - l.y0 for l in lines if (l.y1 - l.y0) > 0]
        med_h = _percentile(heights, 0.5) if heights else 12.0
        prev = None
        for li in lines:
            if li.kind == "skip": continue
            if li.kind in ("heading", "subheading"):
                flush()
                if _can_merge_heading(last_item(), li):
                    _merge_heading_into(last_item(), li.text, li.font_size)
                else:
                    content.append({"type": li.kind, "text": clean_paragraph(li.text),
                                    "page": li.page, "font_size": li.font_size})
                prev = None
                continue
            if (not open_lines and li.short_line and _can_merge_heading(last_item(), li)):
                _merge_heading_into(last_item(), li.text, li.font_size)
                prev = li
                continue
            gap = (prev is not None
                   and (li.y0 - prev.y1) > config.PARAGRAPH_GAP_RATIO * med_h)
            new_para = False
            if not open_lines:
                new_para = True
            else:
                last = open_lines[-1]
                first = open_lines[0]
                hanging = bool(LIST_MARKER_RE.match(first.text))
                last_terminal = _ends_terminal(last.text)
                if li.narrow != last.narrow:
                    # v19 QUOTE-TAIL MERGE: short line after a quote belongs to it
                    if last.narrow and li.short_line:
                        li.narrow = True
                        new_para = False
                    else:
                        new_para = True
                elif LIST_MARKER_RE.match(li.text):
                    new_para = True
                elif hanging:
                    new_para = bool(gap)
                elif front_mode:
                    new_para = bool(gap)
                elif last_terminal and (li.para_indent or gap or last.short_line):
                    new_para = True
                elif li.para_indent and gap:
                    new_para = True
                else:
                    new_para = False   # ragged fragment: join
            if new_para:
                flush(); open_lines = [li]
            else:
                open_lines.append(li)
            prev = li
        if front_mode and open_lines:
            flush()
        elif open_lines and open_lines[-1].short_line and _ends_terminal(open_lines[-1].text):
            flush()
    flush()
    content = _merge_consecutive_headings(content)
    if front_mode:
        content = _group_front_matter(content)
    return content

def _merge_consecutive_headings(content):
    merged = []
    for item in content:
        if (merged and merged[-1]["type"] == "heading"
                and item["type"] in ("heading", "subheading")
                and item["page"] == merged[-1]["page"]
                and abs(merged[-1].get("font_size", 0.0) - item.get("font_size", 0.0))
                <= config.HEADING_MERGE_FONT_TOLERANCE
                and not _ends_terminal(merged[-1]["text"])
                and len(merged[-1]["text"]) + len(item["text"]) <= config.HEADING_MERGE_MAX_LEN):
            new = dict(merged[-1])
            new["text"] = (new["text"] + " " + item["text"]).strip()
            new["font_size"] = max(new.get("font_size", 0.0), item.get("font_size", 0.0))
            merged[-1] = new
        else:
            merged.append(dict(item))
    return merged

def _group_front_matter(content):
    first_body_idx = None
    for i, item in enumerate(content):
        if item["type"] in ("paragraph", "quote") and len(item["text"].split()) >= config.FRONT_MATTER_MIN_BODY_WORDS:
            first_body_idx = i; break
    if first_body_idx is None: return content
    converted = []; title_set = False
    for i, item in enumerate(content):
        if i >= first_body_idx: converted.append(item); continue
        if item["type"] in ("heading", "subheading"):
            if not title_set:
                converted.append({"type": "title", "text": item["text"], "page": item["page"]}); title_set = True
            else:
                converted.append({"type": "frontmatter", "text": item["text"], "page": item["page"]})
        elif item["type"] == "paragraph" and len(item["text"].split()) <= config.FRONT_MATTER_SHORT_LINE_WORDS:
            converted.append({"type": "frontmatter", "text": item["text"], "page": item["page"]})
        else:
            converted.append(item)
    return converted

def detect_headers_footers(pages, margin_fraction=None, min_repeats=None):
    margin_fraction = margin_fraction if margin_fraction is not None else config.HEADER_FOOTER_MARGIN_FRACTION
    min_repeats = min_repeats if min_repeats is not None else config.HEADER_FOOTER_MIN_REPEATS
    hc = Counter(); fc = Counter()
    for page in pages:
        if page.height <= 0: continue
        top_limit = page.height * margin_fraction
        bottom_limit = page.height * (1.0 - margin_fraction)
        for line in page.all_lines:
            text = line.text.strip()
            if not text or len(text) > 120: continue
            norm = re.sub(r"\s+", " ", text).strip().lower()
            no_digits = re.sub(r"\d+", "", norm).strip()
            _, y0, _, y1 = line.bbox
            if y0 < top_limit:
                hc[norm] += 1
                if no_digits: hc[no_digits] += 1
            elif y1 > bottom_limit:
                fc[norm] += 1
                if no_digits: fc[no_digits] += 1
    return ({t for t, c in hc.items() if c >= min_repeats},
            {t for t, c in fc.items() if c >= min_repeats})

def native_text_to_paragraphs(text):
    text = normalize_unicode(text or "").replace("\r\n", "\n")
    paragraphs = []
    for block in re.split(r"\n\s*\n", text):
        lines = [FOOTNOTE_STRIP_RE.sub(r"\1", ln).strip() for ln in block.splitlines() if ln.strip()]
        lines = [ln for ln in lines if ln and not is_page_number(ln) and not ARCHIVE_STAMP_RE.search(ln)]
        if not lines: continue
        p = clean_paragraph(_join_line_texts(lines))
        if p and not is_page_number(p): paragraphs.append(p)
    if not paragraphs and text.strip():
        lines = [ln.strip() for ln in text.splitlines()
                 if ln.strip() and not is_page_number(ln.strip()) and not ARCHIVE_STAMP_RE.search(ln)]
        p = clean_paragraph(_join_line_texts(lines))
        if p and not is_page_number(p): paragraphs.append(p)
    return paragraphs

def build_paragraphs_from_words(words):
    if not words: return []
    pmap = defaultdict(list)
    for w in words: pmap[(w.block_num, w.par_num)].append(w)
    result = []
    for key in sorted(pmap.keys()):
        lmap = defaultdict(list)
        for w in pmap[key]: lmap[w.line_num].append(w)
        line_texts = []
        for ln in sorted(lmap.keys()):
            line = " ".join(w.text for w in sorted(lmap[ln], key=lambda w: w.word_num) if w.text).strip()
            if line and not is_page_number(line): line_texts.append(line)
        p = clean_paragraph(_join_line_texts(line_texts))
        if p and not is_page_number(p): result.append(p)
    return result