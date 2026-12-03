@echo off
setlocal
cd /d "%~dp0"
py -m pip install -r requirements.txt
if errorlevel 1 goto :fail
py -m PyInstaller --noconfirm --clean --onefile --windowed --name FileEncoder --icon "assets\FileEncoder.ico" --add-data "frontend;frontend" --collect-all webview --hidden-import crypto_utils --collect-submodules core main.py
if errorlevel 1 goto :fail
echo SUCCESS: dist\FileEncoder.exe
pause
exit /b 0
:fail
echo BUILD FAILED
pause
exit /b 1
