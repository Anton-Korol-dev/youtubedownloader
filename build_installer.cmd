@echo off
setlocal

echo [INSTALLER BUILD] Starting...
cd /d "%~dp0" || goto :fail

set "PYTHON_CMD="
set "PYTHON_ARGS="

if exist ".venv\pyvenv.cfg" (
    set "VENV_HOME="
    set "VENV_EXE="
    for /f "usebackq tokens=1* delims==" %%A in (`type ".venv\pyvenv.cfg" ^| findstr /b /r /c:"home *=" /c:"executable *="`) do (
        for /f "tokens=* delims= " %%V in ("%%~B") do (
            if /i "%%A"=="home " set "VENV_HOME=%%V"
            if /i "%%A"=="home" set "VENV_HOME=%%V"
            if /i "%%A"=="executable " set "VENV_EXE=%%V"
            if /i "%%A"=="executable" set "VENV_EXE=%%V"
        )
    )
    if defined VENV_HOME if defined VENV_EXE if exist "%VENV_EXE%" (
        set "PYTHON_CMD=.venv\Scripts\python.exe"
        set "PYTHON_ARGS="
    ) else (
        echo [INSTALLER BUILD] Local venv is broken or missing home Python; falling back to system Python.
    )
)

if "%PYTHON_CMD%"=="" (
    if exist "M:\Programs\Python\Python314\python.exe" (
        set "PYTHON_CMD=M:\Programs\Python\Python314\python.exe"
        set "PYTHON_ARGS="
        "%PYTHON_CMD%" --version >nul 2>&1
        if %ERRORLEVEL% NEQ 0 set "PYTHON_CMD="
    )
)

if "%PYTHON_CMD%"=="" (
    if exist "M:\Programs\Python\Python310\python.exe" (
        set "PYTHON_CMD=M:\Programs\Python\Python310\python.exe"
        set "PYTHON_ARGS="
        "%PYTHON_CMD%" --version >nul 2>&1
        if %ERRORLEVEL% NEQ 0 set "PYTHON_CMD="
    )
)

if "%PYTHON_CMD%"=="" (
    where py >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        set "PYTHON_ARGS=-3.14"
        py %PYTHON_ARGS% --version >nul 2>&1
        if %ERRORLEVEL% EQU 0 (
            set "PYTHON_CMD=py"
        ) else (
            set "PYTHON_ARGS=-3.10"
            py %PYTHON_ARGS% --version >nul 2>&1
            if %ERRORLEVEL% EQU 0 (
                set "PYTHON_CMD=py"
            ) else (
                set "PYTHON_ARGS=-3"
                py %PYTHON_ARGS% --version >nul 2>&1
                if %ERRORLEVEL% EQU 0 (
                    set "PYTHON_CMD=py"
                ) else (
                    set "PYTHON_CMD="
                )
            )
        )
    )
)

if "%PYTHON_CMD%"=="" (
    where python >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        set "PYTHON_CMD=python"
        set "PYTHON_ARGS="
        "%PYTHON_CMD%" --version >nul 2>&1
        if %ERRORLEVEL% NEQ 0 set "PYTHON_CMD="
    )
)

if "%PYTHON_CMD%"=="" (
    where python3 >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        set "PYTHON_CMD=python3"
        set "PYTHON_ARGS="
        "%PYTHON_CMD%" --version >nul 2>&1
        if %ERRORLEVEL% NEQ 0 set "PYTHON_CMD="
    )
)

if "%PYTHON_CMD%"=="" (
    echo ERROR: Python 3 not found in PATH or valid local venv.
    goto :fail
)

echo [INSTALLER BUILD] Using Python: "%PYTHON_CMD%" %PYTHON_ARGS%

echo [INSTALLER BUILD] Checking PyInstaller availability...
"%PYTHON_CMD%" %PYTHON_ARGS% -m PyInstaller --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [INSTALLER BUILD] PyInstaller not found. Installing into selected Python...
    "%PYTHON_CMD%" %PYTHON_ARGS% -m pip install pyinstaller
    if %ERRORLEVEL% NEQ 0 (
        echo [INSTALLER BUILD] First install attempt failed, retrying with --user...
        "%PYTHON_CMD%" %PYTHON_ARGS% -m pip install --user pyinstaller
        if %ERRORLEVEL% NEQ 0 (
            echo ERROR: Failed to install PyInstaller in "%PYTHON_CMD%".
            echo [INSTALLER BUILD] Please run this command manually to see the error:
            echo "%PYTHON_CMD%" %PYTHON_ARGS% -m pip install pyinstaller
            goto :fail
        )
    )
)

echo [INSTALLER BUILD] Installing runtime requirements...
if exist "requirements-runtime.txt" (
    set "REQUIREMENTS_FILE=requirements-runtime.txt"
) else if exist "requirements.txt" (
    set "REQUIREMENTS_FILE=requirements.txt"
) else (
    echo ERROR: No requirements file found.
    goto :fail
)
"%PYTHON_CMD%" %PYTHON_ARGS% -m pip install --upgrade --disable-pip-version-check -r "%REQUIREMENTS_FILE%"
if %ERRORLEVEL% NEQ 0 (
    echo [INSTALLER BUILD] Retry installing runtime requirements with --user...
    "%PYTHON_CMD%" %PYTHON_ARGS% -m pip install --user --upgrade --disable-pip-version-check -r "%REQUIREMENTS_FILE%"
    if %ERRORLEVEL% NEQ 0 (
        echo ERROR: Failed to install runtime requirements from "%REQUIREMENTS_FILE%".
        echo [INSTALLER BUILD] Please run this command manually to see the error:
        echo "%PYTHON_CMD%" %PYTHON_ARGS% -m pip install --user --upgrade --disable-pip-version-check -r "%REQUIREMENTS_FILE%"
        goto :fail
    )
)

echo [INSTALLER BUILD] Verifying pywin32 support for PyInstaller...
"%PYTHON_CMD%" %PYTHON_ARGS% -c "import pythoncom" >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [INSTALLER BUILD] pythoncom import failed, reinstalling pywin32...
    "%PYTHON_CMD%" %PYTHON_ARGS% -m pip install --upgrade --force-reinstall pywin32
    if %ERRORLEVEL% NEQ 0 (
        echo ERROR: Failed to reinstall pywin32 in "%PYTHON_CMD%".
        goto :fail
    )
    "%PYTHON_CMD%" %PYTHON_ARGS% -c "import pythoncom" >nul 2>&1
    if %ERRORLEVEL% NEQ 0 (
        echo ERROR: pywin32 still cannot import after reinstall.
        goto :fail
    )
)

echo [INSTALLER BUILD] Removing previous dist/build artifacts...
if exist "dist\YouTubeLoaderPro" (
    attrib -r -s -h /s /d "dist\YouTubeLoaderPro" >nul 2>&1
    rmdir /s /q "dist\YouTubeLoaderPro" >nul 2>&1
    if exist "dist\YouTubeLoaderPro" (
        powershell -NoProfile -Command "Remove-Item -LiteralPath 'dist\\YouTubeLoaderPro' -Recurse -Force -ErrorAction SilentlyContinue"
    )
)
if exist "build\YouTubeLoaderPro" (
    attrib -r -s -h /s /d "build\YouTubeLoaderPro" >nul 2>&1
    rmdir /s /q "build\YouTubeLoaderPro" >nul 2>&1
    if exist "build\YouTubeLoaderPro" (
        powershell -NoProfile -Command "Remove-Item -LiteralPath 'build\\YouTubeLoaderPro' -Recurse -Force -ErrorAction SilentlyContinue"
    )
)

set "ISCC_CMD=%ISCC_CMD%"
if "%ISCC_CMD%"=="" set "ISCC_CMD=M:\Programs\Inno Setup\Inno Setup 6\iscc.exe"

if not exist "%ISCC_CMD%" (
    echo [INSTALLER BUILD] Inno Setup compiler not found at "%ISCC_CMD%".
    echo [INSTALLER BUILD] Searching PATH for iscc.exe...
    where iscc >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        for /f "usebackq delims=" %%I in (`where iscc`) do set "ISCC_CMD=%%I" & goto :FoundISCC
    )
    echo ERROR: Inno Setup compiler not found.
    goto :fail
)
:FoundISCC

echo [INSTALLER BUILD] Using Inno Setup compiler: "%ISCC_CMD%"

echo [INSTALLER BUILD] Building application folder with PyInstaller...
"%PYTHON_CMD%" %PYTHON_ARGS% -m PyInstaller --noconfirm "YouTubeLoaderPro.spec"
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: PyInstaller build failed.
    goto :fail
)

echo [INSTALLER BUILD] Creating installer from dist\YouTubeLoaderPro...
"%ISCC_CMD%" "YouTubeLoaderProInstaller.iss"
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Inno Setup build failed.
    goto :fail
)

echo [INSTALLER BUILD] Installer created successfully.
echo Output: dist\installer\YouTubeLoaderProInstaller.exe

goto :success

:fail

echo.
echo Build failed. Press any key to close this window...
pause >nul
exit /b 1

:success

echo.
echo Build finished. Press any key to close this window...
pause >nul
exit /b 0
