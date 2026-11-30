@echo off
setlocal enabledelayedexpansion

echo [BUILD] Starting YouTubeLoaderPro build...
cd /d "%~dp0"

set "PYTHON_CMD="
where py >nul 2>&1
if %ERRORLEVEL%==0 (
    set "PYTHON_CMD=py -3"
) else (
    where python >nul 2>&1
    if %ERRORLEVEL%==0 (
        set "PYTHON_CMD=python"
    )
)

if "%PYTHON_CMD%"=="" (
    echo ERROR: Python 3 is not found in PATH. Install Python 3 and restart this shell.
    exit /b 1
)

echo [BUILD] Using Python: %PYTHON_CMD%

if not exist requirements.txt (
    echo ERROR: requirements.txt not found in %cd%
    exit /b 1
)

echo [BUILD] Upgrading pip...
%PYTHON_CMD% -m pip install --upgrade pip
if %ERRORLEVEL% neq 0 (
    echo ERROR: pip upgrade failed.
    exit /b %ERRORLEVEL%
)

echo [BUILD] Installing required Python packages...
%PYTHON_CMD% -m pip install -r requirements.txt
if %ERRORLEVEL% neq 0 (
    echo ERROR: Installing requirements failed.
    exit /b %ERRORLEVEL%
)

echo [BUILD] Installing PyInstaller...
%PYTHON_CMD% -m pip install pyinstaller
if %ERRORLEVEL% neq 0 (
    echo ERROR: PyInstaller installation failed.
    exit /b %ERRORLEVEL%
)

echo [BUILD] Cleaning previous build artifacts...
if exist build rd /s /q build
if exist dist rd /s /q dist
if exist __pycache__ rd /s /q __pycache__

echo [BUILD] Running PyInstaller with YouTubeLoaderPro.spec...
%PYTHON_CMD% -m PyInstaller YouTubeLoaderPro.spec
if %ERRORLEVEL% neq 0 (
    echo ERROR: PyInstaller build failed.
    exit /b %ERRORLEVEL%
)

echo [BUILD] Build completed successfully.
echo [BUILD] Output directory: %cd%\dist\YouTubeLoaderPro

endlocal
exit /b 0
