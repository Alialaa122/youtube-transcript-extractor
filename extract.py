#!/usr/bin/env python3
"""Download YouTube transcripts and save them as Markdown and plain text."""

from __future__ import annotations

import argparse
import sys
import time
import traceback
from datetime import date
from pathlib import Path

from formatting import (
    build_paragraphs,
    filename_base,
    format_timestamp,
    render_markdown,
    render_txt,
)
from youtube import (
    ExtractError,
    explain_error,
    fetch_metadata,
    fetch_transcript,
    list_languages,
    parse_video_id,
)

CANONICAL_URL = "https://www.youtube.com/watch?v={video_id}"
BATCH_DELAY_SECONDS = 1.0


def main(argv: list[str] | None = None) -> int:
    _configure_stdout()
    args = build_parser().parse_args(argv)

    languages = tuple(code.strip() for code in args.lang.split(",") if code.strip()) or ("en",)
    output_dir = Path(args.out).expanduser()
    total = len(args.urls)
    failures = 0

    for index, target in enumerate(args.urls, start=1):
        if index > 1:
            time.sleep(BATCH_DELAY_SECONDS)
        print(f"[{index}/{total}] {target}")

        try:
            video_id = parse_video_id(target)
        except ExtractError as exc:
            print(f"  error: {exc}")
            failures += 1
            continue

        try:
            if args.list_languages:
                if not _print_languages(video_id, args.proxy):
                    failures += 1
                continue

            result = fetch_transcript(video_id, languages, proxy=args.proxy)
        except Exception as exc:  # noqa: BLE001 - one bad video must not stop the batch
            if args.verbose:
                traceback.print_exc()
            print(f"  error: {explain_error(exc)}")
            failures += 1
            continue

        metadata = fetch_metadata(video_id, proxy=args.proxy)
        title = metadata.title or f"YouTube video {video_id}"
        paragraphs = build_paragraphs(result.snippets, gap=args.gap)
        if not paragraphs:
            print("  error: the transcript is empty.")
            failures += 1
            continue

        if result.language_code.split("-")[0].lower() not in {
            code.split("-")[0].lower() for code in languages
        }:
            print(
                f"  note: no transcript in {', '.join(languages)}; "
                f"using {result.language_label}."
            )

        duration = format_timestamp(_duration_seconds(result.snippets))
        paths = _write_outputs(
            output_dir=output_dir,
            title=title,
            video_id=video_id,
            paragraphs=paragraphs,
            metadata=metadata,
            language=result.language_label,
            duration=duration,
            formats=args.fmt,
            include_timestamps=not args.no_timestamps,
            overwrite=args.overwrite,
        )

        print(f"  title: {title}")
        print(f"  language: {result.language_label}")
        for path in paths:
            print(f"  saved: {path}")

    if total > 1 and not args.list_languages:
        succeeded = total - failures
        print(f"Done: {succeeded}/{total} succeeded.")
    return 1 if failures else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="extract.py",
        description="Download YouTube captions and save them as Markdown and plain text.",
    )
    parser.add_argument(
        "urls",
        nargs="+",
        metavar="URL",
        help="YouTube video URL, or an 11-character video ID.",
    )
    parser.add_argument(
        "-o",
        "--out",
        default="transcripts",
        metavar="DIR",
        help="Output directory (default: ./transcripts).",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=("md", "txt", "both"),
        default="both",
        dest="fmt",
        help="Output format (default: both).",
    )
    parser.add_argument(
        "-l",
        "--lang",
        default="en",
        metavar="CODES",
        help="Comma-separated language codes in priority order (default: en).",
    )
    parser.add_argument(
        "--proxy",
        default=None,
        metavar="URL",
        help="HTTP(S) proxy, e.g. http://127.0.0.1:8080 (useful if YouTube blocks your IP).",
    )
    parser.add_argument(
        "--no-timestamps",
        action="store_true",
        help="Omit [MM:SS] prefixes from paragraphs.",
    )
    parser.add_argument(
        "--gap",
        type=float,
        default=2.0,
        metavar="SECONDS",
        help="Silence that starts a new paragraph (default: 2.0).",
    )
    parser.add_argument(
        "--list-languages",
        action="store_true",
        help="List available transcripts for each URL and exit.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing files instead of adding a (2) suffix.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print full tracebacks on errors.",
    )
    return parser


def _print_languages(video_id: str, proxy: str | None) -> bool:
    try:
        languages = list_languages(video_id, proxy=proxy)
    except Exception as exc:  # noqa: BLE001 - reported to the user below
        print(f"  error: {explain_error(exc)}")
        return False

    if not languages:
        print("  no transcripts available.")
        return False
    for info in languages:
        kind = "auto-generated" if info.generated else "manual"
        print(f"  {info.code:<12} {info.name:<30} {kind}")
    return True


def _write_outputs(
    *,
    output_dir: Path,
    title: str,
    video_id: str,
    paragraphs,
    metadata,
    language: str,
    duration: str,
    formats: str,
    include_timestamps: bool,
    overwrite: bool,
) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)

    extensions = [".md", ".txt"] if formats == "both" else [f".{formats}"]
    base = filename_base(title, video_id)
    paths = _resolve_paths(output_dir, base, extensions, overwrite)
    url = CANONICAL_URL.format(video_id=video_id)
    retrieved = date.today().isoformat()

    for path in paths:
        renderer = render_markdown if path.suffix == ".md" else render_txt
        content = renderer(
            title=title,
            channel=metadata.channel,
            video_id=video_id,
            url=url,
            duration=duration,
            language=language,
            retrieved=retrieved,
            paragraphs=paragraphs,
            include_timestamps=include_timestamps,
        )
        path.write_text(content, encoding="utf-8", newline="\n")

    return paths


def _resolve_paths(
    output_dir: Path, base: str, extensions: list[str], overwrite: bool
) -> list[Path]:
    if overwrite:
        return [output_dir / f"{base}{extension}" for extension in extensions]

    # Check both transcript extensions so a md/txt pair always keeps the same name.
    occupied_extensions = set(extensions) | {".md", ".txt"}
    candidate = base
    counter = 2
    while any(
        (output_dir / f"{candidate}{extension}").exists()
        for extension in occupied_extensions
    ):
        candidate = f"{base} ({counter})"
        counter += 1
    return [output_dir / f"{candidate}{extension}" for extension in extensions]


def _duration_seconds(snippets) -> float:
    end = 0.0
    for snippet in snippets:
        start = float(getattr(snippet, "start", 0.0) or 0.0)
        length = float(getattr(snippet, "duration", 0.0) or 0.0)
        end = max(end, start + length)
    return end


def _configure_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(130)
