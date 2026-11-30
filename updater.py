from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from version import APP_NAME, APP_VERSION, GITHUB_REPO, INSTALLER_ASSET_NAME

USER_AGENT = f"{APP_NAME}/{APP_VERSION}"
ALLOWED_DOWNLOAD_HOST_SUFFIXES = (
    "github.com",
    "githubusercontent.com",
)


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    download_url: str
    release_url: str
    notes: str
    asset_name: str
    size_bytes: int = 0


def parse_version(version_str: str) -> tuple[int, ...]:
    cleaned = version_str.strip().lstrip("vV")
    main_part = re.split(r"[-+]", cleaned, maxsplit=1)[0]
    nums = [int(p) for p in re.findall(r"\d+", main_part)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str) -> bool:
    a = parse_version(latest)
    b = parse_version(current)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    return a_pad > b_pad


def is_trusted_download_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    return any(
        host == suffix or host.endswith(f".{suffix}")
        for suffix in ALLOWED_DOWNLOAD_HOST_SUFFIXES
    )


def parse_release_payload(
    payload: dict,
    *,
    current_version: str = APP_VERSION,
    asset_name: str = INSTALLER_ASSET_NAME,
) -> UpdateInfo | None:
    if payload.get("draft") or payload.get("prerelease"):
        return None

    tag = str(payload.get("tag_name") or "").strip()
    if not tag or not is_newer_version(tag, current_version):
        return None

    assets = payload.get("assets") or []
    chosen = None
    for asset in assets:
        if str(asset.get("name", "")).lower() == asset_name.lower():
            chosen = asset
            break
    if chosen is None:
        for asset in assets:
            if str(asset.get("name", "")).lower().endswith(".exe"):
                chosen = asset
                break

    if chosen is None:
        return None

    download_url = str(chosen.get("browser_download_url") or "")
    if not is_trusted_download_url(download_url):
        return None

    return UpdateInfo(
        version=tag.lstrip("vV"),
        download_url=download_url,
        release_url=str(payload.get("html_url") or ""),
        notes=str(payload.get("body") or "").strip(),
        asset_name=str(chosen.get("name") or asset_name),
        size_bytes=int(chosen.get("size") or 0),
    )


def check_for_update(
    *,
    current_version: str = APP_VERSION,
    repo: str = GITHUB_REPO,
    timeout: float = 8.0,
) -> UpdateInfo | None:
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": USER_AGENT,
        },
    )
    with urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return parse_release_payload(payload, current_version=current_version)


def download_installer(
    update: UpdateInfo,
    *,
    progress_callback: Callable[[int, int], None] | None = None,
    timeout: float = 30.0,
) -> Path:
    if not is_trusted_download_url(update.download_url):
        raise ValueError(f"Untrusted update URL: {update.download_url}")

    update_dir = Path(tempfile.gettempdir()) / f"{APP_NAME}_update"
    update_dir.mkdir(parents=True, exist_ok=True)
    safe_name = os.path.basename(update.asset_name) or INSTALLER_ASSET_NAME
    final_path = update_dir / f"v{update.version}_{safe_name}"
    part_path = final_path.with_suffix(".part")

    # Reuse already-downloaded installer if size matches
    if (
        final_path.is_file()
        and update.size_bytes > 0
        and final_path.stat().st_size == update.size_bytes
    ):
        if progress_callback is not None:
            progress_callback(update.size_bytes, update.size_bytes)
        return final_path

    req = Request(update.download_url, headers={"User-Agent": USER_AGENT})
    downloaded = 0
    with urlopen(req, timeout=timeout) as resp:
        total = int(resp.headers.get("Content-Length") or update.size_bytes or 0)
        with open(part_path, "wb") as f:
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if progress_callback is not None:
                    progress_callback(downloaded, total)

    if downloaded == 0:
        part_path.unlink(missing_ok=True)
        raise RuntimeError("Downloaded installer file is empty.")

    part_path.replace(final_path)
    return final_path


def launch_silent_installer(installer_path: Path) -> None:
    cmd = [
        str(installer_path),
        "/VERYSILENT",
        "/NORESTART",
        "/CLOSEAPPLICATIONS",
        "/RESTARTAPPLICATIONS",
    ]
    creationflags = 0
    if os.name == "nt":
        creationflags = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
    subprocess.Popen(cmd, shell=False, creationflags=creationflags)
