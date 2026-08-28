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