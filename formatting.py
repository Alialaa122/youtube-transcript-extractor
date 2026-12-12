"""Turn caption snippets into readable paragraphs and render Markdown/txt."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass

WHITESPACE_RE = re.compile(r"\s+")
SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,.;:!?%…)])")
INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
UNSAFE_FILENAME_CHARS_RE = re.compile(r"[^\w\s-]", re.UNICODE)
WORD_RE = re.compile(r"\S+")
END_PUNCT = (".", "!", "?", "…", ":", "؟", "۔")

DEFAULT_GAP = 2.0
DEFAULT_MAX_CHARS = 700
DEFAULT_MAX_WORDS = 90


@dataclass
class Paragraph:
    start: float
    text: str


def build_paragraphs(
    snippets,
    gap: float = DEFAULT_GAP,
    max_chars: int = DEFAULT_MAX_CHARS,
    max_words: int = DEFAULT_MAX_WORDS,
) -> list[Paragraph]:
    """Merge caption cues into paragraphs on pauses, sentence ends and size limits."""
    hard_cap = int(max_chars * 1.4)
    paragraphs: list[Paragraph] = []

    parts: list[str] = []
    start = 0.0
    words = 0
    chars = 0
    previous_end = None

    for snippet in snippets:
        text = clean_text(getattr(snippet, "text", ""))
        if not text:
            continue

        cue_start = float(getattr(snippet, "start", 0.0) or 0.0)
        cue_duration = float(getattr(snippet, "duration", 0.0) or 0.0)
        cue_words = word_count(text)

        if not parts:
            parts, start, words, chars = [text], cue_start, cue_words, len(text)
        else:
            silent_gap = cue_start - (previous_end if previous_end is not None else cue_start)
            ends_sentence = parts[-1].endswith(END_PUNCT)
            over_limit = chars >= max_chars or words >= max_words
            would_overflow = chars + 1 + len(text) > hard_cap

            if silent_gap > gap or (over_limit and ends_sentence) or would_overflow:
                paragraphs.append(Paragraph(start=start, text=_finish(parts)))
                parts, start, words, chars = [text], cue_start, cue_words, len(text)
            else:
                parts.append(text)
                words += cue_words
                chars += 1 + len(text)

        previous_end = cue_start + cue_duration

    if parts:
        paragraphs.append(Paragraph(start=start, text=_finish(parts)))

    return paragraphs


def clean_text(text: str) -> str:
    text = (text or "").replace("\u00a0", " ")
    text = WHITESPACE_RE.sub(" ", text)
    text = SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)
    return text.strip()


def word_count(text: str) -> int:
    return len(WORD_RE.findall(text))


def capitalize_sentences(text: str) -> str:
    """Uppercase lowercase letters that start a sentence after . ! ? or …."""
    return re.sub(r"([.!?…؟]\s+)([a-z])", _capitalize_after_punctuation, text)


def capitalize_first(text: str) -> str:
    """Capitalize a leading lowercase ASCII word unless it looks like a brand."""
    match = re.match(r"[A-Za-z][A-Za-z']*", text)
    if not match:
        return text
    word = match.group(0)
    if not word[0].islower():
        return text
    if any(character.isupper() for character in word[1:]):
        return text
    return text[0].upper() + text[1:]


def format_timestamp(seconds: float) -> str:
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def slugify(text: str, max_length: int = 60) -> str:
    value = unicodedata.normalize("NFKC", (text or "").strip().lower())
    value = INVALID_FILENAME_RE.sub("", value)
    value = UNSAFE_FILENAME_CHARS_RE.sub("", value)
    value = re.sub(r"[\s_-]+", "-", value).strip("-")
    if len(value) > max_length:
        value = value[:max_length]
        if "-" in value:
            trimmed = value.rsplit("-", 1)[0].strip("-")
            if trimmed:
                value = trimmed
    return value or "transcript"


def filename_base(title: str, video_id: str, max_length: int = 60) -> str:
    slug = slugify(title, max_length=max_length)
    return f"{slug}-{video_id}"


def render_markdown(
    *,
    title: str,
    channel: str,
    video_id: str,
    url: str,
    duration: str,
    language: str,
    retrieved: str,
    paragraphs: list[Paragraph],
    include_timestamps: bool = True,
) -> str:
    front_matter = [
        "---",
        f"title: {_yaml_string(title)}",
        f"channel: {_yaml_string(channel)}",
        f"url: {url}",
        f"video_id: {video_id}",
        f"duration: {_yaml_string(duration)}",
        f"language: {_yaml_string(language)}",
        f"retrieved: {retrieved}",
        "---",
    ]

    meta_line = f"[Watch on YouTube]({url})"
    if channel:
        meta_line += f" · {channel}"
    if duration:
        meta_line += f" · {duration}"

    body = ["", f"# {title}", "", meta_line, "", "## Transcript", ""]
    for paragraph in paragraphs:
        prefix = f"[{format_timestamp(paragraph.start)}] " if include_timestamps else ""
        body.append(prefix + paragraph.text)
        body.append("")

    return "\n".join(front_matter + body).rstrip() + "\n"


def render_txt(
    *,
    title: str,
    channel: str,
    video_id: str,
    url: str,
    duration: str,
    language: str,
    retrieved: str,
    paragraphs: list[Paragraph],
    include_timestamps: bool = True,
) -> str:
    header = [title]
    if channel:
        header.append(f"Channel: {channel}")
    header.append(f"URL: {url}")
    if duration:
        header.append(f"Duration: {duration}")
    header.append(f"Language: {language}")
    header.append(f"Retrieved: {retrieved}")
    header.append("")

    body: list[str] = []
    for paragraph in paragraphs:
        prefix = f"[{format_timestamp(paragraph.start)}] " if include_timestamps else ""
        body.append(prefix + paragraph.text)
        body.append("")

    return "\n".join(header + body).rstrip() + "\n"


def _finish(parts: list[str]) -> str:
    return capitalize_sentences(capitalize_first(clean_text(" ".join(parts))))


ABBREVIATIONS = {
    "e.g.",
    "i.e.",
    "etc.",
    "vs.",
    "mr.",
    "mrs.",
    "ms.",
    "dr.",
    "st.",
    "jr.",
    "sr.",
    "no.",
    "fig.",
    "approx.",
    "dept.",
    "est.",
    "u.s.",
    "u.k.",
}


def _capitalize_after_punctuation(match: re.Match) -> str:
    prefix = match.string[: match.start(2)].rstrip()
    token = prefix.rsplit(" ", 1)[-1].lower()
    if token in ABBREVIATIONS or re.fullmatch(r"[a-z]\.", token):
        return match.group(0)
    return match.group(1) + match.group(2).upper()


def _yaml_string(value: str) -> str:
    return json.dumps(value or "", ensure_ascii=False)
