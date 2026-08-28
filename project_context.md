# PROJECT_CONTEXT.md

## Canonical Project Context for `pdf2epub_ocr`

This document is the single master reference for this project.

If another person, AI assistant, or future developer works on this project, they should read this document first.

This document describes:

- what the project does,
- what it does not do,
- the full workflow,
- the file structure,
- all external dependencies,
- installation steps,
- runtime usage,
- configuration options,
- module responsibilities,
- report outputs,
- troubleshooting,
- future improvement plan,
- and the complete source code.

If this document and the code disagree, update this document immediately after changing the code.

---

# 1. Project Overview

## Project name

```text
pdf2epub_ocr
```

## Primary goal

Convert PDF books into EPUB files on Windows 11 with OCR and word-level reliability checking.

The intended workflow is:

```text
PDF book
  → render pages as images
  → OCR with Tesseract
  → extract native PDF text if available
  → compare native text and OCR text word-by-word
  → flag low-confidence and unknown words
  → build cleaned text
  → generate EPUB
  → generate HTML report and CSV problem-word report
```

## Target operating system

Windows 11.

The project may also work on Windows 10 and possibly Linux/macOS, but the main supported environment is Windows 11.

## Primary user experience

The user should be able to drag a PDF onto a batch file:

```text
convert.bat
```

and receive:

```text
book.epub
book.report/report.html
book.report/low_confidence_words.csv
```

---

# 2. Core Product Requirements

## Must do

1. Accept a PDF book as input.
2. OCR scanned pages.
3. Extract embedded/native PDF text if present.
4. Compare native text and OCR text word-by-word when native text exists.
5. Flag low-confidence OCR words.
6. Optionally spellcheck words.
7. Produce an EPUB output.
8. Produce an HTML diagnostic/report file.
9. Produce a CSV file of suspicious words.
10. Work from a one-click batch file.
11. Provide a simple optional GUI.

## Should do

1. Prefer native PDF text when the PDF already has good embedded text.
2. Use OCR text when the PDF appears scanned.
3. Detect page numbers and avoid placing them into normal paragraphs.
4. Join hyphenated line breaks where appropriate.
5. Group OCR output into rough paragraphs.
6. Allow limiting page count for testing.
7. Allow selecting Tesseract language.
8. Allow adjusting OCR confidence threshold.

## Does not guarantee

1. Perfect OCR.
2. Perfect paragraph detection.
3. Perfect heading/chapter detection.
4. Perfect footnote handling.
5. Perfect table handling.
6. Perfect multi-column layout handling.
7. Perfect preservation of original EPUB styling.
8. 100% word accuracy on scanned books without human proofreading.

---

# 3. Important Concept: Word-by-Word Checking

There are two different cases.

## Case A: PDF has embedded/native text

This means the PDF already contains selectable text.

In this case, the project can compare:

```text
native PDF text
```

against

```text
OCR text
```

word-by-word.

This gives a real comparison.

Example:

```text
Native: The quick brown fox
OCR:    The qulck brown fox
```

The report can show:

```text
quick/qulck mismatch
```

## Case B: PDF is scanned image-only

There is no original text.

In this case, true word-by-word verification is impossible unless there is a second trusted source.

The project therefore uses reliability signals:

- OCR confidence,
- spellcheck,
- optional auto-correction,
- low-confidence CSV report.

For scanned books, the output should be reviewed using:

```text
report.html
low_confidence_words.csv
```

---

# 4. High-Level Architecture

```text
User input PDF
     |
     v
main.py or gui.py
     |
     v
pipeline.py
     |
     ├── pdf_utils.py
     |       ├── get PDF title
     |       ├── extract native text pages
     |       ├── detect scanned PDF
     |       └── render pages to images
     |
     ├── ocr_engine.py
     |       └── OCR page image with Tesseract
     |
     ├── text_clean.py
     |       ├── normalize Unicode
     |       ├── remove page numbers
     |       ├── join lines
     |       ├── dehyphenate
     |       └── build paragraphs
     |
     ├── spell.py
     |       └── spellcheck unknown words
     |
     ├── compare.py
     |       ├── compare native text vs OCR text
     |       ├── generate word diff
     |       ├── generate HTML report
     |       └── generate low-confidence CSV
     |
     └── epub_builder.py
             └── build EPUB from paragraphs
```

---

# 5. Detailed Runtime Workflow

When the user runs:

```powershell
python main.py book.pdf book.epub --lang eng
```

the following happens:

## Step 1: Parse arguments

`main.py` parses:

- input PDF,
- output EPUB,
- language,
- DPI,
- minimum confidence,
- max pages,
- source mode,
- spellcheck language,
- spellcheck enable/disable,
- auto-correct flag.

## Step 2: Start pipeline

`main.py` calls:

```python
convert_pdf_to_epub(...)
```

inside:

```text
pdf2epub_ocr/pipeline.py
```

## Step 3: Read PDF metadata

The PDF title is extracted using PyMuPDF.

If PDF metadata title is missing, the file name is used.

## Step 4: Extract native text

All pages, or up to `max_pages`, are extracted using PyMuPDF:

```python
page.get_text("text")
```

## Step 5: Detect scanned PDF

The project estimates whether the PDF is scanned.

Current heuristic:

```text
average native words per page < 20
```

If true, the PDF is considered scanned.

This threshold is inside:

```text
pdf2epub_ocr/pdf_utils.py
```

Function:

```python
is_scanned()
```

## Step 6: Choose EPUB text source

Source mode:

```text
auto
native
ocr
```

If source is `auto`:

```text
if scanned:
    use OCR text
else:
    use native text
```

If source is `native`:

```text
prefer native PDF text
```

If source is `ocr`:

```text
force OCR text
```

Even when native text is used for EPUB, OCR is still run for comparison and reporting.

## Step 7: Initialize spellchecker

If spellcheck is enabled, the project maps Tesseract language to spellcheck language.

Example:

```text
eng → en
fra → fr
deu → de
spa → es
```

Mapping is in:

```text
pdf2epub_ocr/config.py
```

Variable:

```python
SPELLCHECK_LANGUAGE_MAP
```

## Step 8: Render PDF pages to images

Each page is rendered using PyMuPDF at the configured DPI.

Default:

```text
300 DPI
```

Higher DPI improves OCR but is slower.

## Step 9: OCR each page

Tesseract is called through `pytesseract`.

The OCR engine returns word-level data:

- text,
- confidence,
- bounding box,
- block number,
- paragraph number,
- line number,
- word number.

Only Tesseract level 5 tokens are treated as words.

## Step 10: Build OCR paragraphs

OCR words are grouped by:

```text
block_num
par_num
line_num
word_num
```

Then lines are joined.

Hyphenated line breaks are joined when:

```text
line ends with "-"
next line starts with lowercase letter
```

Example:

```text
exam-
ple
```

becomes:

```text
example
```

## Step 11: Flag suspicious words

Each OCR word is checked.

A word is flagged as:

```text
low_confidence
```

if:

```text
word.conf < min_confidence
```

Default:

```text
70.0
```

A word is flagged as:

```text
unknown_word
```

if spellcheck is enabled and the alphabetic token is not known.

If suggestions exist, the first suggestion is stored in:

```python
word.corrected
```

If `--auto-correct` is enabled, low-confidence unknown words may be replaced automatically.

Auto-correction is conservative but still risky. It should not be used blindly for important books.

## Step 12: Rebuild OCR text

After possible corrections, OCR text and paragraphs are rebuilt.

## Step 13: Compare native and OCR text

Comparison is done word-by-word using Python `difflib.SequenceMatcher`.

Punctuation is ignored for comparison because the goal is word checking.

Comparison output includes:

- similarity ratio,
- mismatch token count,
- HTML diff.

The diff uses:

```html
<del>native word</del>
<ins>OCR word</ins>
```

## Step 14: Write HTML report

The report contains:

- project title,
- page count,
- selected source,
- scanned detection result,
- page summary table,
- suspicious words table,
- word diff for first N pages.

Default diff page limit:

```text
100 pages
```

Config:

```python
DIFF_HTML_MAX_PAGES
```

## Step 15: Write low-confidence CSV

CSV columns:

```text
page
word
confidence
flags
suggestion
```

Default max rows:

```text
20000
```

Config:

```python
LOW_CONF_CSV_MAX_ROWS
```

## Step 16: Build EPUB

The EPUB builder groups pages into chapters.

Default:

```text
10 pages per EPUB chapter
```

Config:

```python
PAGES_PER_EPUB_CHAPTER
```

Each page gets a heading:

```html
<h2>Page X</h2>
```

Each paragraph becomes:

```html
<p>...</p>
```

---

# 6. Project File Structure

```text
pdf2epub_ocr/
│
├── main.py
├── gui.py
├── requirements.txt
├── install.ps1
├── convert.bat
├── README.md
├── PROJECT_CONTEXT.md
│
└── pdf2epub_ocr/
    ├── __init__.py
    ├── config.py
    ├── models.py
    ├── pdf_utils.py
    ├── ocr_engine.py
    ├── text_clean.py
    ├── spell.py
    ├── compare.py
    ├── epub_builder.py
    └── pipeline.py
```

---

# 7. External Dependencies

## Python dependencies

```text
PyMuPDF
Pillow
pytesseract
ebooklib
pyspellchecker
lxml
```

## System dependencies

### Tesseract OCR

Required for OCR.

Windows installer:

```text
https://github.com/UB-Mannheim/tesseract/wiki
```

Default path:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

### Tesseract language data

English is usually included as:

```text
eng
```

Other languages require matching traineddata files.

Examples:

```text
eng = English
fra = French
deu = German
spa = Spanish
ita = Italian
por = Portuguese
tur = Turkish
rus = Russian
```

---

# 8. Installation Instructions

## 8.1 Install Python

Install Python 3.10 or newer.

Check:

```powershell
python --version
```

## 8.2 Install Tesseract OCR

Using winget:

```powershell
winget install UB-Mannheim.TesseractOCR
```

Or manually from:

```text
https://github.com/UB-Mannheim/tesseract/wiki
```

Check:

```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --version
```

## 8.3 Create project virtual environment

From project root:

```powershell
cd C:\pdf2epub_ocr
powershell -ExecutionPolicy Bypass -File install.ps1
```

The installer creates:

```text
.venv
```

and installs:

```text
requirements.txt
```

---

# 9. Usage Instructions

## 9.1 One-click conversion

Drag a PDF onto:

```text
convert.bat
```

Output:

```text
same_folder/book.epub
same_folder/book.report/report.html
same_folder/book.report/low_confidence_words.csv
```

## 9.2 Command line

Activate environment:

```powershell
cd C:\pdf2epub_ocr
.venv\Scripts\Activate.ps1
```

Basic:

```powershell
python main.py "C:\books\book.pdf" "C:\books\book.epub" --lang eng
```

Test first 5 pages:

```powershell
python main.py "C:\books\book.pdf" "C:\books\book.epub" --lang eng --max-pages 5
```

Force OCR source:

```powershell
python main.py "C:\books\book.pdf" "C:\books\book.epub" --source ocr
```

Prefer native text:

```powershell
python main.py "C:\books\book.pdf" "C:\books\book.epub" --source native
```

Disable spellcheck:

```powershell
python main.py "C:\books\book.pdf" "C:\books\book.epub" --no-spellcheck
```

Enable automatic correction:

```powershell
python main.py "C:\books\book.pdf" "C:\books\book.epub" --auto-correct
```

## 9.3 GUI

```powershell
python gui.py
```

GUI fields:

- Input PDF,
- Output EPUB,
- Language.

GUI uses:

```text
DPI = config.DPI
source = auto
spellcheck = enabled
auto_correct = disabled
```

---

# 10. Configuration Reference

Configuration file:

```text
pdf2epub_ocr/config.py
```

## `DEFAULT_LANGUAGE`

Default Tesseract language.

Default:

```python
"eng"
```

## `SPELLCHECK_LANGUAGE`

Default spellcheck language if mapping fails.

Default:

```python
"en"
```

## `DPI`

OCR image resolution.

Default:

```python
300
```

Recommended:

```text
300 for books
200 for faster tests
```

## `MIN_CONFIDENCE`

Words below this confidence are flagged.

Default:

```python
70.0
```

## `TESSERACT_CMD`

Full path to Tesseract executable.

Default:

```python
None
```

If `None`, the project tries:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

then tries system PATH.

## `TESSERACT_CONFIG`

Tesseract config.

Default:

```python
"--oem 3 --psm 3"
```

Meaning:

```text
--oem 3 = default OCR engine mode
--psm 3 = fully automatic page segmentation, no OSD
```

## `MAX_PAGES`

Limit number of processed pages.

Default:

```python
None
```

Useful test value:

```python
10
```

## `PAGES_PER_EPUB_CHAPTER`

Number of PDF pages grouped into one EPUB chapter.

Default:

```python
10
```

## `DIFF_HTML_MAX_PAGES`

Maximum pages for full word-diff HTML.

Default:

```python
100
```

This prevents huge reports.

## `LOW_CONF_CSV_MAX_ROWS`

Maximum suspicious words written to CSV.

Default:

```python
20000
```

## `LOW_CONF_HTML_MAX_ROWS`

Maximum suspicious words shown in HTML report.

Default:

```python
5000
```

## `SPELLCHECK_LANGUAGE_MAP`

Maps Tesseract language codes to pyspellchecker language codes.

Example:

```python
{
    "eng": "en",
    "fra": "fr",
    "deu": "de",
    "spa": "es",
}
```

---

# 11. Module Responsibilities

## `main.py`

Command-line entry point.

Responsibilities:

- parse CLI arguments,
- resolve input/output paths,
- call pipeline,
- print final result paths.

## `gui.py`

Optional Tkinter GUI.

Responsibilities:

- choose input PDF,
- choose output EPUB,
- choose language,
- run conversion in background thread,
- show success/error messages.

## `pdf2epub_ocr/__init__.py`

Package marker.

Contains version:

```python
__version__ = "0.1.0"
```

## `pdf2epub_ocr/config.py`

Global configuration.

No business logic should be placed here.

## `pdf2epub_ocr/models.py`

Data models.

Main models:

```python
OcrWord
PageOcr
```

### `OcrWord`

Represents one OCR word.

Fields:

```text
text
left
top
width
height
conf
block_num
par_num
line_num
word_num
page
corrected
flags
```

### `PageOcr`

Represents one PDF page.

Fields:

```text
page_number
words
native_text
ocr_text
paragraphs
native_paragraphs
```

## `pdf2epub_ocr/pdf_utils.py`

PDF handling.

Functions:

```python
get_pdf_title()
extract_native_pages()
count_words()
is_scanned()
iter_page_images()
```

## `pdf2epub_ocr/ocr_engine.py`

OCR engine wrapper.

Functions:

```python
configure_tesseract()
ocr_page_image()
```

Responsibilities:

- find Tesseract,
- call pytesseract,
- parse word-level output,
- create `PageOcr`.

## `pdf2epub_ocr/text_clean.py`

Text cleanup.

Functions:

```python
normalize_unicode()
clean_word()
clean_paragraph()
is_page_number()
join_lines_dehyphenate()
native_text_to_paragraphs()
build_paragraphs_from_words()
```

Responsibilities:

- remove soft hyphens,
- normalize ligatures,
- detect page numbers,
- join wrapped lines,
- build rough paragraphs.

## `pdf2epub_ocr/spell.py`

Spellcheck wrapper.

Class:

```python
SpellCheckerService
```

Methods:

```python
known()
suggest()
```

If spellchecker fails to initialize, it disables itself instead of crashing the pipeline.

## `pdf2epub_ocr/compare.py`

Comparison and reporting.

Functions:

```python
tokenize_words()
compare_page()
build_report()
write_low_conf_csv()
```

Responsibilities:

- compare native vs OCR words,
- generate HTML diff,
- generate report summary,
- export suspicious CSV.

## `pdf2epub_ocr/epub_builder.py`

EPUB generation.

Function:

```python
build_epub()
```

Responsibilities:

- create EPUB metadata,
- create CSS,
- group pages into chapters,
- write paragraphs as XHTML,
- write final EPUB file.

## `pdf2epub_ocr/pipeline.py`

Main orchestrator.

Function:

```python
convert_pdf_to_epub()
```

Responsibilities:

- coordinate all modules,
- choose source mode,
- process pages,
- flag words,
- build reports,
- build EPUB.

---

# 12. Output Files

For input:

```text
book.pdf
```

and output:

```text
book.epub
```

the project creates:

```text
book.epub
book.report/report.html
book.report/low_confidence_words.csv
```

## `book.epub`

Final EPUB.

## `book.report/report.html`

Diagnostic report.

Contains:

- page summary,
- native word count,
- OCR word count,
- similarity ratio,
- mismatch tokens,
- suspicious words,
- word diff for limited number of pages.

## `book.report/low_confidence_words.csv`

CSV list of suspicious words.

Columns:

```text
page
word
confidence
flags
suggestion
```

---

# 13. Design Decisions

## Why Tesseract?

Tesseract is free, offline, widely available, and supports many languages.

## Why PyMuPDF?

PyMuPDF is fast and reliable for:

- extracting native text,
- rendering PDF pages to images,
- reading PDF metadata.

## Why pytesseract?

`pytesseract` gives access to Tesseract word-level data, including confidence values.

## Why not Calibre directly?

Calibre can convert PDF to EPUB, but it does not perform OCR on scanned PDFs.

This project generates EPUB from extracted/OCR text so that the OCR/validation step is fully part of the pipeline.

## Why not OCRmyPDF only?

OCRmyPDF is excellent for creating searchable PDFs, but this project needs word-level confidence and custom validation.

OCRmyPDF may be added later as an optional secondary path.

## Why simple EPUB builder?

The built-in EPUB builder is intentionally simple.

It prioritizes:

- reliability,
- debuggability,
- text output.

It does not yet attempt advanced book layout reconstruction.

---

# 14. Known Limitations

## OCR limitations

OCR accuracy depends on:

- scan quality,
- DPI,
- font,
- language,
- page skew,
- noise,
- margins,
- columns,
- old printing.

## Scanned books

For scanned books, no original text exists.

Therefore, automatic word-by-word correctness cannot be guaranteed.

The user should review:

```text
report.html
low_confidence_words.csv
```

## Paragraph detection

Paragraph detection is heuristic.

Tesseract block/paragraph detection is not always correct.

## Headings

The project does not yet reliably detect:

- chapter titles,
- section headings,
- subtitles,
- poetry lines,
- footnotes.

## Headers and footers

Basic page-number filtering exists.

Repeated headers/footers are not yet fully removed.

## Tables

Tables are not structurally detected.

They will usually become linear text.

## Equations

Mathematical equations are not supported.

## Multi-column layouts

Tesseract may handle some multi-column pages, but complex layouts can produce wrong reading order.

---

# 15. Troubleshooting

## Problem: `TesseractNotFoundError`

Solution:

1. Install Tesseract.
2. Check path:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

3. Edit:

```text
pdf2epub_ocr/config.py
```

Set:

```python
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
```

## Problem: `Input PDF not found`

Solution:

Check that the path is quoted:

```powershell
python main.py "C:\My Books\book.pdf" "C:\My Books\book.epub"
```

## Problem: EPUB is empty

Possible causes:

- PDF is image-only and OCR failed,
- language pack missing,
- DPI too low,
- pages are blank,
- Tesseract cannot read the page.

Diagnosis:

1. Open:

```text
book.report/report.html
```

2. Check OCR word count per page.
3. Check suspicious words.
4. Test with:

```powershell
--max-pages 5
```

## Problem: OCR is very slow

Solution:

Use lower DPI for testing:

```powershell
python main.py book.pdf book.epub --dpi 200 --max-pages 10
```

For final conversion, 300 DPI is recommended.

## Problem: Too many unknown words

Possible causes:

- wrong language,
- old typography,
- proper nouns,
- technical terms,
- poor scan quality.

Solution:

Check language:

```powershell
--lang eng
```

For French:

```powershell
--lang fra
```

For German:

```powershell
--lang deu
```

## Problem: Spellchecker fails

The project disables spellcheck automatically if the spellcheck language is unavailable.

This should not stop conversion.

## Problem: Huge report file

The project limits diff output and suspicious-word output.

If still too large, reduce:

```python
DIFF_HTML_MAX_PAGES
LOW_CONF_HTML_MAX_ROWS
LOW_CONF_CSV_MAX_ROWS
```

in:

```text
pdf2epub_ocr/config.py
```

## Problem: EPUB has page headings but poor chapters

This is expected in the current version.

Future improvement:

- detect headings,
- detect chapter starts,
- generate proper EPUB TOC.

---

# 16. Testing Procedure

When modifying the project, test in this order.

## Test 1: Help

```powershell
python main.py --help
```

Expected:

CLI help is shown.

## Test 2: Small conversion

```powershell
python main.py sample.pdf sample.epub --max-pages 3
```

Expected:

- no crash,
- EPUB created,
- report created.

## Test 3: Native PDF

Use a PDF with selectable text.

Expected:

```text
source auto chooses native
report shows high similarity
```

## Test 4: Scanned PDF

Use a scanned PDF.

Expected:

```text
source auto chooses ocr
report says scanned PDF detected: yes
low-confidence words may appear
```

## Test 5: GUI

```powershell
python gui.py
```

Expected:

- file browser works,
- conversion runs,
- success message shows output paths.

---

# 17. Future Improvement Plan

## Phase 1: Better text cleanup

Add:

- repeated header removal,
- repeated footer removal,
- page number removal by position,
- better hyphenation handling,
- paragraph merging.

## Phase 2: Better structure detection

Add:

- heading detection using font size,
- chapter detection,
- TOC generation,
- footnote detection.

## Phase 3: Better OCR verification

Add:

- second OCR engine,
- PaddleOCR,
- EasyOCR,
- consensus scoring,
- language model checking.

## Phase 4: Manual review GUI

Add:

- low-confidence word review screen,
- side-by-side page image and text,
- one-click correction,
- regenerate EPUB after corrections.

## Phase 5: Better EPUB generation

Add:

- Markdown intermediate format,
- Pandoc export,
- better CSS,
- metadata editor,
- cover extraction.

## Phase 6: Accuracy benchmarking

Add:

- ground-truth pages,
- word error rate,
- character error rate,
- OCR engine comparison reports.

---

# 18. Instructions for AI Assistants

If you are an AI assistant working on this project, follow these rules.

## Rule 1: Preserve the pipeline contract

`pipeline.py` must continue to return:

```python
{
    "epub": Path,
    "report": Path,
    "csv": Path,
    "source": str,
}
```

## Rule 2: Do not remove report generation

The HTML report and CSV are core reliability features.

## Rule 3: Keep Windows paths safe

Always use:

```python
Path
```

and quote paths in shell scripts.

## Rule 4: Keep external tools optional where possible

If spellcheck fails, disable it gracefully.

If Tesseract is missing, show a clear error.

## Rule 5: Do not silently destroy text

Auto-correction must be optional and clearly flagged.

## Rule 6: Update this document

If architecture, config, CLI arguments, file structure, or output files change, update this `PROJECT_CONTEXT.md` file.

---

# 19. Complete Source Code

The complete current source code is included below.

---

## File: `requirements.txt`

```txt
PyMuPDF>=1.24.0
Pillow>=10.0.0
pytesseract>=0.3.10
ebooklib>=0.18
pyspellchecker>=0.8.1
lxml>=5.0.0
```

---

## File: `install.ps1`

```powershell
Write-Host "Creating Python virtual environment..." -ForegroundColor Green

python -m venv .venv

Write-Host "Activating virtual environment..." -ForegroundColor Green

& ".venv\Scripts\Activate.ps1"

Write-Host "Upgrading pip..." -ForegroundColor Green

python -m pip install --upgrade pip

Write-Host "Installing Python dependencies..." -ForegroundColor Green

pip install -r requirements.txt

Write-Host ""
Write-Host "Installation finished." -ForegroundColor Green
Write-Host ""
Write-Host "Next step:" -ForegroundColor Yellow
Write-Host "Install Tesseract OCR if you have not already." -ForegroundColor Yellow
Write-Host "Default Windows path: C:\Program Files\Tesseract-OCR\tesseract.exe" -ForegroundColor Yellow
```

---

## File: `convert.bat`

```bat
@echo off
setlocal

if "%~1"=="" (
    echo Drag a PDF file onto this batch file.
    pause
    exit /b 1
)

set "INPUT=%~1"
set "OUTPUT=%~dpn1.epub"

call "%~dp0.venv\Scripts\activate.bat"

python "%~dp0main.py" ^
  "%INPUT%" ^
  "%OUTPUT%" ^
  --lang eng ^
  --source auto ^
  --dpi 300 ^
  --min-confidence 70

echo.
echo Done.
echo EPUB: %OUTPUT%
echo Report folder: %~dpn1.report
echo.

pause
```

---

## File: `README.md`

```markdown
# PDF to EPUB OCR Converter

This project converts PDF books to EPUB using OCR.

It can:

- OCR scanned PDF pages using Tesseract.
- Extract embedded PDF text if it exists.
- Compare embedded text vs OCR text word-by-word.
- Flag low-confidence OCR words.
- Spellcheck unknown words.
- Generate an EPUB.
- Generate an HTML comparison/report file.
- Generate a CSV file of suspicious words.

## Requirements

Install these on Windows:

1. Python 3.10 or newer
2. Tesseract OCR
3. Tesseract language files, for example `eng`

You can install Tesseract from:

https://github.com/UB-Mannheim/tesseract/wiki

Default install path:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

## Setup

Open PowerShell in this folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

## One-click convert

Drag a PDF onto:

```text
convert.bat
```

Or run:

```powershell
.venv\Scripts\Activate.ps1
python main.py "C:\books\mybook.pdf" "C:\books\mybook.epub" --lang eng
```

## GUI

```powershell
.venv\Scripts\Activate.ps1
python gui.py
```

## Notes

- OCR is never 100% perfect.
- For scanned books, review `report.html` and `low_confidence_words.csv`.
- For PDFs with embedded text, the converter compares embedded text with OCR text.
- Use only on books you have the legal right to convert.
```

---

## File: `main.py`

```python
import argparse
from pathlib import Path

from pdf2epub_ocr import config
from pdf2epub_ocr.pipeline import convert_pdf_to_epub


def main():
    parser = argparse.ArgumentParser(
        description="Convert PDF books to EPUB using OCR and word-level checking."
    )

    parser.add_argument(
        "input_pdf",
        help="Input PDF file"
    )

    parser.add_argument(
        "output_epub",
        nargs="?",
        default=None,
        help="Output EPUB file. If omitted, uses input file name with .epub extension."
    )

    parser.add_argument(
        "--lang",
        default=config.DEFAULT_LANGUAGE,
        help="Tesseract language code, e.g. eng, fra, deu, spa"
    )

    parser.add_argument(
        "--dpi",
        type=int,
        default=config.DPI,
        help="Render DPI for OCR. Higher is better but slower. 300 is recommended."
    )

    parser.add_argument(
        "--min-confidence",
        type=float,
        default=config.MIN_CONFIDENCE,
        help="Minimum OCR word confidence before flagging as suspicious."
    )

    parser.add_argument(
        "--max-pages",
        type=int,
        default=config.MAX_PAGES,
        help="Limit number of pages to process. Useful for testing."
    )

    parser.add_argument(
        "--source",
        choices=["auto", "native", "ocr"],
        default="auto",
        help=(
            "auto = use native PDF text if available, otherwise OCR. "
            "native = prefer native PDF text. "
            "ocr = force OCR text for EPUB."
        )
    )

    parser.add_argument(
        "--spellcheck-lang",
        default=None,
        help="Spellcheck language code, e.g. en, fr, de, es. Defaults from --lang."
    )

    parser.add_argument(
        "--no-spellcheck",
        action="store_true",
        help="Disable spellchecking."
    )

    parser.add_argument(
        "--auto-correct",
        action="store_true",
        help=(
            "Automatically replace low-confidence unknown words with the best "
            "spellcheck suggestion. Use carefully."
        )
    )

    args = parser.parse_args()

    input_pdf = Path(args.input_pdf).resolve()

    if args.output_epub:
        output_epub = Path(args.output_epub).resolve()
    else:
        output_epub = input_pdf.with_suffix(".epub")

    if not input_pdf.exists():
        raise SystemExit(f"Input PDF not found: {input_pdf}")

    result = convert_pdf_to_epub(
        input_pdf=input_pdf,
        output_epub=output_epub,
        lang=args.lang,
        dpi=args.dpi,
        min_confidence=args.min_confidence,
        max_pages=args.max_pages,
        source=args.source,
        spellcheck_enabled=not args.no_spellcheck,
        spellcheck_lang=args.spellcheck_lang,
        auto_correct=args.auto_correct,
    )

    print()
    print("Conversion finished.")
    print(f"EPUB: {result['epub']}")
    print(f"Report: {result['report']}")
    print(f"Low-confidence CSV: {result['csv']}")
    print(f"Text source used: {result['source']}")


if __name__ == "__main__":
    main()
```

---

## File: `gui.py`

```python
import threading
import traceback
from pathlib import Path
from tkinter import Tk, StringVar, filedialog, messagebox
from tkinter.ttk import Button, Entry, Frame, Label

from pdf2epub_ocr import config
from pdf2epub_ocr.pipeline import convert_pdf_to_epub


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF to EPUB OCR Converter")
        self.root.geometry("760x300")

        self.input_path = StringVar()
        self.output_path = StringVar()
        self.lang = StringVar(value=config.DEFAULT_LANGUAGE)

        main = Frame(root, padding=12)
        main.pack(fill="both", expand=True)

        Label(main, text="Input PDF:").grid(row=0, column=0, sticky="w", pady=4)
        Entry(main, textvariable=self.input_path, width=70).grid(
            row=0, column=1, padx=6, pady=4
        )
        Button(main, text="Browse", command=self.choose_input).grid(
            row=0, column=2, pady=4
        )

        Label(main, text="Output EPUB:").grid(row=1, column=0, sticky="w", pady=4)
        Entry(main, textvariable=self.output_path, width=70).grid(
            row=1, column=1, padx=6, pady=4
        )
        Button(main, text="Browse", command=self.choose_output).grid(
            row=1, column=2, pady=4
        )

        Label(main, text="Language:").grid(row=2, column=0, sticky="w", pady=4)
        Entry(main, textvariable=self.lang, width=20).grid(
            row=2, column=1, sticky="w", padx=6, pady=4
        )

        self.convert_button = Button(
            main,
            text="Convert",
            command=self.start_conversion
        )
        self.convert_button.grid(row=3, column=1, sticky="w", padx=6, pady=10)

        self.status = Label(main, text="Ready.")
        self.status.grid(row=4, column=0, columnspan=3, sticky="w")

    def choose_input(self):
        path = filedialog.askopenfilename(
            title="Choose PDF",
            filetypes=[("PDF files", "*.pdf")]
        )

        if not path:
            return

        self.input_path.set(path)

        if not self.output_path.get():
            self.output_path.set(str(Path(path).with_suffix(".epub")))

    def choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Save EPUB",
            defaultextension=".epub",
            filetypes=[("EPUB files", "*.epub")]
        )

        if path:
            self.output_path.set(path)

    def start_conversion(self):
        input_pdf = self.input_path.get().strip()
        output_epub = self.output_path.get().strip()

        if not input_pdf:
            messagebox.showerror("Error", "Choose an input PDF file.")
            return

        if not output_epub:
            output_epub = str(Path(input_pdf).with_suffix(".epub"))
            self.output_path.set(output_epub)

        self.convert_button.state(["disabled"])
        self.status.config(text="Converting... this may take a long time.")

        thread = threading.Thread(
            target=self.convert_thread,
            args=(input_pdf, output_epub),
            daemon=True
        )
        thread.start()

    def convert_thread(self, input_pdf, output_epub):
        try:
            result = convert_pdf_to_epub(
                input_pdf=Path(input_pdf),
                output_epub=Path(output_epub),
                lang=self.lang.get().strip() or config.DEFAULT_LANGUAGE,
                dpi=config.DPI,
                min_confidence=config.MIN_CONFIDENCE,
                max_pages=config.MAX_PAGES,
                source="auto",
                spellcheck_enabled=True,
                spellcheck_lang=None,
                auto_correct=False,
            )

            self.root.after(0, self.on_success, result)

        except Exception as error:
            traceback.print_exc()
            self.root.after(0, self.on_error, str(error))

    def on_success(self, result):
        self.convert_button.state(["!disabled"])
        self.status.config(text="Finished.")

        message = (
            "Conversion finished.\n\n"
            f"EPUB:\n{result['epub']}\n\n"
            f"Report:\n{result['report']}\n\n"
            f"Low-confidence CSV:\n{result['csv']}"
        )

        messagebox.showinfo("Success", message)

    def on_error(self, error_message):
        self.convert_button.state(["!disabled"])
        self.status.config(text="Error.")
        messagebox.showerror("Error", error_message)


def main():
    root = Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
```

---

## File: `pdf2epub_ocr/__init__.py`

```python
__version__ = "0.1.0"
```

---

## File: `pdf2epub_ocr/config.py`

```python
# Default Tesseract language.
# Examples:
# eng = English
# fra = French
# deu = German
# spa = Spanish
# ita = Italian
# por = Portuguese
# tur = Turkish
# rus = Russian
DEFAULT_LANGUAGE = "eng"

# Default spellcheck language used by pyspellchecker.
# This is automatically mapped from Tesseract language in most cases.
SPELLCHECK_LANGUAGE = "en"

# OCR render resolution.
# 300 DPI is usually good for books.
# 200 DPI is faster but may be less accurate.
DPI = 300

# Words below this OCR confidence are flagged.
# Tesseract confidence is usually 0 to 100.
MIN_CONFIDENCE = 70.0

# If Tesseract is not in PATH, set full path here.
# Example:
# TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSERACT_CMD = None

# Tesseract page segmentation mode.
# PSM 3 = fully automatic page segmentation, but no OSD.
TESSERACT_CONFIG = "--oem 3 --psm 3"

# Limit pages for testing.
# None means all pages.
MAX_PAGES = None

# How many PDF pages to combine into one EPUB chapter.
PAGES_PER_EPUB_CHAPTER = 10

# To avoid giant HTML reports, full word diff is only written for first N pages.
DIFF_HTML_MAX_PAGES = 100

# Maximum suspicious words written to CSV.
LOW_CONF_CSV_MAX_ROWS = 20000

# Maximum suspicious words shown in HTML report.
LOW_CONF_HTML_MAX_ROWS = 5000

# Mapping from Tesseract language codes to pyspellchecker language codes.
SPELLCHECK_LANGUAGE_MAP = {
    "eng": "en",
    "en": "en",
    "fra": "fr",
    "fr": "fr",
    "deu": "de",
    "de": "de",
    "spa": "es",
    "es": "es",
    "ita": "it",
    "it": "it",
    "por": "pt",
    "pt": "pt",
    "nld": "nl",
    "nl": "nl",
    "tur": "tr",
    "tr": "tr",
    "ron": "ro",
    "ro": "ro",
    "rus": "ru",
    "ru": "ru",
    "ukr": "uk",
    "uk": "uk",
    "pol": "pl",
    "pl": "pl",
    "ara": "ar",
    "ar": "ar",
    "hin": "hi",
    "hi": "hi",
}
```

---

## File: `pdf2epub_ocr/models.py`

```python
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
```

---

## File: `pdf2epub_ocr/pdf_utils.py`

```python
import io
from pathlib import Path
from typing import Generator, List, Optional, Tuple

import fitz
from PIL import Image


def get_pdf_title(pdf_path: Path) -> str:
    """
    Get PDF metadata title. If missing, use file name.
    """
    doc = fitz.open(pdf_path)
    title = doc.metadata.get("title", "")
    doc.close()

    title = (title or "").strip()

    if not title:
        title = pdf_path.stem

    return title


def extract_native_pages(
    pdf_path: Path,
    max_pages: Optional[int] = None
) -> List[str]:
    """
    Extract embedded/native text from each PDF page.
    """
    doc = fitz.open(pdf_path)
    texts = []

    for index, page in enumerate(doc):
        if max_pages is not None and index >= max_pages:
            break

        texts.append(page.get_text("text"))

    doc.close()
    return texts


def count_words(text: str) -> int:
    return len((text or "").split())


def is_scanned(
    native_pages: List[str],
    words_per_page_threshold: int = 20
) -> bool:
    """
    Guess whether PDF is scanned.

    If average native words per page is very low, assume scanned.
    """
    if not native_pages:
        return True

    total_words = sum(count_words(text) for text in native_pages)
    average_words = total_words / len(native_pages)

    return average_words < words_per_page_threshold


def iter_page_images(
    pdf_path: Path,
    dpi: int = 300,
    max_pages: Optional[int] = None
) -> Generator[Tuple[int, Image.Image], None, None]:
    """
    Render PDF pages to PIL images.

    Yields:
        page_index, PIL Image
    """
    doc = fitz.open(pdf_path)

    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)

    for index, page in enumerate(doc):
        if max_pages is not None and index >= max_pages:
            break

        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        png_bytes = pixmap.tobytes("png")

        image = Image.open(io.BytesIO(png_bytes)).convert("RGB")

        yield index, image

    doc.close()
```

---

## File: `pdf2epub_ocr/text_clean.py`

```python
import re
from typing import List

PAGE_NUMBER_RE = re.compile(
    r"^\s*(page|pg\.?|p\.?)?\s*[ivxlcdm\d]{1,8}\s*$",
    re.IGNORECASE
)


def normalize_unicode(text: str) -> str:
    """
    Remove/normalize common problematic Unicode characters.
    """
    if not text:
        return ""

    text = text.replace("\u00ad", "")  # soft hyphen

    # Common ligatures. Add more if needed.
    text = text.replace("\ufb00", "ff")
    text = text.replace("\ufb01", "fi")
    text = text.replace("\ufb02", "fl")
    text = text.replace("\ufb03", "ffi")
    text = text.replace("\ufb04", "ffl")

    return text


def clean_word(text: str) -> str:
    return normalize_unicode(text or "").strip()


def clean_paragraph(text: str) -> str:
    text = normalize_unicode(text or "")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def is_page_number(text: str) -> bool:
    text = (text or "").strip()
    if not text:
        return False

    return bool(PAGE_NUMBER_RE.fullmatch(text))


def join_lines_dehyphenate(lines: List[str]) -> str:
    """
    Join lines into a paragraph.

    If a line ends with a hyphen and next line starts lowercase,
    remove the hyphen and join directly.

    Example:
        exam-
        ple
    becomes:
        example
    """
    if not lines:
        return ""

    result = lines[0].strip()

    for line in lines[1:]:
        line = line.strip()

        if not line:
            continue

        if result.endswith("-") and line and line[0].islower():
            result = result[:-1] + line
        else:
            result += " " + line

    return result


def native_text_to_paragraphs(text: str) -> List[str]:
    """
    Convert native PDF text into rough paragraphs.

    This is heuristic. PDF text extraction does not preserve
    paragraph structure perfectly.
    """
    text = normalize_unicode(text or "")
    text = text.replace("\r\n", "\n")

    paragraphs: List[str] = []

    # First try splitting by blank lines.
    blocks = re.split(r"\n\s*\n", text)

    for block in blocks:
        lines = [
            line.strip()
            for line in block.splitlines()
            if line.strip()
        ]

        lines = [
            line
            for line in lines
            if not is_page_number(line)
        ]

        if not lines:
            continue

        paragraph = join_lines_dehyphenate(lines)
        paragraph = clean_paragraph(paragraph)

        if paragraph and not is_page_number(paragraph):
            paragraphs.append(paragraph)

    # If no blank-line structure found, join whole page.
    if not paragraphs and text.strip():
        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip() and not is_page_number(line.strip())
        ]

        paragraph = join_lines_dehyphenate(lines)
        paragraph = clean_paragraph(paragraph)

        if paragraph and not is_page_number(paragraph):
            paragraphs.append(paragraph)

    return paragraphs


def build_paragraphs_from_words(words) -> List[str]:
    """
    Build paragraphs from OCR word objects.

    The words argument is a list of OcrWord objects.
    """
    if not words:
        return []

    from collections import defaultdict

    paragraph_map = defaultdict(list)

    for word in words:
        key = (word.block_num, word.par_num)
        paragraph_map[key].append(word)

    result: List[str] = []

    for key in sorted(paragraph_map.keys()):
        line_map = defaultdict(list)

        for word in paragraph_map[key]:
            line_map[word.line_num].append(word)

        line_texts: List[str] = []

        for line_number in sorted(line_map.keys()):
            line_words = sorted(
                line_map[line_number],
                key=lambda w: w.word_num
            )

            line = " ".join(
                word.text
                for word in line_words
                if word.text
            )

            line = line.strip()

            if line and not is_page_number(line):
                line_texts.append(line)

        paragraph = join_lines_dehyphenate(line_texts)
        paragraph = clean_paragraph(paragraph)

        if paragraph and not is_page_number(paragraph):
            result.append(paragraph)

    return result
```

---

## File: `pdf2epub_ocr/ocr_engine.py`

```python
import os
import shutil
from typing import Optional

import pytesseract
from pytesseract import Output

from . import config
from .models import OcrWord, PageOcr
from .text_clean import build_paragraphs_from_words, clean_word


def configure_tesseract() -> None:
    """
    Set Tesseract executable path if needed.
    """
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


def ocr_page_image(
    image,
    page_number: int,
    lang: str = "eng",
    tess_config: Optional[str] = None
) -> PageOcr:
    """
    OCR one PIL image and return PageOcr containing words.
    """
    configure_tesseract()

    cfg = tess_config or config.TESSERACT_CONFIG

    data = pytesseract.image_to_data(
        image,
        lang=lang,
        config=cfg,
        output_type=Output.DICT
    )

    words = []

    for i in range(len(data.get("text", []))):
        level = _safe_int(data["level"][i])

        # Tesseract level 5 is word level.
        if level != 5:
            continue

        raw_text = data["text"][i]
        text = clean_word(raw_text)

        if not text:
            continue

        conf = _safe_float(data["conf"][i])

        if conf < 0:
            conf = 0.0

        word = OcrWord(
            text=text,
            left=_safe_int(data["left"][i]),
            top=_safe_int(data["top"][i]),
            width=_safe_int(data["width"][i]),
            height=_safe_int(data["height"][i]),
            conf=conf,
            block_num=_safe_int(data["block_num"][i]),
            par_num=_safe_int(data["par_num"][i]),
            line_num=_safe_int(data["line_num"][i]),
            word_num=_safe_int(data["word_num"][i]),
            page=page_number,
        )

        words.append(word)

    page = PageOcr(
        page_number=page_number,
        words=words,
        ocr_text=" ".join(word.text for word in words),
    )

    page.paragraphs = build_paragraphs_from_words(page.words)

    return page
```

---

## File: `pdf2epub_ocr/spell.py`

```python
from typing import List

from spellchecker import SpellChecker

from . import config


class SpellCheckerService:
    """
    Wrapper around pyspellchecker.
    """

    def __init__(self, language: str = None):
        self.enabled = True
        language = language or config.SPELLCHECK_LANGUAGE

        try:
            self.spell = SpellChecker(language=language)
        except Exception:
            self.spell = None
            self.enabled = False

    def known(self, word: str) -> bool:
        if not self.enabled or not word:
            return True

        return word.lower() in self.spell

    def suggest(self, word: str) -> List[str]:
        if not self.enabled or not word:
            return []

        candidates = self.spell.candidates(word.lower())

        if not candidates:
            return []

        return sorted(candidates)
```

---

## File: `pdf2epub_ocr/compare.py`

```python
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
```

---

## File: `pdf2epub_ocr/epub_builder.py`

```python
import html
import uuid
from pathlib import Path
from typing import List

from ebooklib import epub

from . import config
from .models import PageOcr

DEFAULT_CSS = """
body {
    font-family: Georgia, 'Times New Roman', serif;
    line-height: 1.5;
    margin: 1em;
}

h1, h2, h3 {
    font-family: Segoe UI, Arial, sans-serif;
}

p {
    margin: 0.75em 0;
    text-align: justify;
}
"""


def build_epub(
    title: str,
    pages: List[PageOcr],
    output_path: Path,
    source: str = "ocr",
    language: str = "en",
    pages_per_chapter: int = None,
) -> None:
    """
    Build EPUB from OCR/native paragraphs.

    source:
        native = prefer native PDF paragraphs
        ocr = prefer OCR paragraphs
    """
    if pages_per_chapter is None:
        pages_per_chapter = config.PAGES_PER_EPUB_CHAPTER

    book = epub.EpubBook()

    book.set_identifier(str(uuid.uuid4()))
    book.set_title(title)
    book.set_language(language)

    css = epub.EpubItem(
        uid="style",
        file_name="style/default.css",
        media_type="text/css",
        content=DEFAULT_CSS.encode("utf-8")
    )

    book.add_item(css)

    chapters = []

    for start in range(0, len(pages), pages_per_chapter):
        chunk = pages[start:start + pages_per_chapter]

        if not chunk:
            continue

        content_parts = []

        first_page = chunk[0].page_number
        last_page = chunk[-1].page_number

        for page in chunk:
            if source == "native":
                paragraphs = page.native_paragraphs or page.paragraphs
            else:
                paragraphs = page.paragraphs or page.native_paragraphs

            content_parts.append(f"<h2>Page {page.page_number}</h2>")

            if not paragraphs:
                content_parts.append("<p>[No text detected]</p>")
                continue

            for paragraph in paragraphs:
                escaped = html.escape(paragraph)
                content_parts.append(f"<p>{escaped}</p>")

        chapter = epub.EpubHtml(
            title=f"Pages {first_page}-{last_page}",
            file_name=f"part_{start // pages_per_chapter + 1:04d}.xhtml",
            lang=language
        )

        chapter.content = (
            "<html><body>\n"
            + "\n".join(content_parts)
            + "\n</body></html>"
        )

        chapter.add_item(css)

        book.add_item(chapter)
        chapters.append(chapter)

    book.toc = chapters

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    book.spine = ["nav"] + chapters

    epub.write_epub(str(output_path), book, {})
```

---

## File: `pdf2epub_ocr/pipeline.py`

```python
from pathlib import Path
from typing import Any, Dict, Optional

from . import config
from .compare import build_report, write_low_conf_csv
from .epub_builder import build_epub
from .models import PageOcr
from .ocr_engine import ocr_page_image
from .pdf_utils import (
    extract_native_pages,
    get_pdf_title,
    is_scanned,
    iter_page_images,
)
from .spell import SpellCheckerService
from .text_clean import (
    build_paragraphs_from_words,
    native_text_to_paragraphs,
)


def _spell_language_from_tesseract(
    tesseract_lang: str,
    override: Optional[str] = None
) -> str:
    if override:
        return override

    first = (tesseract_lang or "eng").split("+")[0].strip().lower()

    if first in config.SPELLCHECK_LANGUAGE_MAP:
        return config.SPELLCHECK_LANGUAGE_MAP[first]

    short = first[:3]

    if short in config.SPELLCHECK_LANGUAGE_MAP:
        return config.SPELLCHECK_LANGUAGE_MAP[short]

    return config.SPELLCHECK_LANGUAGE


def flag_page_words(
    page: PageOcr,
    min_confidence: float,
    spell: Optional[SpellCheckerService],
    auto_correct: bool = False
) -> None:
    """
    Flag low-confidence and unknown words.
    Optionally auto-correct very likely misspellings.
    """
    for word in page.words:
        if word.conf < min_confidence:
            word.flags.append("low_confidence")

        token = "".join(
            ch
            for ch in word.text.lower()
            if ch.isalpha()
        )

        if not spell:
            continue

        if not token or len(token) < 3:
            continue

        if spell.known(token):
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


def convert_pdf_to_epub(
    input_pdf: Path,
    output_epub: Path,
    lang: str = config.DEFAULT_LANGUAGE,
    dpi: int = config.DPI,
    min_confidence: float = config.MIN_CONFIDENCE,
    max_pages: Optional[int] = config.MAX_PAGES,
    source: str = "auto",
    spellcheck_enabled: bool = True,
    spellcheck_lang: Optional[str] = None,
    auto_correct: bool = False,
) -> Dict[str, Any]:
    """
    Main conversion pipeline.
    """
    input_pdf = Path(input_pdf).resolve()
    output_epub = Path(output_epub).resolve()

    if not input_pdf.exists():
        raise FileNotFoundError(f"Input PDF not found: {input_pdf}")

    report_dir = output_epub.parent / (output_epub.stem + ".report")
    report_dir.mkdir(parents=True, exist_ok=True)

    report_html = report_dir / "report.html"
    low_csv = report_dir / "low_confidence_words.csv"

    title = get_pdf_title(input_pdf)

    print(f"Input PDF: {input_pdf}")
    print(f"Output EPUB: {output_epub}")
    print(f"Title: {title}")

    native_pages = extract_native_pages(input_pdf, max_pages=max_pages)
    scanned = is_scanned(native_pages)

    print(f"Native text pages extracted: {len(native_pages)}")
    print(f"Scanned PDF detected: {scanned}")

    if source == "auto":
        chosen_source = "ocr" if scanned else "native"
    else:
        chosen_source = source

    print(f"EPUB text source: {chosen_source}")

    spell_language = _spell_language_from_tesseract(lang, spellcheck_lang)

    spell = None

    if spellcheck_enabled:
        print(f"Spellcheck language: {spell_language}")
        spell = SpellCheckerService(language=spell_language)

        if not spell.enabled:
            print("Spellchecker failed to initialize. Continuing without spellcheck.")
            spell = None

    pages = []

    total_pages = len(native_pages)

    for page_index, image in iter_page_images(
        input_pdf,
        dpi=dpi,
        max_pages=max_pages
    ):
        page_number = page_index + 1

        print(f"OCR page {page_number}/{total_pages}")

        page = ocr_page_image(
            image=image,
            page_number=page_number,
            lang=lang
        )

        if page_index < len(native_pages):
            page.native_text = native_pages[page_index]
        else:
            page.native_text = ""

        page.native_paragraphs = native_text_to_paragraphs(page.native_text)

        flag_page_words(
            page=page,
            min_confidence=min_confidence,
            spell=spell,
            auto_correct=auto_correct
        )

        # Rebuild OCR text/paragraphs after possible auto-corrections.
        page.ocr_text = " ".join(word.text for word in page.words)
        page.paragraphs = build_paragraphs_from_words(page.words)

        pages.append(page)

    if not pages:
        raise RuntimeError("No pages were processed.")

    print("Building comparison report...")

    build_report(
        pages=pages,
        output_path=report_html,
        source=chosen_source,
        min_confidence=min_confidence,
        scanned=scanned,
        title=title
    )

    print("Writing low-confidence CSV...")

    write_low_conf_csv(
        pages=pages,
        output_path=low_csv,
        min_confidence=min_confidence
    )

    print("Building EPUB...")

    build_epub(
        title=title,
        pages=pages,
        output_path=output_epub,
        source=chosen_source,
        language=spell_language or "en",
        pages_per_chapter=config.PAGES_PER_EPUB_CHAPTER
    )

    return {
        "epub": output_epub,
        "report": report_html,
        "csv": low_csv,
        "source": chosen_source,
    }
```

---

# 20. Final Notes

This file is the master reference for the project.

When maintaining this project:

1. Read this file first.
2. Preserve the existing pipeline contract.
3. Keep report generation intact.
4. Test with small page limits before full book conversion.
5. Update this file whenever the project changes.