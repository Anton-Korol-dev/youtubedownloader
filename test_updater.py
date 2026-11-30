import io
import unittest
from unittest.mock import patch

from updater import (
    UpdateInfo,
    download_installer,
    is_newer_version,
    is_trusted_download_url,
    parse_release_payload,
    parse_version,
)


class _FakeResponse(io.BytesIO):
    def __init__(self, data: bytes):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class TestUpdater(unittest.TestCase):
    def test_version_comparison(self):
        self.assertEqual(parse_version("v1.2.3"), (1, 2, 3))
        self.assertTrue(is_newer_version("v1.2.0", "1.1.0"))
        self.assertTrue(is_newer_version("1.1.1", "1.1"))
        self.assertFalse(is_newer_version("v1.1.0", "1.1.0"))
        self.assertFalse(is_newer_version("v1.0.9", "1.1.0"))

    def test_trusted_download_url(self):
        self.assertTrue(
            is_trusted_download_url(
                "https://github.com/Anton-Korol-dev/youtubedownloader/releases/download/v1.2.0/YouTubeLoaderProInstaller.exe"
            )
        )
        self.assertTrue(
            is_trusted_download_url(
                "https://objects.githubusercontent.com/some/file.exe"
            )
        )
        self.assertFalse(is_trusted_download_url("http://github.com/file.exe"))
        self.assertFalse(is_trusted_download_url("https://evil-github.com/file.exe"))

    def test_parse_release_payload(self):
        payload = {
            "tag_name": "v1.2.0",
            "draft": False,
            "prerelease": False,
            "html_url": "https://github.com/Anton-Korol-dev/youtubedownloader/releases/tag/v1.2.0",
            "body": "Bug fixes and faster downloads",
            "assets": [
                {
                    "name": "YouTubeLoaderProInstaller.exe",
                    "browser_download_url": "https://github.com/Anton-Korol-dev/youtubedownloader/releases/download/v1.2.0/YouTubeLoaderProInstaller.exe",
                    "size": 1234567,
                }
            ],
        }
        info = parse_release_payload(payload, current_version="1.1.0")
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "1.2.0")
        self.assertEqual(info.size_bytes, 1234567)

        # Same version -> no update
        self.assertIsNone(parse_release_payload(payload, current_version="1.2.0"))

        # Draft -> ignored
        draft_payload = dict(payload, draft=True)
        self.assertIsNone(parse_release_payload(draft_payload, current_version="1.1.0"))

    def test_download_installer_reports_progress(self):
        info = UpdateInfo(
            version="1.2.0",
            download_url="https://github.com/Anton-Korol-dev/youtubedownloader/releases/download/v1.2.0/YouTubeLoaderProInstaller.exe",
            release_url="https://github.com/Anton-Korol-dev/youtubedownloader/releases/tag/v1.2.0",
            notes="",
            asset_name="YouTubeLoaderProInstaller.exe",
            size_bytes=12,
        )
        progress_events = []
        with patch("updater.urlopen", return_value=_FakeResponse(b"MZfakebinary")) as mock_open:
            path = download_installer(
                info,
                progress_callback=lambda done, total: progress_events.append((done, total)),
            )
            try:
                self.assertTrue(path.exists())
                self.assertEqual(path.read_bytes(), b"MZfakebinary")
                self.assertEqual(progress_events[-1], (12, 12))
                self.assertEqual(mock_open.call_count, 1)

                # Second call reuses cached file without network request
                cached_path = download_installer(info)
                self.assertEqual(cached_path, path)
                self.assertEqual(mock_open.call_count, 1)
            finally:
                path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
