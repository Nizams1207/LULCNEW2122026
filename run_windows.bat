@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Virtual environment .venv belum wujud.
  echo Ikut langkah pemasangan dalam README.md, kemudian jalankan fail ini semula.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" app.py
pause
