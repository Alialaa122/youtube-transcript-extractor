"""YouTube URL parsing, metadata lookup and transcript retrieval."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    AgeRestricted,
    CouldNotRetrieveTranscript,
    IpBlocked,
    NoTranscriptFound,
    PoTokenRequired,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    VideoUnplayable,
)
from youtube_transcript_api.proxies import GenericProxyConfig

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


class ExtractError(Exception):
    """An error whose message can be shown directly to the user."""


@dataclass
class VideoMetadata:
    title: str = ""
    channel: str = ""


@dataclass
class TranscriptResult:
    snippets: list
    language: str
    language_code: str
    is_generated: bool

    @property
    def language_label(self) -> str:
        if self.is_generated and "auto-generated" not in self.language.lower():
            return f"{self.language} (auto-generated)"
        return self.language


@dataclass
class LanguageInfo:
    code: str
    name: str
    generated: bool


def parse_video_id(value: str) -> str:
    """Extract an 11-character video ID from a URL or return a bare ID as-is."""
    text = (value or "").strip().strip("<>")
    if not text:
        raise ExtractError("Empty URL.")

    if VIDEO_ID_RE.match(text):
        return text

    parsed = urllib.parse.urlparse(text if "://" in text else "https://" + text)
    host = parsed.netloc.lower().split(":")[0]
    for prefix in ("www.", "m.", "music."):
        if host.startswith(prefix):
            host = host[len(prefix):]

    path = parsed.path
    query = urllib.parse.parse_qs(parsed.query)
    candidate = None

    if host == "youtu.be":
        candidate = path.lstrip("/").split("/")[0]
    elif (
        host == "youtube.com"
        or host.endswith(".youtube.com")
        or host == "youtube-nocookie.com"
        or host.endswith(".youtube-nocookie.com")
    ):
        if path.startswith("/watch"):
            candidate = (query.get("v") or [None])[0]
        elif path.startswith(("/shorts/", "/embed/", "/live/", "/v/", "/e/")):
            parts = [part for part in path.split("/") if part]
            candidate = parts[1] if len(parts) > 1 else None
        elif path.startswith("/playlist"):
            raise ExtractError(
                "Playlist URLs are not supported. Provide individual video links."
            )
    else:
        raise ExtractError(f"Not a YouTube URL: {value}")

    if not candidate:
        if query.get("list"):
            raise ExtractError(
                "This looks like a playlist link. Provide the link of a single video instead."
            )
        raise ExtractError(f"Could not find a video ID in: {value}")

    if not VIDEO_ID_RE.match(candidate):
        raise ExtractError(f"Invalid YouTube video ID: {candidate}")
    return candidate


def fetch_metadata(video_id: str, proxy: str | None = None) -> VideoMetadata:
    """Look up title and channel via YouTube's oEmbed endpoint (no API key)."""
    url = "https://www.youtube.com/oembed?" + urllib.parse.urlencode(
        {"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"}
    )
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    try:
        with _opener(proxy).open(request, timeout=15) as response:
            payload = json.load(response)
    except (OSError, ValueError):
        return VideoMetadata()

    return VideoMetadata(
        title=str(payload.get("title") or "").strip(),
        channel=str(payload.get("author_name") or "").strip(),
    )


def list_languages(video_id: str, proxy: str | None = None) -> list[LanguageInfo]:
    """Return every transcript YouTube offers for the video."""
    transcript_list = _api(proxy).list(video_id)
    return [
        LanguageInfo(code=t.language_code, name=t.language, generated=t.is_generated)
        for t in transcript_list
    ]


def fetch_transcript(
    video_id: str,
    languages: tuple[str, ...] | list[str] = ("en",),
    proxy: str | None = None,
) -> TranscriptResult:
    """Fetch the best matching transcript, preferring manual captions."""
    wanted = [code.strip().lower() for code in languages if code and code.strip()]
    if not wanted:
        wanted = ["en"]

    available = list(_api(proxy).list(video_id))
    if not available:
        raise ExtractError("No transcripts are available for this video.")

    transcript = _select_transcript(available, wanted)
    fetched = transcript.fetch()

    snippets = list(fetched.snippets)
    if not snippets:
        raise ExtractError("The transcript for this video is empty.")

    return TranscriptResult(
        snippets=snippets,
        language=fetched.language,
        language_code=fetched.language_code,
        is_generated=fetched.is_generated,
    )


def explain_error(exc: Exception) -> str:
    """Map library exceptions to a single readable sentence."""
    if isinstance(exc, ExtractError):
        return str(exc)
    if isinstance(exc, TranscriptsDisabled):
        return "Captions are disabled for this video."
    if isinstance(exc, NoTranscriptFound):
        return "No transcript found in the requested language."
    if isinstance(exc, AgeRestricted):
        return "This video is age-restricted; YouTube requires a signed-in session."
    if isinstance(exc, VideoUnavailable):
        return "Video unavailable (deleted, private, or region-blocked)."
    if isinstance(exc, VideoUnplayable):
        return "Video is unplayable (members-only or restricted)."
    if isinstance(exc, (IpBlocked, RequestBlocked)):
        return "YouTube is blocking requests from your IP. Retry later or use --proxy."
    if isinstance(exc, PoTokenRequired):
        return "YouTube requires a PO token for this video; it cannot be fetched here."
    if isinstance(exc, CouldNotRetrieveTranscript):
        return f"Could not retrieve the transcript: {exc}"
    if isinstance(exc, OSError):
        return f"Network error: {exc}"
    return f"{type(exc).__name__}: {exc}"


def _select_transcript(available: list, wanted: list[str]):
    """Exact language match first, then base-language match, manual before generated."""
    manual = [t for t in available if not t.is_generated]
    generated = [t for t in available if t.is_generated]

    for pool in (manual, generated):
        for want in wanted:
            for transcript in pool:
                if transcript.language_code.lower() == want:
                    return transcript
            want_base = want.split("-")[0]
            for transcript in pool:
                if transcript.language_code.lower().split("-")[0] == want_base:
                    return transcript

    return available[0]


def _api(proxy: str | None = None) -> YouTubeTranscriptApi:
    if proxy:
        return YouTubeTranscriptApi(
            proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy)
        )
    return YouTubeTranscriptApi()


def _opener(proxy: str | None = None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
    return urllib.request.build_opener()
