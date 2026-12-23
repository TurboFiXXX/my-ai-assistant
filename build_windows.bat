@echo off
setlocal
cd /d "%~dp0"

 echo [1/4] Checking Python...
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher not found. Install Python 3.11 or 3.12 x64 first.
  pause
  exit /b 1
)

 echo [2/4] Creating build environment...
if not exist .venv py -3.12 -m venv .venv
if errorlevel 1 py -3.11 -m venv .venv
if errorlevel 1 exit /b 1
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto :fail
python -m pip install -r requirements-build.txt
if errorlevel 1 goto :fail

 echo [3/4] Building standalone application...
python -m PyInstaller --noconfirm --clean --windowed --onedir ^
  --name MyAIAssistant ^
  --icon assets\alex.ico ^
  --add-data "assets\alex.ico;assets" ^
  --collect-all PySide6 ^
  --collect-all shiboken6 ^
  --collect-all sounddevice ^
  --collect-all vosk ^
  --hidden-import pypdf ^
  --hidden-import docx ^
  --hidden-import openpyxl ^
  my_ai_assistant_v5_0_backup_update.py
if errorlevel 1 goto :fail

 echo [4/4] Build complete.
echo Application: %~dp0dist\MyAIAssistant\MyAIAssistant.exe
echo Next: compile installer\MyAIAssistant.iss with Inno Setup 6.
pause
exit /b 0

:fail
echo Build failed. Read the error above.
pause
exit /b 1

