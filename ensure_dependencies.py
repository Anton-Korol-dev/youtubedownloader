import importlib
import os
import shutil
import subprocess
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
REQUIREMENTS_RUNTIME = os.path.join(PROJECT_DIR, "requirements-runtime.txt")
REQUIREMENTS_FULL = os.path.join(PROJECT_DIR, "requirements.txt")

# pip package name -> Python import name
RUNTIME_MODULES = {
    "yt-dlp": "yt_dlp",
    "youtube-transcript-api": "youtube_transcript_api",
    "pysummarization": "pysummarization",
    "openai-whisper": "whisper",
    "imageio-ffmpeg": "imageio_ffmpeg",
}


def is_frozen():
    return getattr(sys, "frozen", False)


def get_requirements_file():
    if os.path.exists(REQUIREMENTS_RUNTIME):
        return REQUIREMENTS_RUNTIME
    return REQUIREMENTS_FULL


def prepare_runtime_paths():
    """Make user-installed packages visible to the app (important for .exe builds)."""
    import site

    paths = []
    try:
        paths.append(site.getusersitepackages())
    except Exception:
        pass

    if hasattr(site, "getsitepackages"):
        try:
            paths.extend(site.getsitepackages())
        except Exception:
            pass

    for path in paths:
        if path and os.path.isdir(path) and path not in sys.path:
            sys.path.insert(0, path)


def _get_python_command():
    if not is_frozen():
        if os.path.exists(sys.executable) and os.path.isfile(sys.executable):
            base = os.path.basename(sys.executable).lower()
            if base.startswith("python"):
                return [sys.executable]

    for candidate in ("py.exe", "py", "python.exe", "python3.exe", "python"):
        resolved = shutil.which(candidate)
        if not resolved:
            continue
        if candidate.lower().startswith("py"):
            return [resolved, "-3"]
        return [resolved]

    return None


def check_module(import_name):
    try:
        importlib.import_module(import_name)
        return True
    except Exception:
        return False


def check_all_modules():
    missing = []
    for _package, import_name in RUNTIME_MODULES.items():
        if not check_module(import_name):
            missing.append(import_name)
    return missing


def install_requirements():
    requirements_file = get_requirements_file()
    if not os.path.exists(requirements_file):
        print(f"[DEPENDENCIES] Requirements file not found: {requirements_file}")
        return False

    python_cmd = _get_python_command()
    if not python_cmd:
        print("[DEPENDENCIES] No Python interpreter found. Install Python 3 from python.org")
        return False

    print("[DEPENDENCIES] Updating and installing required packages...")
    command = python_cmd + [
        "-m",
        "pip",
        "install",
        "--user",
        "--upgrade",
        "--disable-pip-version-check",
        "--prefer-binary",
        "-r",
        requirements_file,
    ]

    env = os.environ.copy()
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"

    result = subprocess.run(
        command,
        cwd=PROJECT_DIR,
        check=False,
        env=env,
        capture_output=True,
        text=True,
    )

    if result.stdout.strip():
        print(result.stdout.strip())
    if result.returncode != 0:
        if result.stderr.strip():
            print(result.stderr.strip())
        print(f"[DEPENDENCIES] pip failed with exit code {result.returncode}.")
        return False

    print("[DEPENDENCIES] Packages updated successfully.")
    return True


def ensure_dependencies(force_install=False):
    prepare_runtime_paths()

    missing = check_all_modules()
    if missing:
        print(f"[DEPENDENCIES] Missing modules: {', '.join(missing)}")

    if force_install or missing:
        if not install_requirements():
            return False
        prepare_runtime_paths()
        missing = check_all_modules()
        if missing:
            print(f"[DEPENDENCIES] Still missing after install: {', '.join(missing)}")
            return False

    ok = [name for name in RUNTIME_MODULES.values() if check_module(name)]
    print(f"[DEPENDENCIES] Ready: {', '.join(ok)}")
    return True


if __name__ == "__main__":
    force_upgrade = "--upgrade" in sys.argv[1:]
    success = ensure_dependencies(force_install=force_upgrade)
    sys.exit(0 if success else 1)
