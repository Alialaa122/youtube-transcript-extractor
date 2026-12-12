"""Offline unit tests for URL parsing and transcript formatting."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from formatting import (  # noqa: E402
    Paragraph,
    build_paragraphs,
    filename_base,
    format_timestamp,
    render_markdown,
    render_txt,
    slugify,
)
from youtube import ExtractError, parse_video_id  # noqa: E402

try:
    from gui import build_argv  # noqa: E402
except (ModuleNotFoundError, SystemExit):  # GUI extras are optional for CLI tests
    build_argv = None

VIDEO_ID = "dQw4w9WgXcQ"


class ParseVideoIdTests(unittest.TestCase):
    def test_common_url_forms(self):
        cases = [
            f"https://www.youtube.com/watch?v={VIDEO_ID}",
            f"https://youtube.com/watch?v={VIDEO_ID}&t=42s",
            f"https://m.youtube.com/watch?v={VIDEO_ID}",
            f"https://music.youtube.com/watch?v={VIDEO_ID}",
            f"https://youtu.be/{VIDEO_ID}",
            f"https://youtu.be/{VIDEO_ID}?si=abc123",
            f"https://www.youtube.com/shorts/{VIDEO_ID}",
            f"https://www.youtube.com/embed/{VIDEO_ID}",
            f"https://www.youtube.com/live/{VIDEO_ID}",
            f"https://www.youtube-nocookie.com/embed/{VIDEO_ID}",
            f"<https://www.youtube.com/watch?v={VIDEO_ID}>",
            f"youtube.com/watch?v={VIDEO_ID}",
            f"  {VIDEO_ID}  ",
        ]
        for value in cases:
            with self.subTest(value=value):
                self.assertEqual(parse_video_id(value), VIDEO_ID)

    def test_playlist_and_invalid_links_are_rejected(self):
        bad = [
            "",
            "https://www.youtube.com/playlist?list=PL123",
            "https://www.youtube.com/watch?list=PL123",
            "https://vimeo.com/123456",
            "https://youtu.be/tooshort",
            "not a url",
        ]
        for value in bad:
            with self.subTest(value=value):
                with self.assertRaises(ExtractError):
                    parse_video_id(value)


class FormattingTests(unittest.TestCase):
    def test_timestamps(self):
        self.assertEqual(format_timestamp(0), "00:00")
        self.assertEqual(format_timestamp(59.9), "00:59")
        self.assertEqual(format_timestamp(60), "01:00")
        self.assertEqual(format_timestamp(3599), "59:59")
        self.assertEqual(format_timestamp(3600), "1:00:00")
        self.assertEqual(format_timestamp(3723), "1:02:03")

    def test_slug_and_filename(self):
        self.assertEqual(slugify("Hello, World! / Test"), "hello-world-test")
        self.assertEqual(slugify("  ---  "), "transcript")
        self.assertEqual(
            filename_base("Hello, World!", VIDEO_ID), f"hello-world-{VIDEO_ID}"
        )
        self.assertTrue(slugify("Validación de datos").startswith("validación"))
        self.assertTrue(slugify("مرحبا بالعالم"))

    def test_paragraphs_split_on_silence(self):
        snippets = [
            SimpleNamespace(text="hello world.", start=0, duration=1.0),
            SimpleNamespace(text="another sentence", start=1.2, duration=0.8),
            SimpleNamespace(text="new paragraph", start=5.0, duration=1.0),
        ]
        paragraphs = build_paragraphs(snippets, gap=2.0)
        self.assertEqual(len(paragraphs), 2)
        self.assertEqual(paragraphs[0].start, 0)
        self.assertEqual(paragraphs[0].text, "Hello world. Another sentence")
        self.assertEqual(paragraphs[1].start, 5.0)
        self.assertEqual(paragraphs[1].text, "New paragraph")

    def test_paragraphs_respect_size_limit(self):
        snippets = [
            SimpleNamespace(text="one two three. ", start=0, duration=1.0),
            SimpleNamespace(text="four five six.", start=1.2, duration=1.0),
        ]
        paragraphs = build_paragraphs(snippets, max_chars=10, max_words=3)
        self.assertGreaterEqual(len(paragraphs), 2)

    def test_renderers(self):
        paragraphs = [Paragraph(start=0, text="Hello there.")]
        common = dict(
            title="A title",
            channel="A channel",
            video_id=VIDEO_ID,
            url=f"https://www.youtube.com/watch?v={VIDEO_ID}",
            duration="1:02",
            language="English",
            retrieved="2026-12-12",
            paragraphs=paragraphs,
        )
        markdown = render_markdown(**common)
        self.assertTrue(markdown.startswith("---\n"))
        self.assertIn('title: "A title"', markdown)
        self.assertIn("[00:00] Hello there.", markdown)
        self.assertNotIn("[00:00]", render_markdown(**common, include_timestamps=False))

        text = render_txt(**common)
        self.assertTrue(text.startswith("A title\n"))
        self.assertIn("Channel: A channel", text)
        self.assertIn("[00:00] Hello there.", text)


class GuiArgumentTests(unittest.TestCase):
    @unittest.skipIf(build_argv is None, "GUI dependencies are not installed")
    def test_build_argv_matches_cli(self):
        url = f"https://youtu.be/{VIDEO_ID}"
        argv = build_argv(
            urls=[url],
            output="notes",
            fmt="md",
            language="",
            gap="3.5",
            proxy="http://127.0.0.1:8080",
            no_timestamps=True,
            overwrite=True,
            list_languages=True,
        )
        self.assertEqual(
            argv,
            [
                "-o",
                "notes",
                "-f",
                "md",
                "-l",
                "en",
                "--gap",
                "3.5",
                "--proxy",
                "http://127.0.0.1:8080",
                "--no-timestamps",
                "--overwrite",
                "--list-languages",
                url,
            ],
        )

    @unittest.skipIf(build_argv is None, "GUI dependencies are not installed")
    def test_build_argv_defaults(self):
        url = f"https://youtu.be/{VIDEO_ID}"
        self.assertEqual(
            build_argv(
                urls=[url],
                output="transcripts",
                fmt="both",
                language="en",
                gap="2.0",
            ),
            ["-o", "transcripts", "-f", "both", "-l", "en", "--gap", "2.0", url],
        )


if __name__ == "__main__":
    unittest.main()
