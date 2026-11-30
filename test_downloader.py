import os
import tempfile
import unittest
from types import SimpleNamespace

from main import (
    build_format_selector,
    detect_js_runtimes,
    extract_transcript_text,
    format_timestamp,
    is_restricted_region,
    resolve_unique_base_path,
    sanitize_filename,
)


class _FakeTranscript:
    language = "Ukrainian"

    def __init__(self, items):
        self._items = items

    def fetch(self):
        return self._items


class _FakeTranscriptList:
    def __init__(self, items):
        self._items = items

    def find_transcript(self, _langs):
        return _FakeTranscript(self._items)


class _FakeApiV1:
    def list(self, _video_id):
        return _FakeTranscriptList([SimpleNamespace(text="Hello"), SimpleNamespace(text="world")])


class _FakeApiV0:
    @staticmethod
    def list_transcripts(_video_id):
        return _FakeTranscriptList([{"text": "Привіт"}, {"text": "світ"}])


class TestYouTubeDownloaderHelpers(unittest.TestCase):
    def test_format_selectors_include_720p_and_480p(self):
        self.assertEqual(build_format_selector("Audio Only (MP3)"), "bestaudio/best")
        self.assertIn("height<=1080", build_format_selector("1080p"))
        self.assertIn("height<=720", build_format_selector("720p"))
        self.assertIn("height<=480", build_format_selector("480p"))
        self.assertEqual(build_format_selector("Best (Video+Audio)"), "bestvideo+bestaudio/best")

    def test_format_timestamp_handles_rounding_overflow(self):
        self.assertEqual(format_timestamp(0.0), "00:00:00,000")
        self.assertEqual(format_timestamp(59.9996), "00:01:00,000")
        self.assertEqual(format_timestamp(3661.25), "01:01:01,250")

    def test_resolve_unique_base_path_increments_suffix(self):
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "video.mp4"), "w", encoding="utf-8").close()
            open(os.path.join(tmp, "video (1).mp4"), "w", encoding="utf-8").close()
            unique = resolve_unique_base_path(tmp, "video", "mp4")
            self.assertEqual(os.path.basename(unique), "video (2)")

    def test_extract_transcript_supports_v1_and_v0(self):
        text_v1, lang_v1 = extract_transcript_text(_FakeApiV1, "abc123")
        self.assertEqual(text_v1, "Hello world")
        self.assertEqual(lang_v1, "Ukrainian")

        text_v0, lang_v0 = extract_transcript_text(_FakeApiV0, "abc123")
        self.assertEqual(text_v0, "Привіт світ")
        self.assertEqual(lang_v0, "Ukrainian")

    def test_sanitize_filename(self):
        self.assertEqual(sanitize_filename('a/b:c*?"<>|'), "abc")
        self.assertEqual(sanitize_filename("   "), "video")

    def test_detect_js_runtimes_returns_dict(self):
        rt = detect_js_runtimes()
        self.assertIsInstance(rt, dict)
        for name, cfg in rt.items():
            self.assertIn(name, ("deno", "node"))
            self.assertIn("path", cfg)

    def test_region_restriction_check(self):
        self.assertFalse(is_restricted_region(geo_id=241, lcid=0x0422))
        self.assertFalse(is_restricted_region(geo_id=244, lcid=0x0409))
        self.assertTrue(is_restricted_region(geo_id=203, lcid=0x0409))
        self.assertTrue(is_restricted_region(geo_id=241, lcid=0x0419))


if __name__ == "__main__":
    unittest.main()
