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
  --ocr-report auto

echo.
echo Done.
echo EPUB: %OUTPUT%
echo Report folder: %~dpn1.report
echo.
pause