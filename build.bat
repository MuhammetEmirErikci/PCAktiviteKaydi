@echo off
setlocal
cd /d "%~dp0"

echo 1/3 Gerekli paketler kuruluyor...
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
  echo [HATA] Paket kurulumu basarisiz.
  pause
  exit /b 1
)

echo 2/3 Tek dosyalik EXE derleniyor...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name PCAktiviteKaydi --icon=assets\app.ico --add-data "assets;assets" --add-data "pckayit/assets;pckayit/assets" app.py
if errorlevel 1 (
  echo [HATA] Derleme basarisiz.
  pause
  exit /b 1
)

echo 3/3 Tamamlandi: dist\PCAktiviteKaydi.exe
pause
endlocal
