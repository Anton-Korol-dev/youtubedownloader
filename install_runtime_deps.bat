@echo off
setlocal
set "APP_DIR=%~dp0"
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

if "%PYTHON_EXE%"=="" (
    echo Python was not found. Trying to install it with winget...
    winget install --id Python.Python.3 --source winget -e >nul 2>&1
    if %ERRORLEVEL% neq 0 (
        echo Failed to install Python automatically.
        exit /b 1
    )
    where py >nul 2>&1
    if %ERRORLEVEL%==0 (
        set "PYTHON_EXE=py"
        set "PYTHON_ARGS=-3"
    ) else (
        where python >nul 2>&1
        if %ERRORLEVEL%==0 (
            set "PYTHON_EXE=python"
        ) else (
            echo Python is still unavailable after installation attempt.
            exit /b 1
        )
    )
)

echo Updating runtime dependencies...
if exist "%APP_DIR%requirements-runtime.txt" (
    %PYTHON_EXE% %PYTHON_ARGS% "%APP_DIR%ensure_dependencies.py"
) else (
    %PYTHON_EXE% %PYTHON_ARGS% -m pip install --user --upgrade --disable-pip-version-check --prefer-binary -r "%APP_DIR%requirements.txt"
)
exit /b %ERRORLEVEL%
