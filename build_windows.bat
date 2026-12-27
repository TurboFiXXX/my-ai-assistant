@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo My AI Assistant 6.0.0-alpha1
echo Modular build
echo ==========================================

if not exist ".venv\Scripts\python.exe" (
    echo Python virtual environment not found.
    goto :fail
)

call ".venv\Scripts\activate.bat"
if errorlevel 1 goto :fail

echo [1/3] Checking dependencies...
python -m pip install -r requirements-build.txt
if errorlevel 1 goto :fail

echo [2/3] Building modular application...
python -m PyInstaller --noconfirm --clean --distpath "dist_6_0_0_alpha1" --workpath "build_6_0_0_alpha1" MyAIAssistant_v5_2_0_modular.spec
if errorlevel 1 goto :fail

if not exist "dist_6_0_0_alpha1\MyAIAssistant\MyAIAssistant.exe" (
    echo ERROR: EXE was not created.
    goto :fail
)

echo [3/3] Build completed successfully.
echo Application: %~dp0dist_6_0_0_alpha1\MyAIAssistant\MyAIAssistant.exe
echo Next: compile installer\MyAIAssistant.iss
pause
exit /b 0

:fail
echo.
echo BUILD FAILED. Check the errors above.
pause
exit /b 1

