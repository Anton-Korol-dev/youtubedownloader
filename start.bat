@echo off
setlocal
cd /d "%~dp0"

echo [START] YouTubeLoaderPro - checking dependencies...
set "PYTHON_EXE="
set "PYTHON_ARGS="

where py >nul 2>&1
if %ERRORLEVEL%==0 (
    set "PYTHON_EXE=py"
    set "PYTHON_ARGS=-3"
) else (
    where python >nul 2>&1
    if %ERRORLEVEL%==0 (
        set "PYTHON_EXE=python"
    )
)

if not "%PYTHON_EXE%"=="" (
    %PYTHON_EXE% %PYTHON_ARGS% "%~dp0ensure_dependencies.py"
    if %ERRORLEVEL% neq 0 (
        echo [START] Warning: dependency check failed. Trying to launch anyway...
    )
) else (
    echo [START] Python not found. Skipping dependency check.
)

if exist "%~dp0YouTubeLoaderPro.exe" (
    start "" "%~dp0YouTubeLoaderPro.exe"
) else if exist "%~dp0dist\YouTubeLoaderPro\YouTubeLoaderPro.exe" (
    start "" "%~dp0dist\YouTubeLoaderPro\YouTubeLoaderPro.exe"
) else if not "%PYTHON_EXE%"=="" (
    echo [START] YouTubeLoaderPro.exe not found. Running from source...
    %PYTHON_EXE% %PYTHON_ARGS% "%~dp0main.py"
) else (
    echo [ERROR] Neither YouTubeLoaderPro.exe nor Python 3 was found.
    pause
    exit /b 1
)

endlocal
