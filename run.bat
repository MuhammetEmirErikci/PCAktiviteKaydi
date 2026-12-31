@echo off
setlocal
cd /d "%~dp0"

set "PYW=pythonw"
if exist ".venv\Scripts\pythonw.exe" set "PYW=.venv\Scripts\pythonw.exe"

where "%PYW%" >nul 2>nul
if errorlevel 1 (
  echo [HATA] Python bulunamadi.
  echo Lutfen https://www.python.org/downloads/ adresinden Python 3.11 veya 3.12 kurun.
  echo Kurulumda "Add python.exe to PATH" secenegini isaretleyin.
  pause
  exit /b 1
)

"%PYW%" -c "import PySide6, psutil" >nul 2>nul
if errorlevel 1 (
  echo Gerekli paketler kuruluyor: PySide6 ve psutil...
  python -m pip install -r requirements.txt
  if errorlevel 1 (
    echo [HATA] Paket kurulumu basarisiz oldu.
    pause
    exit /b 1
  )
)

start "" "%PYW%" "app.py" %*
endlocal
