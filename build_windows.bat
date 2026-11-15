@echo off
setlocal
cd /d "%~dp0"
if not exist crypto_utils.py (
  echo ERROR: Copy your working crypto_utils.py into this folder first.
  pause
  exit /b 1
)
py -m pip install -r requirements.txt
if errorlevel 1 goto :fail
py -m PyInstaller --noconfirm --clean --onefile --windowed --name FileEncoder --icon "assets\FileEncoder.ico" --add-data "frontend;frontend" --collect-all webview --hidden-import crypto_utils main.py
if errorlevel 1 goto :fail
echo.
echo SUCCESS: dist\FileEncoder.exe
pause
exit /b 0
:fail
echo BUILD FAILED. See errors above.
pause
exit /b 1
