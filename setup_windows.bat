@echo off
setlocal
cd /d "%~dp0"
py -3.11 -m venv .venv
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m ipykernel install --user --name geoterra --display-name "GeoTerra Python"
if errorlevel 1 goto :failed
echo.
echo GeoTerra setup selesai. Jalankan run_windows.bat untuk membuka sistem.
pause
exit /b 0
:failed
echo.
echo Pemasangan gagal. Semak Python 3.11 dan mesej di atas.
pause
exit /b 1
