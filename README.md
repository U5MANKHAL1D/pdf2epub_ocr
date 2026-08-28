\# PDF to EPUB OCR Converter



This project converts PDF books to EPUB using OCR.



It can:



\- OCR scanned PDF pages using Tesseract.

\- Extract embedded PDF text if it exists.

\- Compare embedded text vs OCR text word-by-word.

\- Flag low-confidence OCR words.

\- Spellcheck unknown words.

\- Generate an EPUB.

\- Generate an HTML comparison/report file.

\- Generate a CSV file of suspicious words.



\## Requirements



Install these on Windows:



1\. Python 3.10 or newer

2\. Tesseract OCR

3\. Tesseract language files, for example `eng`



You can install Tesseract from:



https://github.com/UB-Mannheim/tesseract/wiki



Default install path:



```text

C:\\Program Files\\Tesseract-OCR\\tesseract.exe

